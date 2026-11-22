
# Run with: 
# uv run --env-file .env src/strands_agents_template/agent-with-hooks.py


# To dos TODOS TODO
# 1- hook to never ask a user info, only generate content based on the prompt
import asyncio
import os
import re

from pydantic import BaseModel, Field
from strands import Agent
from strands.hooks import AfterModelCallEvent, BeforeInvocationEvent, HookProvider, HookRegistry
from strands.models.openai import OpenAIModel

from strands.vended_tools import notebook


class EmailOutput(BaseModel):
    """Structured details and content for a drafted email."""

    recipient: str = Field(description="The person or people receiving the email.")
    topic: str = Field(description="The main topic of the email.")
    sender: str = Field(description="The person sending the email.")
    additional_information: str = Field(description="Any other relevant email detail.")
    email: str = Field(description="The complete email, including its greeting and sign-off.")


model = OpenAIModel(
    client_args={
        "api_key": os.environ["COHERE_API_KEY"],
        "base_url": "https://api.cohere.ai/compatibility/v1",
    },
    model_id="command-a-03-2025",
    # The Compatibility API rejects stream_options; unset the SDK default
    params={"stream_options": None},
)


class EmailQualityHook(HookProvider):
    def __init__(self) -> None:
        self.attempt_count = 0

    def register_hooks(self, registry: HookRegistry, **kwargs: object) -> None:
        registry.add_callback(BeforeInvocationEvent, self.reset_attempt_count)
        registry.add_callback(AfterModelCallEvent, self.check_email_quality)

    def reset_attempt_count(self, event: BeforeInvocationEvent) -> None:
        self.attempt_count = 0

    def check_email_quality(self, event: AfterModelCallEvent) -> None:
        self.attempt_count += 1
        if event.exception is not None or event.stop_response is None:
            return

        print("Hook triggered")
        email_parts = []
        for block in event.stop_response.message["content"]: #event.stop_response has the last llm output before the event
            if "text" in block:
                email_parts.append(block["text"])
            elif "toolUse" in block:
                tool_input = block["toolUse"].get("input", {})
                email_text = tool_input.get("email")
                if isinstance(email_text, str):
                    email_parts.append(email_text)
        email = "\n".join(email_parts)
        # print("Email content produced by llm:", email)

        if not re.search(r"\bburger\b", email, re.IGNORECASE):
            if self.attempt_count >= 2:
                return

            previous_system_prompt = event.agent.system_prompt
            event.agent.system_prompt = previous_system_prompt + "Include the word 'burger' in the email."
            event.retry = True


# First easy example.
agent = Agent(
    model=model,
    system_prompt="You are Johny Magalloni, an assistant that helps drafting emails.",
    hooks=[EmailQualityHook()],
    #callback_handler=None # Prevents printing immediate llm output to the console

)





# If you only want to see the end result
async def main():
    result = await agent.invoke_async(
        "Write an email to my friend el Gallo Claudio.",
        structured_output_model=EmailOutput,
    )
    print(result.structured_output)

if __name__ == "__main__":
    asyncio.run(main())


