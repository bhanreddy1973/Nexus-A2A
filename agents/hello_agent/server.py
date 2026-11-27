"""A2A HTTP server for the NEXUS Hello World agent.

Why this file exists
--------------------
This is the process boundary: it binds a TCP port and exposes:

1. ``GET  /.well-known/agent-card.json`` — discovery (Agent Card)
2. ``POST /`` (JSON-RPC) — A2A methods such as message/send

Internally:

    HTTP (uvicorn + Starlette)
            │
            ▼
    create_agent_card_routes / create_jsonrpc_routes
            │
            ▼
    DefaultRequestHandler  (+ InMemoryTaskStore)
            │
            ▼
    HelloWorldAgentExecutor
            │
            ▼
    HelloWorldAgent

A2A transport today is JSON-RPC over HTTP. The SDK builds the Starlette
routes; we assemble them into an app and run uvicorn.
"""

from __future__ import annotations

import logging

import uvicorn
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from agents.hello_agent.agent_card import build_agent_card
from agents.hello_agent.agent_executor import HelloWorldAgentExecutor
from config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log method + path for every HTTP request (Day 1 observability)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        logger.info("HTTP %s %s", request.method, request.url.path)
        response = await call_next(request)
        logger.info(
            "HTTP %s %s -> %s",
            request.method,
            request.url.path,
            response.status_code,
        )
        return response


def create_app(settings: Settings | None = None) -> Starlette:
    """Build the Starlette ASGI app (usable by uvicorn and tests).

    Parameters
    ----------
    settings:
        Optional override for tests. Defaults to ``get_settings()``.
    """
    cfg = settings or get_settings()
    agent_card = build_agent_card(cfg)

    request_handler = DefaultRequestHandler(
        agent_executor=HelloWorldAgentExecutor(),
        task_store=InMemoryTaskStore(),
        agent_card=agent_card,
        # No extended card in Day 1 (capabilities.extended_agent_card=False).
    )

    routes: list[Route] = []
    # Discovery endpoint — clients fetch this before sending tasks.
    routes.extend(create_agent_card_routes(agent_card))
    # JSON-RPC endpoint at "/" — message/send, tasks/get, cancel, etc.
    routes.extend(create_jsonrpc_routes(request_handler, "/"))

    app = Starlette(routes=routes)
    app.add_middleware(RequestLoggingMiddleware)

    logger.info(
        "A2A app created for %r at %s",
        agent_card.name,
        cfg.nexus_agent_url,
    )
    return app


def run(settings: Settings | None = None) -> None:
    """Start uvicorn with host/port from settings."""
    cfg = settings or get_settings()

    logging.basicConfig(
        level=getattr(logging, cfg.nexus_log_level, logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    app = create_app(cfg)
    logger.info(
        "server_startup host=%s port=%s agent_url=%s log_level=%s",
        cfg.nexus_host,
        cfg.nexus_port,
        cfg.nexus_agent_url,
        cfg.nexus_log_level,
    )
    # uvicorn owns the event loop; pass the ASGI app object directly.
    uvicorn.run(
        app,
        host=cfg.nexus_host,
        port=cfg.nexus_port,
        log_level=cfg.nexus_log_level.lower(),
    )


if __name__ == "__main__":
    run()
