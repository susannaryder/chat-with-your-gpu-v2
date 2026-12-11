---
applyTo: "src/gpu_chat/proxy/**,src/gpu_chat/cli/**,bin/gpu-chat.ps1,tests/test_injector.py"
---

# Proxy and CLI details

- The proxy is an Ollama-compatible passthrough. Preserve upstream status,
  headers, streaming responses, and behavior for unsupported endpoints.
- Strip hop-by-hop headers and never forward host/client connection headers
  unchanged.
- Inject telemetry only for chat endpoints and registered model tags:
  `/api/chat`, `/api/generate`, and `/v1/chat/completions`.
- Build `[SENSES]...[/SENSES]` through `sensory.py` and `injector.py`; do not
  duplicate or hand-build the block in route code.
- Do not mutate persisted chat history or replace unrelated payload fields.
  Telemetry belongs in the outbound copy of the current user/prompt content.
- In `routes.py`, malformed chat JSON should fall back to raw passthrough rather
  than blocking the upstream request.
- Lifecycle changes must keep `TelemetryRegistry` and `httpx.AsyncClient`
  startup/shutdown paired in the FastAPI lifespan.
- The PowerShell launcher must keep setup/proxy/status/chat commands working
  with virtual-environment Python fallback and explicit `-PythonExe` support.
- Use `GPU_CHAT_*` settings from `config.py`; do not hard-code machine-specific
  paths or ports in runtime code.
- Deep payload behavior should be covered by `tests/test_injector.py`, and the
  proxy should remain testable through `create_app(config)` rather than globals.
