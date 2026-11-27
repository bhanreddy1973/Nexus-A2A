"""Unit tests for Hello World agent, Agent Card, and settings.

These tests do NOT start uvicorn and do NOT call NVIDIA NIM.
They verify domain logic and card metadata in isolation.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from agents.hello_agent.agent import HelloWorldAgent
from agents.hello_agent.agent_card import build_agent_card, build_hello_skill
from config.settings import Settings


# ---------------------------------------------------------------------------
# Agent initialization + execution
# ---------------------------------------------------------------------------


def test_agent_initializes() -> None:
    agent = HelloWorldAgent()
    assert agent.AGENT_NAME == "NEXUS Hello World Agent"


@pytest.mark.asyncio
async def test_agent_invoke_with_valid_text() -> None:
    agent = HelloWorldAgent()
    reply = await agent.invoke("Hello NEXUS, explain what A2A is.")

    assert "NEXUS Hello World Agent" in reply
    assert "processed it successfully" in reply
    assert "Hello NEXUS, explain what A2A is." in reply


@pytest.mark.asyncio
async def test_agent_invoke_with_empty_text() -> None:
    agent = HelloWorldAgent()
    reply = await agent.invoke("")

    assert "NEXUS Hello World Agent" in reply
    assert "did not receive any text" in reply


@pytest.mark.asyncio
async def test_agent_invoke_strips_whitespace() -> None:
    agent = HelloWorldAgent()
    reply = await agent.invoke("   hi nexus   ")

    assert "You said: hi nexus" in reply
    assert "   hi nexus   " not in reply


# ---------------------------------------------------------------------------
# Agent Card
# ---------------------------------------------------------------------------


def test_hello_skill_fields() -> None:
    skill = build_hello_skill()
    assert skill.id == "hello_world"
    assert skill.name == "Hello World Greeting"
    assert "text/plain" in list(skill.input_modes)
    assert "text/plain" in list(skill.output_modes)


def test_agent_card_uses_settings_url() -> None:
    settings = Settings(
        nexus_agent_url="http://127.0.0.1:9999",
        llm_provider="nvidia_nim",
        llm_model="nvidia_nim/meta/llama-3.1-8b-instruct",
    )
    card = build_agent_card(settings)

    assert card.name == "NEXUS Hello World Agent"
    assert card.version == "0.1.0"
    assert card.capabilities.streaming is False
    assert card.capabilities.extended_agent_card is False
    assert len(card.supported_interfaces) == 1
    assert card.supported_interfaces[0].url == "http://127.0.0.1:9999"
    assert card.supported_interfaces[0].protocol_binding == "JSONRPC"
    assert len(card.skills) == 1
    assert card.skills[0].id == "hello_world"


def test_agent_card_default_modes_are_text() -> None:
    card = build_agent_card(
        Settings(
            llm_provider="nvidia_nim",
            llm_model="nvidia_nim/meta/llama-3.1-8b-instruct",
        )
    )
    assert "text/plain" in list(card.default_input_modes)
    assert "text/plain" in list(card.default_output_modes)


# ---------------------------------------------------------------------------
# Settings — NVIDIA-only policy
# ---------------------------------------------------------------------------


def test_settings_accepts_nvidia_nim_model() -> None:
    settings = Settings(
        llm_provider="nvidia_nim",
        llm_model="nvidia_nim/meta/llama-3.1-8b-instruct",
    )
    assert settings.llm_provider == "nvidia_nim"
    assert settings.llm_model.startswith("nvidia_nim/")


def test_settings_rejects_non_nvidia_provider() -> None:
    with pytest.raises(ValidationError):
        Settings(
            llm_provider="openai",
            llm_model="nvidia_nim/meta/llama-3.1-8b-instruct",
        )


def test_settings_rejects_non_nvidia_model_prefix() -> None:
    with pytest.raises(ValidationError):
        Settings(
            llm_provider="nvidia_nim",
            llm_model="openai/gpt-4o-mini",
        )
