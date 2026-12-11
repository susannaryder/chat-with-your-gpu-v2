# Chat With Your GPU

Chat With Your GPU turns local GPUs into sentient chat characters backed by live
hardware telemetry. The setup CLI detects your GPUs, creates an Ollama character
model for each selected card, and saves the GPU-to-model mapping. A FastAPI proxy
adds current temperature, utilization, VRAM, power, clock, and session-peak
information to supported chat requests before forwarding them to Ollama.

## Tech stack

- **Python 3.11+**
- **FastAPI** and **Uvicorn** for the local HTTP proxy
- **Ollama** for local language models and custom character models
- **NVML** through `nvidia-ml-py` for NVIDIA telemetry
- **LibreHardwareMonitor** for cross-vendor Windows telemetry
- **PowerShell** for GPU detection and the Windows launcher
- **Jinja2** for persona and Modelfile generation
- **Pydantic**, **HTTPX**, **Rich**, and **Questionary**
- **pytest** for tests

## Prerequisites

- Windows
- Python 3.11 or newer
- Ollama installed and available in `PATH`
- An Ollama base model, such as `llama3.1:8b`
- GPU drivers for detected hardware

For NVIDIA GPUs, NVML telemetry is available through the `nvidia-ml-py`
dependency. For additional Windows hardware telemetry, optional LibreHardwareMonitor
support can use:

- `LibreHardwareMonitorLib.dll`, or
- LibreHardwareMonitor's local remote web server at
  `http://127.0.0.1:8085/data.json`

## Setup

Clone the repository and open a PowerShell terminal in the project root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

If you have a Windows AMD or Intel GPU and need LibreHardwareMonitor's Python
integration, install the optional `pythonnet` dependency:

```powershell
python -m pip install -e ".[windows-lhm]"
```

Make sure Ollama is running, then pull a base model:

```powershell
ollama serve
ollama pull llama3.1:8b
```

Run Ollama and the setup command in separate terminals if `ollama serve` stays
attached.

## Create GPU character models

Run the interactive setup:

```powershell
.\bin\gpu-chat.ps1 setup
```

The setup CLI will:

1. Detect physical GPUs.
2. Resolve GPU editions and specifications where possible.
3. Let you select the GPUs to register.
4. Let you choose or enter an Ollama base model.
5. Create one custom Ollama model per selected GPU.
6. Save model-to-GPU state in `data/state.json`.

Integrated GPUs are excluded by default. Setup can also be started directly:

```powershell
python -m gpu_chat.cli.setup
```

## Start chatting

Start the telemetry proxy:

```powershell
.\bin\gpu-chat.ps1 proxy
```

The proxy listens at `http://127.0.0.1:11435` by default and forwards Ollama
requests to `http://127.0.0.1:11434`.

Check its status:

```powershell
.\bin\gpu-chat.ps1 status
```

Launch Ollama chat through the proxy:

```powershell
# Use the sole registered GPU model, or select when multiple models exist
.\bin\gpu-chat.ps1 chat

# Target a model explicitly
.\bin\gpu-chat.ps1 chat -Model gpu-0-your-gpu-name
```

You can also start Uvicorn directly:

```powershell
uvicorn gpu_chat.proxy.app:app --host 127.0.0.1 --port 11435
```

## Use with Open WebUI

In Open WebUI, add or configure an Ollama connection with:

```text
http://127.0.0.1:11435
```

The proxy supports Ollama's chat/generate endpoints and OpenAI-compatible chat
requests. Registered character model names will appear through Ollama's normal
model listing.

## Configuration

Set environment variables before starting setup or the proxy to override defaults.

| Variable | Default | Purpose |
|---|---|---|
| `GPU_CHAT_OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama upstream URL |
| `GPU_CHAT_PROXY_HOST` | `127.0.0.1` | Proxy bind host |
| `GPU_CHAT_PROXY_PORT` | `11435` | Proxy port |
| `GPU_CHAT_DEFAULT_BASE_MODEL` | `llama3.1:8b` | Default setup base model |
| `GPU_CHAT_POLL_INTERVAL` | `1.0` | Telemetry polling interval in seconds |
| `GPU_CHAT_DELTA_WINDOW` | `10.0` | Window used for telemetry change cues |
| `GPU_CHAT_REQUEST_TIMEOUT` | `300.0` | Upstream request timeout in seconds |
| `GPU_CHAT_DATA_DIR` | `data/` | Directory containing project state |
| `GPU_CHAT_STATE_PATH` | `data/state.json` | GPU-to-model state file |
| `GPU_CHAT_LIBS_DIR` | `libs/` | Directory containing optional hardware libraries |

PowerShell launcher options can override the proxy host and port:

```powershell
.\bin\gpu-chat.ps1 proxy -ProxyHost 127.0.0.1 -ProxyPort 11435 -Reload
```

## Development

Run the test suite:

```powershell
pytest
```

Run it from the repository root. The suite currently covers GPU detection,
telemetry sensory cues, and chat-payload telemetry injection.

## How it works

- `src/gpu_chat/hardware/` discovers GPUs and collects live telemetry.
- `src/gpu_chat/persona/` builds character traits and Ollama Modelfiles.
- `src/gpu_chat/proxy/` exposes the FastAPI reverse proxy and injects telemetry.
- `src/gpu_chat/cli/setup.py` provides the interactive setup workflow.
- `bin/gpu-chat.ps1` provides setup, proxy, status, and chat commands.

The proxy passes most Ollama and OpenAI-compatible requests through unchanged.
For chat requests targeting a registered GPU model, it appends a `[SENSES]`
block containing the card's current and historical telemetry context. The
block is added to the outbound request without replacing chat history.

## Troubleshooting

- **No GPUs detected:** update or confirm GPU drivers and PowerShell availability,
  then rerun setup. Use `-IncludeIntegrated` only through the Python API if you
  intentionally want integrated graphics included.
- **Ollama model creation fails:** confirm Ollama is running and the selected
  base model is already installed.
- **No live NVIDIA telemetry:** confirm NVIDIA drivers expose NVML and that
  `nvidia-smi` works.
- **No LibreHardwareMonitor telemetry:** start LibreHardwareMonitor and enable
  its Remote Web Server, or place `LibreHardwareMonitorLib.dll` in a supported
  location.
- **Proxy is unavailable:** run `.\bin\gpu-chat.ps1 proxy` and verify the
  Ollama upstream URL.