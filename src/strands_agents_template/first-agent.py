import os

from strands import Agent
from strands.models.openai import OpenAIModel

from strands.vended_tools import notebook


model = OpenAIModel(
    client_args={
        "api_key": os.environ["COHERE_API_KEY"],
        "base_url": "https://api.cohere.ai/compatibility/v1",
    },
    model_id="command-a-03-2025",
    # The Compatibility API rejects stream_options; unset the SDK default
    params={"stream_options": None},
)


# First easy example.
agent = Agent(
    model=model
    )
response = agent("Explain tool calling in one sentence.")
print(response)


