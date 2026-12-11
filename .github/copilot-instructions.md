# Copilot instructions

## Project summary

Chat With Your GPU is a Windows-first Python 3.11+ application that creates
Ollama character models for local GPUs, tracks live hardware telemetry, and
injects that telemetry into chat requests through a FastAPI reverse proxy.

## Repository map

- `pyproject.toml`: package metadata, runtime/dev dependencies, and the
  `gpu-chat-setup` console entry point.
- `bin/gpu-chat.ps1`: primary Windows launcher for setup, proxy, status, and chat.
- `src/gpu_chat/config.py`: environment-backed runtime configuration.
- `src/gpu_chat/cli/setup.py`: interactive setup entry point and main setup flow.
- `src/gpu_chat/hardware/`: GPU discovery, static GPU specs, NVML/LHM telemetry,
  state/registration, and session peak tracking.
- `src/gpu_chat/persona/`: character traits, optional lore generation, Ollama
  model tags, and model registration.
- `src/gpu_chat/proxy/`: FastAPI app, upstream forwarding, sensory context
  generation, and chat payload mutation.
- `src/gpu_chat/hardware/ps1/resolve_gpu_editions.ps1`: Windows GPU edition
  resolver used by the hardware detector.
- `src/gpu_chat/persona/templates/modelfile.j2`: legacy Modelfile template.
- `tests/`: pytest coverage for detection, sensory telemetry, and payload injection.
- `README.md`: setup and usage documentation.
- `ARCHITECTURE.md`: implementation and directory orientation.

## Main flows

1. **Setup:** `bin/gpu-chat.ps1 setup` or `python -m gpu_chat.cli.setup`
   calls `detect_gpus()`, asks the user to select GPUs and a base model, renders
   a character profile, creates the Ollama model through `/api/create`, registers
   it in `TelemetryRegistry`, and persists `data/state.json`.
2. **Proxy startup:** `gpu_chat.proxy.app:create_app()` creates the HTTP client
   and `TelemetryRegistry`, starts the background telemetry poller, and exposes
   the catch-all Ollama-compatible proxy in `routes.py`.
3. **Chat request:** `routes.py` parses supported POST chat payloads,
   builds sensory context for registered model tags, and uses `injector.py`
   to append `[SENSES]...[/SENSES]` data to the current user content or prompt.
   Non-chat and chat requests without a registered model continue upstream.
4. **Telemetry:** providers collect current hardware state; `registry.py`
   merges snapshots, tracks session peaks/deltas, and exposes it to the proxy.

## Working conventions

- Target Python 3.11+ and preserve the `src/` package layout.
- Use type hints, small focused helpers, `pathlib.Path`, and existing dataclasses.
- Keep setup and proxy behavior Windows-aware; do not assume Unix-only commands.
- Preserve the upstream Ollama/Open WebUI endpoints and streaming behavior.
- Do not write GPU state or machine-specific overrides to tracked files.
  `state.json`, `.gpu_chat/`, and local overrides are ignored.
- Add or update focused pytest coverage for behavior changes.
- Run the smallest relevant tests first, then `pytest` when a change is broad.
- Update `README.md` for user-facing setup or command changes.
- Inspect `ARCHITECTURE.md` before changes spanning hardware, persona, and proxy
  boundaries.
