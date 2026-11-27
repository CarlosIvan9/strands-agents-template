
# Run with: 
# uv run --env-file .env src/strands_agents_template/agent-with-planning.py



from strands.models.openai import OpenAIModel
import asyncio
import logging
import os
from strands import Agent
from strands.vended_plugins.todos import Todos


logger = logging.getLogger(__name__)

model = OpenAIModel(
    client_args={
        "api_key": os.environ["COHERE_API_KEY"],
        "base_url": "https://api.cohere.ai/compatibility/v1",
    },
    model_id="command-a-03-2025",
    # The Compatibility API rejects stream_options; unset the SDK default
    params={"stream_options": None},
)




flights_agent = Agent(
    model=model,
    system_prompt=(
        "You help users plan and find flights and prices."
    ),
    plugins=[Todos()]
)



# If you only want to see the end result
async def main():
    logging.basicConfig(level=logging.DEBUG)
    result = await flights_agent.invoke_async(
        "Plan how to create an open source application to look for flights and prices. Use the todo_write tool."
    )
    todos = flights_agent.state.get("todos") or []
    for todo in todos:
        print(todo["status"], todo["content"])
    logger.info("Done")
    #print("\n".join(block["text"] for block in result.message["content"] if "text" in block))

if __name__ == "__main__":
    asyncio.run(main())


