
# Run with: 
# uv run --env-file .env src/strands_agents_template/agent-with-planning_v2.py

# Issues with making todos work correctly

from strands.models.openai import OpenAIModel
import asyncio
import logging
import os
from strands import Agent, tool
from strands.hooks import (
    AfterInvocationEvent,
    AfterToolCallEvent,
    AfterModelCallEvent,
    BeforeInvocationEvent,
    BeforeToolCallEvent,
    BeforeToolsEvent,
    HookProvider,
    HookRegistry,
)
from strands.vended_plugins.todos import Todos
from strands.vended_tools.web_fetch import web_fetch
from strands.tools.executors import SequentialToolExecutor
from pathlib import Path

import asyncio
from crawl4ai import AsyncWebCrawler

from langfuse import get_client, observe, propagate_attributes


langfuse = get_client()

# Verify connection
if langfuse.auth_check():
    print("Langfuse client is authenticated and ready!")
else:
    print("Authentication failed. Please check your credentials and host.")
    

logger = logging.getLogger(__name__)


class TodoWritePrintHook(HookProvider):
    def register_hooks(self, registry: HookRegistry, **kwargs: object) -> None:
        registry.add_callback(AfterToolCallEvent, self.print_todos)

    def print_todos(self, event: AfterToolCallEvent) -> None:
        if event.tool_use["name"] == "todo_write":
            logger.info("TODO list:\n%s", event.result)


class TodoWriteFirstHook(HookProvider):
    def __init__(self) -> None:
        self.todo_write_called = False
        self.todo_retry_count = 0

    def register_hooks(self, registry: HookRegistry, **kwargs: object) -> None:
        registry.add_callback(BeforeInvocationEvent, self.reset)
        registry.add_callback(BeforeToolCallEvent, self.require_todo_write_first)
        registry.add_callback(AfterModelCallEvent, self.require_todo_write_before_response)
        logger.info("Registering todo hook")

    def reset(self, event: BeforeInvocationEvent) -> None:
        self.todo_write_called = False
        self.todo_retry_count = 0

    def require_todo_write_first(self, event: BeforeToolCallEvent) -> None:
        if self.todo_write_called:
            return
        if event.tool_use["name"] == "todo_write":
            self.todo_write_called = True
            return
        event.cancel_tool = "You must call todo_write before any other tool. Follow the todo plan afterwards."
        logger.warning("Blocked %s call before todo_write.", event.tool_use["name"])

    def require_todo_write_before_response(self, event: AfterModelCallEvent) -> None:
        if self.todo_write_called or event.exception is not None or event.stop_response is None:
            return
        content = event.stop_response.message["content"]
        tool_uses = [block["toolUse"] for block in content if "toolUse" in block]
        if any(tool_use.get("name") == "todo_write" for tool_use in tool_uses):
            return
        self.todo_retry_count += 1
        if self.todo_retry_count > 3:
            raise RuntimeError("The agent did not call todo_write before responding.")
        if tool_uses:
            return
        event.agent.messages.append(
            {
                "role": "user",
                "content": [
                    {"text": "Before answering, call todo_write to create or update the plan for my request."}
                ],
            }
        )
        event.retry = True


class TodoCompletionHook(HookProvider):
    def __init__(self, max_retries: int = 3) -> None:
        self.max_retries = max_retries
        self.retry_count = 0
        self.resume_pending = False

    def register_hooks(self, registry: HookRegistry, **kwargs: object) -> None:
        registry.add_callback(BeforeInvocationEvent, self.prepare_invocation)
        registry.add_callback(AfterInvocationEvent, self.require_todos_completed)

    def prepare_invocation(self, event: BeforeInvocationEvent) -> None:
        if self.resume_pending:
            self.resume_pending = False
        else:
            self.retry_count = 0

    def require_todos_completed(self, event: AfterInvocationEvent) -> None:
        if event.result is None:
            return

        todos = event.agent.state.get("todos") or []
        unfinished_todos = [
            todo for todo in todos if todo.get("status") != "completed"
        ]
        if todos and not unfinished_todos:
            self.retry_count = 0
            return

        if self.retry_count >= self.max_retries:
            logger.warning(
                "The agent did not complete all todos after %d retries.",
                self.max_retries,
            )
            return

        self.retry_count += 1
        self.resume_pending = True
        event.resume = (
            "Continue with the existing todo list. Use todo_write to update its statuses, "
            "complete every unfinished item, and only then return the final answer."
        )



class WebFetchLimitHook(HookProvider):
    def __init__(self, max_calls: int = 5) -> None:
        self.max_calls = max_calls
        self.calls_this_invocation = 0

    def register_hooks(self, registry: HookRegistry, **kwargs: object) -> None:
        registry.add_callback(BeforeInvocationEvent, self.reset_count)
        registry.add_callback(BeforeToolCallEvent, self.check_tool_call)

    def reset_count(self, event: BeforeInvocationEvent) -> None:
        self.calls_this_invocation = 0

    def check_tool_call(self, event: BeforeToolCallEvent) -> None:
        if event.tool_use["name"] != "web_fetch":
            return

        if self.calls_this_invocation >= self.max_calls:
            event.cancel_tool = (
                f"web_fetch limit reached: at most {self.max_calls} calls per invocation."
            )
            logger.warning("Blocked web_fetch call: per-invocation limit reached.")
            return

        self.calls_this_invocation += 1


model = OpenAIModel(
    client_args={
        "api_key": os.environ["COHERE_API_KEY"],
        "base_url": "https://api.cohere.ai/compatibility/v1",
    },
    model_id="command-a-03-2025",
    # The Compatibility API rejects stream_options; unset the SDK default
    params={"stream_options": None},
)



@tool
async def invoke_generalist_agent(system_prompt: str, user_input: str) -> str:
    """Run a task with a generalist agent using a task-specific system prompt.

    Args:
        system_prompt: Instructions that define the agent's role and approach.
        user_input: The task or question for the agent to handle.

    Returns:
        The agent's response.
    """
    generalist_agent = Agent(
        name="generalist",
        model=model,
        system_prompt=system_prompt,
        callback_handler=None # Prevents printing immediate llm output to the console
    )
    result = await generalist_agent.invoke_async(user_input)
    return str(result)





orchestrator_agent = Agent(
    name="orchestrator",
    model=model,
    system_prompt=(
        "You are an orchestrator agent. "
        "Make sure to delegate tasks following the todo plan."
        "Follow the todo plan step by step. "
        "Use different llm calls for different tasks in the todo plan. "
        "When comparisons are asked by the user, provide the end result in a clear table format."
    ),
    tools = [invoke_generalist_agent],
    tool_executor=SequentialToolExecutor(),
    plugins=[Todos(reminder_interval=1)],
    hooks=[
        TodoWriteFirstHook(),
        TodoCompletionHook(max_retries=2),
        WebFetchLimitHook(max_calls=5),
        TodoWritePrintHook(),
    ],
)


@observe
async def invoke_orchestrator_agent(prompt: str):
    # Add additional attributes (user_id, session_id, metadata, version, tags) to all spans created within this execution scope
    with propagate_attributes(
        user_id="toot_123",
        tags=["agent", "toot-learning-langfuse"],
        metadata={"email": "carlosivanmn9@gmail.com"},
        version="v2.0.0"
    ):
        return await orchestrator_agent.invoke_async(prompt)


async def main():

    logging.basicConfig(level=logging.INFO)
    # logging.basicConfig(level=logging.DEBUG) # For seeing a massive amount of details (also super interesting)
    result = await invoke_orchestrator_agent(
        "Give me 5 suggestions to go on a holiday ranked from best to worst. The requirements are:"
        "* The holiday should be within the European Union."
        "* It should be to a cheap destination."
        "* The destination should have an airport."
        "* The destination should be known for its good food."
        "* The destination should be family-friendly. We are traveling with a buggy."
        "* The destination should be culturally interesting, and different from Belgium."
        "* Include in the suggestions the, " \
        "approximate airbnb cost per night for 2 adults and a child, and reasons for the ranking."
        " Also provide a ranking for each criteria:"
        "* Price"
        "* Food quality"
        "* Family-friendliness"
        "* Cultural interest"
        "* Overall ranking"
    )

    # Inspect all the messages
    logger.info("CONVERSATION HISTORY\n%s", "=" * 60)
    import json
    logger.info("%s", json.dumps(orchestrator_agent.messages, indent=2, default=str))


    # Inspect the Todos plugin state
    logger.info("FINAL TODO STATE\n%s", "=" * 60)

    todos = orchestrator_agent.state.get("todos") or []

    for todo in todos:
        logger.info("[%s] %s", todo["status"], todo["content"])


    logger.info("Done")





if __name__ == "__main__":
    asyncio.run(main())




