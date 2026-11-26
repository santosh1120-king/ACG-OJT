# Import json utility module.
import json
# Import the data model describing planned tasks.
from models.agent import TaskPlanItem
# Import application settings to check for OpenAI credentials.
from config import settings


class PlannerAgent:
    """Turn a broad user requirement into a structured, ordered sequence of coding tasks."""

    async def plan(self, requirement: str) -> list[TaskPlanItem]:
        """Generate implementation tasks using Gemini, OpenAI, or a local fallback."""
        if settings.gemini_api_key:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            response = await client.aio.models.generate_content(
                model=settings.gemini_model,
                contents=(
                    "You are the Planner Agent. Break the requirement into small, ordered, non-duplicate "
                    "implementation tasks. Return JSON only in the form {\"tasks\": [...]}. Each task needs "
                    "task_id, title, description, acceptance_criteria, and validation_commands.\n\n"
                    f"Requirement:\n{requirement}"
                ),
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            payload = json.loads(response.text or "{}")
            return [TaskPlanItem.model_validate(item) for item in payload["tasks"]]

        # Use LangChain structured output when OpenAI API key is configured;
        # otherwise provide a predictable single-task fallback so the workflow remains functional offline.
        if settings.openai_api_key:
            from pydantic import BaseModel, Field
            from langchain_openai import ChatOpenAI

            # Define a schema wrapper expecting a list of TaskPlanItems.
            class TaskPlan(BaseModel):
                tasks: list[TaskPlanItem] = Field(min_length=1, max_length=20)

            # Initialize ChatOpenAI with temperature 0 for deterministic task planning.
            model = ChatOpenAI(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                temperature=0,
            )
            # Bind the structured output schema to the model.
            planner = model.with_structured_output(TaskPlan)

            # Invoke the planner with system instructions and user requirement.
            plan = await planner.ainvoke(
                "You are the Planner Agent. Break the requirement into small, ordered, non-duplicate "
                "implementation tasks. Each task must have clear acceptance criteria and safe validation commands.\n\n"
                f"Requirement:\n{requirement}"
            )
            return plan.tasks

        # Fallback task for offline/local use without an external OpenAI key.
        return [
            TaskPlanItem(
                task_id="task-1",
                title="Implement requested change",
                description=requirement,
                acceptance_criteria=["Implementation satisfies the provided requirement"],
                validation_commands=["python -m compileall ."],
            )
        ]
