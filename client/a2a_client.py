"""A2A client for discovering and calling the NEXUS Hello World agent.

Why this file exists
--------------------
In a distributed agent system, callers must not import another agent's
Python classes. They:

1. Discover the Agent Card over HTTP.
2. Send an A2A JSON-RPC request to the URL advertised on the card.
3. Read the Task / Artifact response.

This module wraps the official ``a2a-sdk`` client so Day 1 demos stay short
and readable.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from dataclasses import dataclass

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import (
    get_artifact_text,
    get_message_text,
    get_stream_response_text,
    new_text_message,
)
from a2a.types import AgentCard, Role, SendMessageRequest, StreamResponse

from config.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DiscoveryResult:
    """Human-friendly summary of a discovered Agent Card."""

    name: str
    description: str
    version: str
    url: str
    streaming: bool
    skills: list[str]


def summarize_agent_card(card: AgentCard) -> DiscoveryResult:
    """Extract the fields we care about for Day 1 demos/logging."""
    interface_url = ""
    if card.supported_interfaces:
        interface_url = card.supported_interfaces[0].url

    return DiscoveryResult(
        name=card.name,
        description=card.description,
        version=card.version,
        url=interface_url,
        streaming=bool(card.capabilities.streaming),
        skills=[skill.name for skill in card.skills],
    )


async def discover_agent_card(base_url: str) -> AgentCard:
    """Fetch ``/.well-known/agent-card.json`` from ``base_url``.

    Parameters
    ----------
    base_url:
        Agent origin, e.g. ``http://127.0.0.1:8000`` (no card path).
    """
    async with httpx.AsyncClient(timeout=30.0) as httpx_client:
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url.rstrip("/"),
        )
        logger.info("agent_card_discovery_start base_url=%s", base_url.rstrip("/"))
        card = await resolver.get_agent_card()
        logger.info(
            "agent_card_discovery_ok name=%s version=%s interfaces=%d skills=%d",
            card.name,
            card.version,
            len(card.supported_interfaces),
            len(card.skills),
        )
        return card


def extract_response_text(chunk: StreamResponse) -> str:
    """Pull readable text out of a single ``StreamResponse`` chunk.

    Non-streaming ``message/send`` typically returns one chunk whose
    ``task`` field is set (completed task + artifacts). Streaming returns
    multiple chunks (status_update / artifact_update / ...).
    """
    # Prefer official helper when it finds text in the active oneof.
    helper_text = get_stream_response_text(chunk)
    if helper_text:
        return helper_text

    which = chunk.WhichOneof("payload")
    if which == "task":
        task = chunk.task
        texts: list[str] = []
        for artifact in task.artifacts:
            text = get_artifact_text(artifact)
            if text:
                texts.append(text)
        if texts:
            return "\n".join(texts)
        if task.status.message.parts:
            return get_message_text(task.status.message)
    if which == "message":
        return get_message_text(chunk.message)
    if which == "artifact_update":
        return get_artifact_text(chunk.artifact_update.artifact)
    if which == "status_update" and chunk.status_update.status.message.parts:
        return get_message_text(chunk.status_update.status.message)
    return ""


async def send_text_message(
    base_url: str,
    text: str,
    *,
    streaming: bool = False,
) -> str:
    """Discover the agent, send a user text message, return reply text.

    Flow
    ----
    User text
      → Agent Card discovery
      → ``create_client`` (official SDK)
      → ``SendMessageRequest`` with a ROLE_USER text message
      → collect ``StreamResponse`` chunks
      → extract artifact/message text
    """
    card = await discover_agent_card(base_url)
    summary = summarize_agent_card(card)
    print("=== Agent discovery ===")
    print(f"Name        : {summary.name}")
    print(f"Description : {summary.description}")
    print(f"Version     : {summary.version}")
    print(f"URL         : {summary.url}")
    print(f"Streaming   : {summary.streaming}")
    print(f"Skills      : {', '.join(summary.skills) or '(none)'}")
    print()

    # Day 1 agent advertises streaming=False; keep client aligned.
    config = ClientConfig(streaming=streaming)
    client = await create_client(agent=card, client_config=config)
    try:
        message = new_text_message(text, role=Role.ROLE_USER)
        request = SendMessageRequest(message=message)

        print("=== Sending A2A message ===")
        print(f"Text: {text}")
        print()

        logger.info("a2a_message_send_start streaming=%s", streaming)
        final_text = ""
        async for chunk in client.send_message(request):
            piece = extract_response_text(chunk)
            which = chunk.WhichOneof("payload")
            if which == "task":
                logger.info(
                    "a2a_response payload=task task_id=%s context_id=%s state=%s",
                    chunk.task.id,
                    chunk.task.context_id,
                    chunk.task.status.state,
                )
            else:
                logger.debug("a2a_response payload=%s", which)
            if piece:
                final_text = piece

        logger.info("a2a_message_send_complete output_chars=%d", len(final_text))
        return final_text
    finally:
        await client.close()


async def _async_main(base_url: str, text: str) -> None:
    result = await send_text_message(base_url, text, streaming=False)
    print("=== Agent response ===")
    print(result or "(empty response)")


def main() -> None:
    """CLI entry: discover + message the local Hello World agent."""
    settings = get_settings()
    parser = argparse.ArgumentParser(description="NEXUS A2A Day 1 client")
    parser.add_argument(
        "--base-url",
        default=settings.nexus_agent_url,
        help="Agent base URL (default: NEXUS_AGENT_URL from settings)",
    )
    parser.add_argument(
        "--text",
        default="Hello NEXUS, explain what A2A is.",
        help="User message text to send",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, settings.nexus_log_level, logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    asyncio.run(_async_main(args.base_url, args.text))


if __name__ == "__main__":
    main()
