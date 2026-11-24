
# Run with: 
# uv run --env-file .env src/strands_agents_template/agent-with-hooks.py


import asyncio
import logging
import os

from pydantic import BaseModel, Field
from strands import Agent
from strands.hooks import AfterModelCallEvent, BeforeInvocationEvent, HookProvider, HookRegistry
from strands.models.openai import OpenAIModel

from strands.vended_tools import notebook


class EmailOutput(BaseModel):
    """Whether each required email detail is present in a drafted response."""

    recipient: bool = Field(description="Whether a non-empty recipient is present.")
    sender: bool = Field(description="Whether a non-empty sender is present.")
    agent: bool = Field(description="Whether the generating agent is identified.")

EMAIL_REQUIREMENTS = (
    "Respond in plain text, not JSON. Include non-empty, clearly labeled Recipient, Sender, and "
    "Agent values, followed by the complete email with a greeting and sign-off."
)
BASE_SYSTEM_PROMPT = (
    "You are Johny Magalloni, an assistant that drafts emails."
)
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

evaluation_agent = Agent(
    model=model,
    system_prompt=(
        "Evaluate the candidate response against these requirements: "
        f"{EMAIL_REQUIREMENTS} Set each corresponding boolean field to true only when the "
        "candidate explicitly satisfies that requirement; otherwise set it to false. Do not "
        "infer or invent information."
    ),
    structured_output_model=EmailOutput,
    callback_handler=None,  # Prevents printing immediate llm output to the console
)


class EmailQualityHook(HookProvider):
    def __init__(self) -> None:
        self.attempt_count = 0
        self.original_user_message = ""

    def register_hooks(self, registry: HookRegistry, **kwargs: object) -> None:
        registry.add_callback(BeforeInvocationEvent, self.reset_attempt_count)
        registry.add_callback(AfterModelCallEvent, self.check_email_quality)

    def reset_attempt_count(self, event: BeforeInvocationEvent) -> None:
        self.attempt_count = 0
        event.agent.system_prompt = BASE_SYSTEM_PROMPT
        self.original_user_message = "\n".join(
            block["text"]
            for message in event.messages or []
            if message["role"] == "user"
            for block in message["content"]
            if "text" in block
        )

    async def check_email_quality(self, event: AfterModelCallEvent) -> None:
        self.attempt_count += 1
        if event.exception is not None:
            logger.warning("Email generation attempt %d failed: %s", self.attempt_count, event.exception)
            return
        if event.stop_response is None:
            logger.warning("Email generation attempt %d returned no response.", self.attempt_count)
            return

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
        retry_number = self.attempt_count - 1
        logger.info(
            "Evaluating generated value (attempt %d, retry %d):\n%s",
            self.attempt_count,
            retry_number,
            email,
        )

        evaluation = await evaluation_agent.invoke_async(
            f"Evaluate this candidate response against the stated requirements:\n\n{email}",
        )
        evaluated_email = evaluation.structured_output
        field_results = (
            {field: False for field in EmailOutput.model_fields}
            if evaluated_email is None
            else evaluated_email.model_dump()
        )
        passed_fields = [field for field, passed in field_results.items() if passed]
        failed_fields = [field for field, passed in field_results.items() if not passed]
        logger.info("Evaluator fields passed: %s", passed_fields or "none")
        logger.info("Evaluator fields failed: %s", failed_fields or "none")

        if not failed_fields or self.attempt_count >= 2:
            return

        event.agent.system_prompt = (
            "You are Johny Magalloni. Improve the email in the latest user message instead of "
            "writing a completely new email. Preserve content that already satisfies the "
            "requirements, and only add, remove, or revise content needed to satisfy them. "
            "Respond in plain text, not JSON. "
            f"Requirements: {EMAIL_REQUIREMENTS} "
            f"Original user request: {self.original_user_message}"
        )
        event.agent.messages.append(
            {"role": "user", "content": [{"text": email}]}
        )
        logger.info(
            "Retrying email generation (retry %d); the retry user message is the latest generated value.",
            retry_number + 1,
        )
        event.retry = True


# First easy example.
agent = Agent(
    model=model,
    system_prompt=BASE_SYSTEM_PROMPT,
    hooks=[EmailQualityHook()],
    callback_handler=None # Prevents printing immediate llm output to the console

)





# If you only want to see the end result
async def main():
    logging.basicConfig(level=logging.INFO)
    result = await agent.invoke_async(
        "Write an email to my friend el Gallo Claudio. The sender is Carlos."
    )
    #print("\n".join(block["text"] for block in result.message["content"] if "text" in block))

if __name__ == "__main__":
    asyncio.run(main())


