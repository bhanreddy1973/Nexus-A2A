"""A2A AgentExecutor for the NEXUS Hello World agent.

Why this file exists
--------------------
The AgentExecutor is the bridge between the A2A protocol and our domain
agent (``HelloWorldAgent``).

The HTTP/JSON-RPC server never calls ``HelloWorldAgent`` directly. It
calls ``execute()`` / ``cancel()`` on this class. That keeps transport
concerns (tasks, events, artifacts) out of business logic.
"""

from __future__ import annotations

import logging

from a2a.helpers import (
    get_message_text,
    new_task_from_user_message,
    new_text_message,
    new_text_part,
)
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import TaskState

from agents.hello_agent.agent import HelloWorldAgent

logger = logging.getLogger(__name__)


class HelloWorldAgentExecutor(AgentExecutor):
    """Translate A2A requests into HelloWorldAgent calls and task events.

    Execution flow (message/send)
    -----------------------------
    1. Ensure a Task exists (create from user message if needed).
    2. Emit WORKING status.
    3. Extract user text from the Message.
    4. Call ``HelloWorldAgent.invoke``.
    5. Attach the reply as a text Artifact.
    6. Emit COMPLETED status.
    """

    def __init__(self, agent: HelloWorldAgent | None = None) -> None:
        # Dependency injection keeps unit tests simple: pass a fake agent.
        self.agent = agent or HelloWorldAgent()

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Handle an incoming A2A message/send (or streaming equivalent)."""
        if context.message is None:
            raise ValueError("RequestContext.message is required to execute a task")

        # 1) Task identity — A2A tracks work as Tasks, not bare chat turns.
        if context.current_task:
            task = context.current_task
        else:
            task = new_task_from_user_message(context.message)
            await event_queue.enqueue_event(task)

        logger.info(
            "execute start task_id=%s context_id=%s",
            task.id,
            task.context_id,
        )

        updater = TaskUpdater(
            event_queue=event_queue,
            task_id=task.id,
            context_id=task.context_id,
        )

        try:
            # 2) WORKING — client can observe progress (important for long tasks later).
            await updater.update_status(
                state=TaskState.TASK_STATE_WORKING,
                message=new_text_message("Processing request..."),
            )
            logger.info("task_id=%s status=WORKING", task.id)

            # 3) Extract plain text from Message Parts.
            query = get_message_text(context.message)
            logger.info(
                "task_id=%s agent_execution_start input_chars=%d",
                task.id,
                len(query),
            )
            result = await self.agent.invoke(user_request=query)
            logger.info(
                "task_id=%s agent_execution_complete output_chars=%d",
                task.id,
                len(result),
            )

            # 4) Artifact — durable output of the task (not just a chat bubble).
            await updater.add_artifact(
                parts=[new_text_part(text=result, media_type="text/plain")],
                name="hello_response",
            )
            logger.info("task_id=%s artifact=hello_response generated", task.id)

            # 5) COMPLETED — terminal success state for this Day 1 flow.
            await updater.update_status(
                state=TaskState.TASK_STATE_COMPLETED,
                message=new_text_message("Request is completed!"),
            )
            logger.info("task_id=%s status=COMPLETED", task.id)
        except Exception:
            # Mark protocol task FAILED; do not leak internals to the client message.
            logger.exception("task_id=%s agent_execution_failed", task.id)
            await updater.failed(
                message=new_text_message("Agent execution failed.")
            )
            return

    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Mark the current task canceled when the client requests cancel.

        Day 1 work is instantaneous, so cancel is mostly protocol practice.
        Later sprints will stop long-running work here.
        """
        task = context.current_task
        if task is None:
            raise ValueError("No current task to cancel")

        updater = TaskUpdater(
            event_queue=event_queue,
            task_id=task.id,
            context_id=task.context_id,
        )
        await updater.cancel(message=new_text_message("Task canceled by client."))
        logger.info("Task %s canceled", task.id)
