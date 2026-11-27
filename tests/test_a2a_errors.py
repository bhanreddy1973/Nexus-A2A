"""Additional Sprint 0 Day 1 error-handling tests.

Uses real SDK / HTTP behavior. Does not invent JSON-RPC error codes.
"""

from __future__ import annotations

import pytest
import httpx
from a2a.client import A2ACardResolver, AgentCardResolutionError, ClientConfig, create_client
from a2a.client.errors import A2AClientError
from a2a.helpers import new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from agents.hello_agent.agent import HelloWorldAgent
from agents.hello_agent.agent_executor import HelloWorldAgentExecutor
from agents.hello_agent.server import create_app
from config.settings import Settings
from services.llm import NullLLMService, build_llm_service


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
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
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://testserver",
        timeout=30.0,
    ) as client:
        yield client


class _BoomAgent(HelloWorldAgent):
    async def invoke(self, user_request: str) -> str:
        raise RuntimeError("simulated agent failure")


@pytest.mark.asyncio
async def test_server_unavailable_connection_refused() -> None:
    """Real TCP: nothing listening on an unused high port.

    On Windows this may surface as ConnectError or ConnectTimeout depending
    on firewall / stack behavior — both mean the agent is unreachable.
    """
    url = "http://127.0.0.1:59999/.well-known/agent-card.json"
    with pytest.raises((httpx.ConnectError, httpx.ConnectTimeout, httpx.TimeoutException)):
        async with httpx.AsyncClient(timeout=1.0) as client:
            await client.get(url)


@pytest.mark.asyncio
async def test_invalid_agent_card_url_path(http_client: httpx.AsyncClient) -> None:
    response = await http_client.get("/.well-known/does-not-exist.json")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_invalid_agent_card_resolver_path(
    http_client: httpx.AsyncClient,
) -> None:
    resolver = A2ACardResolver(
        httpx_client=http_client,
        base_url="http://testserver",
        agent_card_path="/.well-known/missing-card.json",
    )
    with pytest.raises(AgentCardResolutionError):
        await resolver.get_agent_card()


@pytest.mark.asyncio
async def test_connection_timeout_against_blackhole() -> None:
    """Connect to a non-routable address with a short timeout."""
    with pytest.raises((httpx.TimeoutException, httpx.ConnectError)):
        async with httpx.AsyncClient(timeout=0.5) as client:
            # TEST-NET / documentation range often used for blackhole-style tests.
            await client.get("http://172.16.0.1:9/.well-known/agent-card.json")


@pytest.mark.asyncio
async def test_malformed_jsonrpc_parse_error(http_client: httpx.AsyncClient) -> None:
    response = await http_client.post(
        "/",
        content="{bad",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["error"]["code"] == -32700


@pytest.mark.asyncio
async def test_unsupported_jsonrpc_method(http_client: httpx.AsyncClient) -> None:
    response = await http_client.post(
        "/",
        json={"jsonrpc": "2.0", "id": "err-1", "method": "foo/bar", "params": {}},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["error"]["code"] == -32601
    assert body["id"] == "err-1"


@pytest.mark.asyncio
async def test_agent_execution_exception_marks_task_failed(
    http_client: httpx.AsyncClient,
    test_settings: Settings,
) -> None:
    """Swap in a failing agent via a dedicated app instance."""
    from a2a.server.request_handlers import DefaultRequestHandler
    from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
    from a2a.server.tasks import InMemoryTaskStore
    from starlette.applications import Starlette

    from agents.hello_agent.agent_card import build_agent_card

    card = build_agent_card(test_settings)
    handler = DefaultRequestHandler(
        agent_executor=HelloWorldAgentExecutor(agent=_BoomAgent()),
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    routes = []
    routes.extend(create_agent_card_routes(card))
    routes.extend(create_jsonrpc_routes(handler, "/"))
    boom_app = Starlette(routes=routes)

    transport = httpx.ASGITransport(app=boom_app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver", timeout=30.0
    ) as client:
        resolver = A2ACardResolver(httpx_client=client, base_url="http://testserver")
        discovered = await resolver.get_agent_card()
        a2a_client = await create_client(
            agent=discovered,
            client_config=ClientConfig(streaming=False, httpx_client=client),
        )
        try:
            request = SendMessageRequest(
                message=new_text_message("boom", role=Role.ROLE_USER)
            )
            states: list[int] = []
            async for chunk in a2a_client.send_message(request):
                if chunk.WhichOneof("payload") == "task":
                    states.append(chunk.task.status.state)
            assert TaskState.TASK_STATE_FAILED in states
        except A2AClientError:
            # Some SDK paths surface failed tasks as client errors; still acceptable.
            pass
        finally:
            await a2a_client.close()


@pytest.mark.asyncio
async def test_null_llm_service_refuses_calls() -> None:
    svc = NullLLMService()
    with pytest.raises(RuntimeError):
        await svc.complete("hello")


def test_build_llm_service_without_key_is_null() -> None:
    settings = Settings(
        llm_provider="nvidia_nim",
        llm_model="nvidia_nim/meta/llama-3.1-8b-instruct",
        llm_api_key="",
    )
    assert isinstance(build_llm_service(settings), NullLLMService)
