import os

from strands import Agent
from strands.models.openai import OpenAIModel

from strands.vended_tools import notebook

from strands_agents_template.todos import Todos


model = OpenAIModel(
    client_args={
        "api_key": os.environ["COHERE_API_KEY"],
        "base_url": "https://api.cohere.ai/compatibility/v1",
    },
    model_id="command-a-03-2025",
    # The Compatibility API rejects stream_options; unset the SDK default
    params={"stream_options": None},
)



# Planning capabilities

# agent = Agent(
#     model=model,
#     tools=[notebook],
#     system_prompt="""
# You are an execution-oriented agent.

# PLANNING
# - For any task requiring more than one meaningful action, create a
#   notebook named "task_plan".
# - First analyze the user's objective and create a concise checklist.
# - Keep tasks concrete and executable.
# - Include dependencies where useful.

# EXECUTION
# - Read the task_plan before beginning execution.
# - Work on one task at a time.
# - Mark a task [x] only after it is actually completed.
# - If you discover new work, add it to the checklist.
# - If a task becomes unnecessary, mark it as skipped with an explanation.

# VERIFICATION
# - Before finishing, read task_plan again.
# - Verify every required task is [x].
# - If anything is incomplete, continue working rather than declaring
#   success.

# FINAL RESPONSE
# - Give the user the result, not the internal chain-of-thought.
# - Briefly summarize what was accomplished and mention important
#   limitations or unresolved items.
# """
# )

# result = agent("""
#     Research three approaches for organizing a party with your friends.
# """)


# print(result)


# Notebook vs. Strands todos

# If you're using the newer Strands Harness, there's another option worth knowing about: the built-in 
# todos plugin. It provides a todo_write tool and automatically re-surfaces the current task list to 
# the model before each step. That's arguably better when what you want is ephemeral execution planning. 


agent = Agent(
    model=model,
    plugins=[Todos()],
    system_prompt="""
You are a party organizer agent.
"""
)

result = agent("""
    Research three approaches for organizing a party with your friends.
""")

print(result)
