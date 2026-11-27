# Sprint 0 – Foundation and First A2A Agent

## Goal

Build one working A2A-compatible **Hello World** agent so we understand the protocol before adding multi-agent orchestration, LangGraph, MCP, or NVIDIA NIM calls.

**Day 1 outcome:** discover Agent Card → send message → receive completed task artifact → tests pass.

## What we built

| Component | Path | Responsibility |
|-----------|------|----------------|
| Settings | `config/settings.py` | Host/port/URL + NVIDIA-only LLM config from env |
| Agent Card | `agents/hello_agent/agent_card.py` | Public discovery metadata |
| Agent | `agents/hello_agent/agent.py` | Deterministic domain logic (no LLM yet) |
| AgentExecutor | `agents/hello_agent/agent_executor.py` | A2A task/events/artifacts bridge |
| Server | `agents/hello_agent/server.py` | Starlette + uvicorn HTTP front door |
| Client | `client/a2a_client.py` | Discover card + `message/send` |
| Tests | `tests/` | Unit + in-process ASGI integration |

## Architecture (Day 1)

```text
User / pytest / CLI
        │
        ▼
 A2A Client (a2a-sdk)
        │
        ├─ GET  /.well-known/agent-card.json     ← discovery (one agent)
        │
        └─ POST /  (JSON-RPC message/send)       ← invocation
                │
                ▼
         Starlette + uvicorn
                │
                ▼
         DefaultRequestHandler + InMemoryTaskStore
                │
                ▼
         HelloWorldAgentExecutor
                │
                ▼
         HelloWorldAgent.invoke(text) → string
                │
                ▼
         Artifact + TASK_STATE_COMPLETED
                │
                ▼
         JSON-RPC response → client prints text
```

## Agent Card discovery (important mental model)

Two different pieces:

1. **Base URL** (you configure): `http://127.0.0.1:9999`  
   - Comes from `NEXUS_AGENT_URL` / CLI `--base-url`  
   - Answers: “which process do I talk to?”

2. **Card path** (A2A protocol standard, static): `/.well-known/agent-card.json`  
   - Default in `A2ACardResolver`  
   - Registered by `create_agent_card_routes(...)`  
   - Answers: “give me this agent’s business card”

**Discovery fetches one card per base URL.** It does not find all agents on the machine. Multiple agents ⇒ multiple base URLs (usually multiple local ports), then later a **registry** (Sprint 3).

## End-to-end execution flow

1. Start server: binds `NEXUS_HOST:NEXUS_PORT`, serves card + JSON-RPC.  
2. Client loads settings / `--base-url`.  
3. `GET {base}/.well-known/agent-card.json` → name, skills, `supportedInterfaces[0].url`.  
4. `create_client(agent=card, streaming=False)`.  
5. Build `SendMessageRequest` with `ROLE_USER` text message.  
6. `POST {url}/` JSON-RPC `message/send`.  
7. Handler creates/loads **Task**, calls `AgentExecutor.execute`.  
8. Executor: WORKING → `agent.invoke` → artifact → COMPLETED.  
9. Client reads artifact text from `StreamResponse` (task payload).  

## Protocol concepts (Sprint 0 subset)

| Concept | Meaning in Day 1 |
|---------|------------------|
| Agent Card | JSON discovery document |
| Message | User/agent content made of Parts |
| Part | Here: `text/plain` |
| Task | Unit of work with lifecycle states |
| Artifact | Durable task output (our hello reply) |
| JSON-RPC | Transport envelope over HTTP POST `/` |
| EventQueue | Executor pushes status/artifact events |

Task states we use: `WORKING`, `COMPLETED` (cancel path exists for protocol practice).

## Example payloads (shape)

### Agent Card (response excerpt)

```json
{
  "name": "NEXUS Hello World Agent",
  "version": "0.1.0",
  "capabilities": { "streaming": false, "extendedAgentCard": false },
  "supportedInterfaces": [
    { "url": "http://127.0.0.1:9999", "protocolBinding": "JSONRPC", "protocolVersion": "1.0" }
  ],
  "skills": [{ "id": "hello_world", "name": "Hello World Greeting" }]
}
```

### JSON-RPC errors observed

| Situation | HTTP | JSON-RPC code |
|-----------|------|----------------|
| Body is not JSON | 200 | `-32700` parse error |
| Unknown method | 200 | `-32601` method not found |
| `GET /` | 405 | (not JSON-RPC) |

## Engineering trade-offs (Day 1)

| Choice | Why | Later change |
|--------|-----|--------------|
| Deterministic agent | Learn A2A without LLM flakiness | LiteLLM + NVIDIA NIM |
| `streaming=False` | Honest capability advertisement | Sprint 2 SSE |
| `InMemoryTaskStore` | Zero infra | Postgres / Redis |
| Port **9999** | Avoid clash with common FastAPI `:8000` | Compose / K8s URLs |
| NVIDIA-only settings | Project LLM policy | Keep; other providers rejected |
| One agent, one URL | Correct A2A mental model | Registry + many agents |

## SDK versions locked in practice

- Python 3.12  
- `a2a-sdk` 1.3.1 (`http-server` extra → Starlette)  
- Official patterns: `create_agent_card_routes`, `create_jsonrpc_routes`, `DefaultRequestHandler`, `create_client`, `A2ACardResolver`

## Acceptance checklist (Day 1)

- [x] Environment with `uv` + venv  
- [x] Project structure + `.env.example` (no secrets committed)  
- [x] Hello World agent + Agent Card + server + client  
- [x] Client discovers card and receives reply  
- [x] Unit + integration tests (17 passed)  
- [x] This document + README Windows instructions  

## Protocol deep dive

Annotated discovery + `message/send` payloads (captured from the live stack):
[a2a-protocol.md](./a2a-protocol.md)

## LiteLLM preparation (no live call on Day 1)

- Protocol stays in `server` / `agent_executor` / `client`
- Business logic stays in `agents/hello_agent/agent.py`
- Future model calls go through `services/llm.py` (`NvidiaNimLiteLLMService`)
- Settings enforce `nvidia_nim` only

## Explicitly out of scope (do not pull forward)

Multi-agent orchestration, LangGraph, MCP, Postgres/Redis, auth, OpenTelemetry, Next.js, Kubernetes.
