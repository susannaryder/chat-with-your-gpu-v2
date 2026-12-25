"""HTTP routes for health checks, live-telemetry chat injection, and Ollama passthrough."""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncIterator

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse

from gpu_chat.config import AppConfig
from gpu_chat.hardware.registry import TelemetryRegistry
from gpu_chat.proxy.injector import extract_senses_block, inject_telemetry_into_payload
from gpu_chat.proxy.sensory import SensoryContext, build_sensory_context

logger = logging.getLogger(__name__)
router = APIRouter()

CHAT_PATHS = {"/api/chat", "/api/generate", "/v1/chat/completions"}
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
}


def _forward_headers(incoming_headers: dict[str, str]) -> dict[str, str]:
    return {
        k: v
        for k, v in incoming_headers.items()
        if k.lower() not in HOP_BY_HOP_HEADERS
    }


def _build_sensory_map(registry: TelemetryRegistry, config: AppConfig) -> dict[str, SensoryContext]:
    """Build current `SensoryContext` snapshots for every registered model tag."""
    sensory_by_tag: dict[str, SensoryContext] = {}
    for tag, session in registry.sessions.items():
        snap = registry.get_latest_snapshot(session.spec.index)
        if snap is None:
            continue
        delta = registry.compute_delta(session, window_seconds=config.delta_window_sec)
        sensory_by_tag[tag] = build_sensory_context(
            snapshot=snap,
            delta=delta,
            session_state=session,
        )
    return sensory_by_tag


async def stream_upstream_response(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    headers: dict[str, str],
    params: dict[str, str],
    body: bytes | None,
) -> tuple[int, dict[str, str], AsyncIterator[bytes]]:
    """Open a streaming upstream request to Ollama and return status, headers, and byte iterator."""
    upstream_req = client.build_request(
        method=method,
        url=path,
        headers=headers,
        params=params,
        content=body,
    )
    upstream_resp = await client.send(upstream_req, stream=True)

    resp_headers = {
        k: v
        for k, v in upstream_resp.headers.items()
        if k.lower() not in HOP_BY_HOP_HEADERS
    }
    media_type = upstream_resp.headers.get("content-type")

    async def _chunks() -> AsyncIterator[bytes]:
        try:
            async for chunk in upstream_resp.aiter_raw():
                if chunk:
                    yield chunk
        finally:
            await upstream_resp.aclose()

    return upstream_resp.status_code, {**(resp_headers), **({"content-type": media_type} if media_type else {})}, _chunks()


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    registry: TelemetryRegistry = request.app.state.registry
    return {
        "status": "ok",
        "tracked_gpus": registry.tracked_gpu_indices,
        "registered_models": registry.registered_model_tags,
    }


@router.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_all(full_path: str, request: Request) -> Response:
    config: AppConfig = request.app.state.config
    registry: TelemetryRegistry = request.app.state.registry
    client: httpx.AsyncClient = request.app.state.http_client

    normalized_path = "/" + full_path.lstrip("/")
    raw_body = await request.body()
    outbound_body: bytes | None = raw_body if raw_body else None

    logger.info("Incoming %s %s", request.method, normalized_path)

    if request.method.upper() == "POST" and normalized_path in CHAT_PATHS and raw_body:
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            logger.debug("Chat payload JSON parse skipped (%s); forwarding raw body.", exc)
            payload = None

        if isinstance(payload, dict):
            sensory_by_tag = _build_sensory_map(registry=registry, config=config)
            logger.info(
                "Chat request model=%r | available_sensory_tags=%s",
                payload.get("model"),
                list(sensory_by_tag.keys()),
            )
            mutated, injected = inject_telemetry_into_payload(
                payload=payload,
                endpoint_path=normalized_path,
                sensory_by_tag=sensory_by_tag,
            )
            logger.info("Telemetry injected=%s", injected)
            if injected:
                senses_block = extract_senses_block(mutated)
                if senses_block:
                    logger.info("Injected telemetry:\n%s", senses_block)
                outbound_body = json.dumps(mutated, ensure_ascii=False).encode("utf-8")

    headers = _forward_headers(dict(request.headers))
    params = dict(request.query_params)

    try:
        status_code, resp_headers, chunk_iter = await stream_upstream_response(
            client=client,
            method=request.method,
            path=normalized_path,
            headers=headers,
            params=params,
            body=outbound_body,
        )
    except httpx.HTTPError:
        logger.exception("Upstream Ollama error on %s", normalized_path)
        return Response(
            content=json.dumps({"error": "Upstream Ollama unavailable"}),
            status_code=502,
            media_type="application/json",
        )

    media_type = resp_headers.pop("content-type", None)
    return StreamingResponse(
        chunk_iter,
        status_code=status_code,
        headers=resp_headers,
        media_type=media_type,
    )
