
# Run with: 
# uv run --env-file .env src/strands_agents_template/agent-with-planning.py

# Issues with making todos work correctly

from strands.models.openai import OpenAIModel
import asyncio
import logging
import os
from strands import Agent, tools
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
from pathlib import Path

import asyncio
from crawl4ai import AsyncWebCrawler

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
        event.cancel_tool = "You must call todo_write before any other tool."
        logger.warning("Blocked %s call before todo_write.", event.tool_use["name"])

    def require_todo_write_before_response(self, event: AfterModelCallEvent) -> None:
        if self.todo_write_called or event.exception is not None or event.stop_response is None:
            return
        content = event.stop_response.message["content"]
        tool_uses = [block["toolUse"] for block in content if "toolUse" in block]
        if any(tool_use.get("name") == "todo_write" for tool_use in tool_uses):
            return
        self.todo_retry_count += 1
        if self.todo_retry_count > 2:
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
    def __init__(self, max_retries: int = 2) -> None:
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




# agent = Agent(
#     model=model,
#     system_prompt=(
#         "You are a general purpose assistant. "
#         "1. Use always the todo_write tool to make a plan for all the steps required to satisfy the user request."
#         "2. Use web_fetch to gather public data from the web when needed. You are only allowed to web_fetch sites coming from:" \
#         "https://schoolvakanties-be.be/2027" \
#         "https://en.wikipedia.org/wiki/D%C3%BCsseldorf_Airport#Airlines_and_destinations" \
#         "https://www.thediscoveriesof.com/ultimate-europe-bucket-list/"
#         "3- Provide the information in a clear and table format."

#     ),
#     tools = [web_fetch],
#     plugins=[Todos(reminder_interval=1)],
#     hooks=[
#         TodoWriteFirstHook(),
#         WebFetchLimitHook(max_calls=5),
#         TodoWritePrintHook(),
#     ],
# )

agent = Agent(
    model=model,
    system_prompt=(
        "You are a travel advisory assistant. "
        "Use different llm calls for different tasks in the todo plan. "
        "* When comparisons are asked by the user, provide the information in a clear and table format."
    ),
    # system_prompt=(
    #     "You are a travel advisory assistant. "
    #     "1. Use always the todo_write tool to make a plan for all the steps required to satisfy the user request."
    #     "2. Use web_fetch to gather public data from the web when needed. You are only allowed to web_fetch sites coming from:" \
    #     "https://schoolvakanties-be.be/2027" \
    #     "https://en.wikipedia.org/wiki/D%C3%BCsseldorf_Airport#Airlines_and_destinations" \
    #     "https://www.thediscoveriesof.com/ultimate-europe-bucket-list/"
    #     "3- Provide the information in a clear and table format."
    # ),
    # tools = [web_fetch],
    plugins=[Todos(reminder_interval=1)],
    hooks=[
        TodoWriteFirstHook(),
        TodoCompletionHook(max_retries=2),
        WebFetchLimitHook(max_calls=5),
        TodoWritePrintHook(),
    ],
)



async def main():
    logging.basicConfig(level=logging.INFO)
    # logging.basicConfig(level=logging.DEBUG) # For seeing a massive amount of details (also super interesting)
    result = await agent.invoke_async(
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

    # result = await agent.invoke_async(
    #     "Give me 5 suggestions to go on a holiday ranked from best to worst. The requirements are:"
    #     "1. The holiday should be within the European Union."
    #     "2. It should be to a cheap destination."
    #     "3. The flights should be from Dusseldorf."
    #     "4. Only the eurowings airline should be used."
    #     "5. The trip needs to happen during the 2027 easter schoolvakantie in Belgium."
    #     "6. The destination should be known for its good food."
    #     "7. The destination should be family-friendly. We are traveling with a buggy."
    #     "8. The destination should be culturally interesting, and different from Belgium."
    #     "Include in the suggestions the, " \
    #     "approximate cost for 2 adults and a child, and reasons for the ranking."
        
    # )

    # Inspect all the messages
    logger.info("CONVERSATION HISTORY\n%s", "=" * 60)
    import json
    logger.info("%s", json.dumps(agent.messages, indent=2, default=str))


    # Inspect the Todos plugin state
    logger.info("FINAL TODO STATE\n%s", "=" * 60)

    todos = agent.state.get("todos") or []

    for todo in todos:
        logger.info("[%s] %s", todo["status"], todo["content"])


    logger.info("Done")


# async def main():
#     async with AsyncWebCrawler() as crawler:
#         result = await crawler.arun(
#             url="https://en.wikipedia.org/wiki/D%C3%BCsseldorf_Airport#Airlines_and_destinations"
#         )
#         if result.success:
#             output_file = Path("dusseldorf_airport.md")
#             output_file.write_text(
#                 result.markdown,
#                 encoding="utf-8"
#             )
#             print(f"Markdown saved to: {output_file.resolve()}")



if __name__ == "__main__":
    asyncio.run(main())


