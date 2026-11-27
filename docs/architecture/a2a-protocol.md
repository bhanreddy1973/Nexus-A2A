# A2A Protocol Notes (Sprint 0 Day 1)

Captured against `a2a-sdk` **1.3.1** using the NEXUS Hello World agent.

## Discovery vs invocation

| Step | Who chooses | Value |
|------|-------------|-------|
| Base URL | You / config | `http://127.0.0.1:9999` |
| Card path | A2A standard (static) | `/.well-known/agent-card.json` |
| RPC endpoint | Card `supportedInterfaces[].url` + JSON-RPC routes | `POST /` |

One discovery GET returns **one** agent’s card. Multiple agents ⇒ multiple base URLs (later: registry).

---

## A. Agent Card discovery

### Request

```http
GET /.well-known/agent-card.json HTTP/1.1
Host: 127.0.0.1:9999
```

**Produced by:** `A2ACardResolver` / any HTTP client  
**Consumed by:** A2A client / future Manager agent

### Response (actual shape from our server)

```json
{
  "name": "NEXUS Hello World Agent",
  "description": "Sprint 0 Day 1 learning agent for the NEXUS platform...",
  "version": "0.1.0",
  "capabilities": {
    "streaming": false,
    "extendedAgentCard": false
  },
  "defaultInputModes": ["text/plain"],
  "defaultOutputModes": ["text/plain"],
  "supportedInterfaces": [
    {
      "url": "http://127.0.0.1:9999",
      "protocolBinding": "JSONRPC",
      "protocolVersion": "1.0"
    }
  ],
  "skills": [
    {
      "id": "hello_world",
      "name": "Hello World Greeting",
      "description": "...",
      "tags": ["nexus", "hello", "sprint-0", "a2a"],
      "examples": ["Hello NEXUS, explain what A2A is.", "Hi there"],
      "inputModes": ["text/plain"],
      "outputModes": ["text/plain"]
    }
  ]
}
```

### Field guide

| Field | Required for Day 1 use? | Meaning |
|-------|-------------------------|---------|
| `name` | yes | Human/agent identity |
| `description` | yes | What this agent is for |
| `version` | yes | Card/agent version string |
| `supportedInterfaces[].url` | yes | Where to send A2A calls |
| `supportedInterfaces[].protocolBinding` | yes | `JSONRPC` here |
| `skills` | yes | Advertised capabilities for matching later |
| `capabilities.streaming` | yes | Must match real server support |
| `defaultInputModes` / `defaultOutputModes` | yes | Default media types |
| `capabilities.extendedAgentCard` | optional | Auth-gated extended card (off in Day 1) |

JSON field names on the wire are often **camelCase** (`supportedInterfaces`) even when Python/protobuf uses snake_case.

---

## B–E. Message send (JSON-RPC)

### C. JSON-RPC method

```text
method: message/send
HTTP:   POST /
```

The SDK client builds the JSON-RPC envelope (`jsonrpc`, `id`, `method`, `params`). Day 1 apps should prefer `create_client` + `SendMessageRequest` over hand-rolled RPC.

### D–E. Message + Parts (params shape we send)

Protobuf/SDK object (before wire encoding), captured from Day 1:

```json
{
  "message": {
    "message_id": "87833030-5f17-4837-a7fa-7987fb86f225",
    "role": "ROLE_USER",
    "parts": [
      { "text": "Hello NEXUS, explain what A2A is." }
    ]
  }
}
```

| Field | Who sets it | Notes |
|-------|-------------|-------|
| `message_id` | SDK helper | Unique per message |
| `role` | Client (`ROLE_USER`) | Distinguishes user vs agent |
| `parts[].text` | Client | Day 1 content |
| `parts[].media_type` | optional | Often omitted for plain text |

---

## F–I. Task result (final response payload)

Non-streaming `message/send` returns a `StreamResponse` whose `task` field is set:

```json
{
  "task": {
    "id": "742256c9-1e78-4efe-9c8d-68e5724120aa",
    "context_id": "931dc4f7-e0ec-4426-86c5-3cd34583f8cd",
    "status": {
      "state": "TASK_STATE_COMPLETED",
      "message": {
        "role": "ROLE_AGENT",
        "parts": [{ "text": "Request is completed!" }]
      }
    },
    "artifacts": [
      {
        "artifact_id": "a9d1fc8d-b310-470a-83a2-85d957fdf365",
        "name": "hello_response",
        "parts": [
          {
            "text": "Hello! I am the NEXUS Hello World Agent. ...",
            "media_type": "text/plain"
          }
        ]
      }
    ],
    "history": [ /* user message + working status messages */ ]
  }
}
```

| Field | Meaning |
|-------|---------|
| `task.id` | Task identifier |
| `task.context_id` | Conversation/context identifier (multi-turn later) |
| `status.state` | Lifecycle: WORKING → COMPLETED (FAILED/CANCELED also exist) |
| `artifacts` | Durable outputs (our hello reply) |
| `history` | Messages related to the task |

**Produced by:** `HelloWorldAgentExecutor` via `TaskUpdater` + `DefaultRequestHandler`  
**Consumed by:** A2A client (`extract_response_text` / artifact helpers)

---

## Observed JSON-RPC errors (real codes)

| Situation | code | Meaning |
|-----------|------|---------|
| Malformed JSON body | `-32700` | Parse error |
| Unknown method | `-32601` | Method not found |

HTTP status is often `200` with an `error` object (JSON-RPC style).

---

## Execution lifecycle (sequence)

```mermaid
sequenceDiagram
    participant C as A2A Client
    participant H as uvicorn/Starlette
    participant J as JSON-RPC routes
    participant R as DefaultRequestHandler
    participant E as AgentExecutor
    participant A as HelloWorldAgent

    C->>H: GET /.well-known/agent-card.json
    H-->>C: AgentCard JSON
    C->>H: POST / message/send
    H->>J: decode JSON-RPC
    J->>R: validate + dispatch
    R->>E: execute(context, event_queue)
    E->>E: Task WORKING
    E->>A: invoke(text)
    A-->>E: reply string
    E->>E: artifact + COMPLETED
    E-->>R: events
    R-->>C: Task JSON (completed + artifact)
```

---

## Layering (LiteLLM later)

```text
A2A transport (server/client/executor)
        ↓
Agent business logic (agents/*/agent.py)
        ↓
LLMService (services/llm.py)  ← NvidiaNimLiteLLMService when keyed
        ↓
config/settings.py (nvidia_nim only)
```

Day 1 Hello World does **not** call LiteLLM. `NullLLMService` / empty `LLM_API_KEY` keeps tests offline.
