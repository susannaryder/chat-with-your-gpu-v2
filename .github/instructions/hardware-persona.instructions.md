---
applyTo: "src/gpu_chat/hardware/**,src/gpu_chat/persona/**,tests/test_detector.py,tests/test_sensory.py"
---

# Hardware and persona details

- Treat GPU indices, device IDs, names, and PowerShell output as potentially
  inconsistent or unavailable. Keep fallbacks resilient and non-destructive.
- Hardware detection should exclude integrated GPUs unless explicitly requested.
- Preserve static and live telemetry separation:
  `StaticGpuSpec` describes hardware, while `TelemetrySnapshot` describes a poll.
- Use NVML first for NVIDIA live data, LibreHardwareMonitor as the Windows
  cross-vendor/fallback path, and CIM only as a discovery fallback.
- Keep telemetry registry state machine-specific; do not cache it into source.
- Persona changes must keep character profiles tied to the resolved GPU edition,
  chip/specs, model tag, and few-shot examples.
- Use `CharacterProfile` and existing persona builders instead of embedding
  prompts or model metadata in separate ad hoc structures.
- Ollama model creation must use `/api/create`, preserve structured fields, and
  surface HTTP response details when model registration fails.
- Deep hardware/provider design is documented in `ARCHITECTURE.md`; add focused
  tests in `tests/test_detector.py` and `tests/test_sensory.py`.
