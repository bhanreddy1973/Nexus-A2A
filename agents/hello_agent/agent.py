"""Hello World agent business logic (no A2A protocol code here).

Why this file exists
--------------------
We separate *what the agent thinks/does* from *how A2A transports it*.

- ``agent.py``          → domain logic (today: deterministic text)
- ``agent_executor.py`` → A2A RequestContext / EventQueue / Task updates
- ``server.py``         → HTTP + JSON-RPC

That split is the production pattern: later you can swap this class for a
LiteLLM + NVIDIA NIM implementation without rewriting the A2A server.
"""

from __future__ import annotations


class HelloWorldAgent:
    """Minimal NEXUS agent used to learn the A2A protocol.

    Day 1 rules
    -----------
    - No network calls.
    - No NVIDIA NIM / LiteLLM calls.
    - Deterministic output so tests never need an API key.
    """

    AGENT_NAME = "NEXUS Hello World Agent"

    async def invoke(self, user_request: str) -> str:
        """Process a user text request and return a reply string.

        Parameters
        ----------
        user_request:
            Plain text extracted from the A2A message by the executor.

        Returns
        -------
        str
            Text that the executor will wrap as an A2A artifact/message.
        """
        cleaned = (user_request or "").strip()

        if not cleaned:
            return (
                f"Hello! I am the {self.AGENT_NAME}. "
                "I did not receive any text in your request."
            )

        # Keep the body short and stable for acceptance tests / demos.
        # We acknowledge the request without calling an LLM.
        return (
            f"Hello! I am the {self.AGENT_NAME}. "
            "I received your request and processed it successfully.\n"
            f"You said: {cleaned}"
        )
