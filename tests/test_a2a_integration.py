"""Integration tests for the Hello World A2A server.

These tests run the Starlette app in-process via httpx ASGITransport.
No real TCP port and no NVIDIA NIM calls are required.

What we verify
--------------
1. Agent Card discovery over HTTP
2. End-to-end message/send through the official A2A client
3. Server JSON-RPC error handling for malformed / unknown methods
4. HTTP method restrictions on the JSON-RPC endpoint
"""

from __future__ import annotations

import pytest
import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import get_artifact_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from agents.hello_agent.server import create_app
from client.a2a_client import extract_response_text, summarize_agent_card
from config.settings import Settings


@pytest.fixture
def test_settings() -> Settings:
    """Deterministic settings for in-process ASGI tests."""
    return Settings(
        nexus_host="127.0.0.1",
        nexus_port=9999,
        # httpx ASGITransport uses this as a virtual host; no real bind.
        nexus_agent_url="http://testserver",
        nexus_log_level="WARNING",
        llm_provider="nvidia_nim",
        llm_model="nvidia_nim/meta/llama-3.1-8b-instruct",
        llm_api_key="",
    )


@pytest.fixture
def app(test_settings: Settings):
    return create_app(test_settings)


@pytest.fixture
async def http_client(app):
    """Async HTTP client that talks to the ASGI app without opening a port."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
        timeout=30.0,
    ) as client:
        yield client


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_agent_card_discovery(http_client: httpx.AsyncClient) -> None:
    response = await http_client.get("/.well-known/agent-card.json")
    assert response.status_code == 200

    payload = response.json()
    assert payload["name"] == "NEXUS Hello World Agent"
    assert payload["version"] == "0.1.0"
    assert payload["capabilities"]["streaming"] is False
    assert payload["skills"][0]["id"] == "hello_world"
    assert payload["supportedInterfaces"][0]["url"] == "http://testserver"
    assert payload["supportedInterfaces"][0]["protocolBinding"] == "JSONRPC"


@pytest.mark.asyncio
async def test_card_resolver_discovery(http_client: httpx.AsyncClient) -> None:
    resolver = A2ACardResolver(
        httpx_client=http_client,
        base_url="http://testserver",
    )
    card = await resolver.get_agent_card()
    summary = summarize_agent_card(card)

    assert summary.name == "NEXUS Hello World Agent"
    assert summary.url == "http://testserver"
    assert summary.streaming is False
    assert "Hello World Greeting" in summary.skills


# ---------------------------------------------------------------------------
# End-to-end A2A message
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_send_message_end_to_end(http_client: httpx.AsyncClient) -> None:
    resolver = A2ACardResolver(
        httpx_client=http_client,
        base_url="http://testserver",
    )
    card = await resolver.get_agent_card()

    # Reuse the ASGI-backed httpx client so create_client does not open TCP.
    a2a_client = await create_client(
        agent=card,
        client_config=ClientConfig(streaming=False, httpx_client=http_client),
    )
    try:
        request = SendMessageRequest(
            message=new_text_message(
                "Hello NEXUS, explain what A2A is.",
                role=Role.ROLE_USER,
            )
        )

        final_text = ""
        async for chunk in a2a_client.send_message(request):
            assert chunk.WhichOneof("payload") == "task"
            task = chunk.task
            assert task.status.state == TaskState.TASK_STATE_COMPLETED
            assert len(task.artifacts) >= 1
            final_text = extract_response_text(chunk) or get_artifact_text(
                task.artifacts[0]
            )

        assert "NEXUS Hello World Agent" in final_text
        assert "processed it successfully" in final_text
        assert "Hello NEXUS, explain what A2A is." in final_text
    finally:
        await a2a_client.close()


@pytest.mark.asyncio
async def test_send_empty_text_still_completes(
    http_client: httpx.AsyncClient,
) -> None:
    """Empty user text is valid protocol-wise; agent returns a clear message."""
    resolver = A2ACardResolver(
        httpx_client=http_client,
        base_url="http://testserver",
    )
    card = await resolver.get_agent_card()
    a2a_client = await create_client(
        agent=card,
        client_config=ClientConfig(streaming=False, httpx_client=http_client),
    )
    try:
        request = SendMessageRequest(
            message=new_text_message("   ", role=Role.ROLE_USER)
        )
        final_text = ""
        async for chunk in a2a_client.send_message(request):
            final_text = extract_response_text(chunk)

        assert "did not receive any text" in final_text
    finally:
        await a2a_client.close()


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_malformed_jsonrpc_returns_parse_error(
    http_client: httpx.AsyncClient,
) -> None:
    response = await http_client.post(
        "/",
        content="not-json",
        headers={"content-type": "application/json"},
    )
    # JSON-RPC often uses HTTP 200 with an error object in the body.
    assert response.status_code == 200
    body = response.json()
    assert body["jsonrpc"] == "2.0"
    assert body["error"]["code"] == -32700  # Parse error


@pytest.mark.asyncio
async def test_unknown_jsonrpc_method_returns_method_not_found(
    http_client: httpx.AsyncClient,
) -> None:
    response = await http_client.post(
        "/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "totally/unknown",
            "params": {},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["error"]["code"] == -32601  # Method not found
    assert body["id"] == 1


@pytest.mark.asyncio
async def test_jsonrpc_endpoint_rejects_get(
    http_client: httpx.AsyncClient,
) -> None:
    response = await http_client.get("/")
    assert response.status_code == 405
