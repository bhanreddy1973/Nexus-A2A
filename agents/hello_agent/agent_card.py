"""Agent Card for the NEXUS Hello World agent.

An Agent Card is the public discovery document for an A2A agent. Clients
fetch it from ``/.well-known/agent-card.json`` before sending tasks.

This module only builds metadata. It does not run the agent or talk to
NVIDIA NIM. Keeping the card separate from execution lets us change the
implementation later without breaking discovery contracts.
"""

from __future__ import annotations

from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
)

from config.settings import Settings, get_settings


def build_hello_skill() -> AgentSkill:
    """Describe the single skill this Day 1 agent advertises.

    Skills are how a future Manager agent will match work to specialists.
    For Sprint 0 we advertise one simple text skill.
    """
    return AgentSkill(
        id="hello_world",
        name="Hello World Greeting",
        description=(
            "Accepts a short text message and returns a deterministic "
            "NEXUS Hello World acknowledgment. Used to learn A2A, not LLM reasoning."
        ),
        tags=["nexus", "hello", "sprint-0", "a2a"],
        examples=[
            "Hello NEXUS, explain what A2A is.",
            "Hi there",
        ],
        input_modes=["text/plain"],
        output_modes=["text/plain"],
    )


def build_agent_card(settings: Settings | None = None) -> AgentCard:
    """Build the public Agent Card for the Hello World A2A server.

    Parameters
    ----------
    settings:
        Optional settings override (useful in tests). Defaults to
        ``get_settings()`` so the card URL matches ``NEXUS_AGENT_URL``.

    Notes
    -----
    - ``streaming=False``: Day 1 does not implement SSE yet (Sprint 2).
    - ``extended_agent_card=False``: no authenticated extended card yet.
    - Protocol binding is JSON-RPC over HTTP, matching the official SDK tutorial.
    """
    cfg = settings or get_settings()
    skill = build_hello_skill()

    return AgentCard(
        name="NEXUS Hello World Agent",
        description=(
            "Sprint 0 Day 1 learning agent for the NEXUS platform. "
            "Demonstrates A2A discovery, messaging, and task responses."
        ),
        version="0.1.0",
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        capabilities=AgentCapabilities(
            streaming=False,
            extended_agent_card=False,
        ),
        supported_interfaces=[
            AgentInterface(
                protocol_binding="JSONRPC",
                url=cfg.nexus_agent_url,
                protocol_version="1.0",
            )
        ],
        skills=[skill],
    )
