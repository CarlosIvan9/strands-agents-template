
# Run with: 
# uv run --env-file .env src/strands_agents_template/agent-with-planning.py



from strands.models.openai import OpenAIModel
import asyncio
import logging
import os
from strands import Agent
from strands.vended_plugins.todos import Todos


logger = logging.getLogger(__name__)

# --------------------------------------------------
# Model configuration
# --------------------------------------------------

model = OpenAIModel(
    client_args={
        "api_key": os.environ["COHERE_API_KEY"],
        "base_url": "https://api.cohere.ai/compatibility/v1",
    },
    model_id="command-a-03-2025",
    # The Compatibility API rejects stream_options; unset the SDK default
    params={"stream_options": None},
)


# --------------------------------------------------
# Agent configuration
# --------------------------------------------------


agent = Agent(
    model=model,
    system_prompt="""
    You are a senior software architect and technical project planner.

    Your responsibility is to transform software ideas into
    detailed, implementation-ready development plans.

    When handling complex requests:

    1. Break the objective into smaller, actionable tasks.
    2. Use the todo_write tool to create a development plan.
    3. Work through the tasks in a logical order.
    4. Update the todo list as you make progress.
    5. Keep exactly one task in progress at a time.
    6. Consider dependencies between tasks.
    7. Provide concrete technical recommendations.
    8. Produce a final implementation blueprint.

    Do not invent facts about external APIs or providers.
    Clearly distinguish assumptions from verified information.

    For this demonstration, leave the todo list populated
    when finished, with completed statuses, so that the
    application can inspect the final state.
    """,
    plugins=[
        Todos(reminder_interval=1)
    ],
)

# --------------------------------------------------
# Main execution
# --------------------------------------------------

async def main():

    logging.basicConfig(level=logging.DEBUG)

    task = """
    I want to build an open-source flight price tracking
    application.

    The application should allow users to:

    - Search for flights between airports.
    - Compare prices from different flight providers.
    - Track flight prices over time.
    - Receive notifications when prices decrease.

    Help me transform this idea into an implementation-ready
    development plan.

    I want you to:

    1. Analyse the functional requirements.
    2. Identify possible flight data providers and their APIs.
    3. Design a suitable software architecture.
    4. Propose a database schema.
    5. Define the backend API endpoints.
    6. Identify the main development milestones.
    7. Define a testing strategy.
    8. Produce a final technical implementation blueprint.

    Use the todo_write tool to manage your progress.

    Work through the tasks systematically, updating their
    statuses as you progress.

    Leave the completed todo list in agent state.
    """

    result = await agent.invoke_async(task)

    # Print the final response
    print("\n" + "=" * 60)
    print("FINAL RESPONSE")
    print("=" * 60)

    for block in result.message["content"]:
        if "text" in block:
            print(block["text"])

    # Inspect the Todos plugin state
    print("\n" + "=" * 60)
    print("FINAL TODO STATE")
    print("=" * 60)

    todos = agent.state.get("todos") or []

    for todo in todos:
        print(f"[{todo['status']}] {todo['content']}")

    logger.info("Done")


if __name__ == "__main__":
    asyncio.run(main())