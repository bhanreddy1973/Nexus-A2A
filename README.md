# NEXUS (`nexus-a2a`)

Distributed multi-agent collaboration platform using the **Agent2Agent (A2A)** protocol.

Sprint 0 Day 1 delivers a single **Hello World** A2A agent: Agent Card discovery, JSON-RPC messaging, deterministic replies, and tests. LLM calls (NVIDIA NIM via LiteLLM) are configured but **not required** for Day 1.

## Architecture (Day 1)

```text
CLI Client  →  GET Agent Card  →  POST message/send (JSON-RPC)
                      ↓
              Starlette A2A Server
                      ↓
              AgentExecutor → HelloWorldAgent
```

Details: [docs/architecture/sprint-0.md](docs/architecture/sprint-0.md)

## Technology stack (current)

| Layer | Choice |
|-------|--------|
| Language | Python 3.12+ |
| Package manager | `uv` |
| A2A | `a2a-sdk[http-server]` (Starlette + JSON-RPC) |
| Server process | uvicorn |
| Config | pydantic-settings + `.env` |
| LLM (prepared) | LiteLLM → **NVIDIA NIM only** |
| Tests | pytest + pytest-asyncio |

## Project layout

```text
nexus-a2a/
├── agents/hello_agent/   # card, agent, executor, server
├── client/               # A2A discovery + message client
├── config/               # typed settings
├── tests/                # unit + ASGI integration tests
├── docs/architecture/    # sprint notes
├── .env.example
└── pyproject.toml
```

## Installation (Windows / PowerShell)

```powershell
cd "C:\Users\rbhan\OneDrive - iiitkottayam.ac.in\Documents\voice\nexus-a2a"

# Create venv + install runtime + dev deps
uv sync --extra dev

# Local secrets/config (never commit .env)
Copy-Item .env.example .env
```

Activate the venv (optional if you call `.venv\Scripts\python` directly):

```powershell
.\.venv\Scripts\Activate.ps1
```

### Port note

Default agent URL is **`http://127.0.0.1:9999`**. Port `8000` is often taken by other FastAPI apps on Windows.

## Configuration

See `.env.example`. Important variables:

| Variable | Purpose |
|----------|---------|
| `NEXUS_HOST` / `NEXUS_PORT` | Server bind address |
| `NEXUS_AGENT_URL` | URL written into the Agent Card |
| `LLM_PROVIDER` | Must be `nvidia_nim` |
| `LLM_MODEL` | Must start with `nvidia_nim/` |
| `LLM_API_KEY` | NVIDIA key (`nvapi-...`); empty OK for Day 1 |

## Run the Hello World agent

**Terminal 1 — server**

```powershell
cd "C:\Users\rbhan\OneDrive - iiitkottayam.ac.in\Documents\voice\nexus-a2a"
.\.venv\Scripts\python -m agents.hello_agent.server
```

Expected: uvicorn on `http://127.0.0.1:9999`.

**Terminal 2 — client**

```powershell
.\.venv\Scripts\python -m client.a2a_client --text "Hello NEXUS, explain what A2A is."
```

Expected: discovery summary + greeting that echoes your text.

**Inspect Agent Card only**

```powershell
Invoke-RestMethod http://127.0.0.1:9999/.well-known/agent-card.json | ConvertTo-Json -Depth 5
```

## API endpoints (Day 1)

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/.well-known/agent-card.json` | Agent Card discovery |
| `POST` | `/` | A2A JSON-RPC (`message/send`, etc.) |

## Testing

No API key required.

```powershell
.\.venv\Scripts\python -m pytest tests -v
```

- `tests/test_agent.py` — unit (agent, card, NVIDIA-only settings)  
- `tests/test_a2a_integration.py` — in-process ASGI discovery + message/send + JSON-RPC errors  

## Security

- Never commit `.env` (listed in `.gitignore`).  
- Commit `.env.example` only (placeholders).  
- Day 1 agent does not call external LLM APIs in acceptance tests.

## Roadmap (do not implement early)

| Sprint | Focus |
|--------|--------|
| 0 | First A2A agent (this) |
| 1 | Agent-to-agent communication |
| 2 | Task lifecycle + SSE streaming |
| 3 | Multi-agent orchestration + registry |
| 4 | LangGraph + MCP |
| 5 | Production backend (FastAPI gateway, Postgres, Redis, auth) |
| 6 | Observability |
| 7 | Frontend + deployment |

## References

- [A2A Protocol](https://a2a-protocol.org/)  
- [A2A Python SDK](https://github.com/a2aproject/a2a-python)  
- [LiteLLM NVIDIA NIM](https://docs.litellm.ai/docs/providers/nvidia_nim)  
