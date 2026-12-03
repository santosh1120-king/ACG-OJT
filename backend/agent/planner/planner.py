# Import json utility module.
import json
# Import the data model describing planned tasks.
from models.agent import TaskPlanItem
# Import the same command policy the executor enforces, so plans never contain commands that would be refused.
from agent.executor.command_policy import CommandPolicy
# Import application settings to check for provider credentials.
from config import settings
from agent.llm import groq_json

MAX_TASKS = 20
DEFAULT_VALIDATION = "python -m compileall ."

PLANNER_INSTRUCTIONS = (
    "You are the Planner Agent. Break the requirement into small, ordered, non-duplicate implementation tasks. "
    "Return JSON only in the form {\"tasks\": [...]}. Every task must include: task_id (task-1, task-2, ...), "
    "title, description, dependencies (list of task_ids that must finish first), priority (integer 1=highest to 5), "
    "estimated_complexity (low|medium|high), acceptance_criteria (list of measurable conditions), and "
    "validation_commands (safe shell commands that run offline inside a sandbox, such as test or compile commands). Every task must create or change files: never add a task that only runs, "
    "verifies or reviews (testing belongs in validation_commands). Prefer as few tasks as possible."
)


def normalize_tasks(tasks: list[TaskPlanItem]) -> list[TaskPlanItem]:
    """Make a model-produced plan safe and executable: unique ids, valid dependencies, safe commands, correct order."""
    normalized: list[TaskPlanItem] = []
    seen: set[str] = set()
    for index, task in enumerate(tasks[:MAX_TASKS], start=1):
        task_id = (task.task_id or "").strip()
        if not task_id or task_id in seen:
            task_id = f"task-{index}"
            while task_id in seen:
                task_id += "x"
        seen.add(task_id)
        commands = [command for command in task.validation_commands if CommandPolicy.validate(command) is None]
        normalized.append(task.model_copy(update={
            "task_id": task_id,
            "validation_commands": commands or [DEFAULT_VALIDATION],
        }))

    valid_ids = {task.task_id for task in normalized}
    for position, task in enumerate(normalized):
        deps = [dep for dep in dict.fromkeys(task.dependencies) if dep in valid_ids and dep != task.task_id]
        normalized[position] = task.model_copy(update={"dependencies": deps})

    return _dependency_order(normalized)


def _dependency_order(tasks: list[TaskPlanItem]) -> list[TaskPlanItem]:
    """Order tasks so each runs after its dependencies; ties go to the higher priority, then original order."""
    remaining = list(enumerate(tasks))
    ordered: list[TaskPlanItem] = []
    done: set[str] = set()
    while remaining:
        ready = [(i, t) for i, t in remaining if all(dep in done for dep in t.dependencies)]
        if not ready:
            # A dependency cycle: drop the unresolved dependencies of the earliest task and continue.
            i, t = remaining[0]
            ready = [(i, t.model_copy(update={"dependencies": [d for d in t.dependencies if d in done]}))]
        ready.sort(key=lambda pair: (pair[1].priority, pair[0]))
        index, chosen = ready[0]
        ordered.append(chosen)
        done.add(chosen.task_id)
        remaining = [(i, t) for i, t in remaining if i != index]
    return ordered


class PlannerAgent:
    """Turn a broad user requirement into a structured, ordered sequence of coding tasks."""

    async def plan(self, requirement: str, context: str = "") -> list[TaskPlanItem]:
        """Generate implementation tasks and return just the list (see plan_with_source for provenance)."""
        tasks, _source = await self.plan_with_source(requirement, context)
        return tasks

    async def plan_with_source(self, requirement: str, context: str = "") -> tuple[list[TaskPlanItem], str]:
        """Generate tasks using Gemini, OpenAI, or a local fallback, and report which one produced them."""
        prompt = f"{PLANNER_INSTRUCTIONS}\n\nRequirement:\n{requirement}"
        if context:
            prompt += f"\n\nRelevant existing code excerpts:\n{context}"

        if settings.groq_api_key:
            raw = await groq_json(PLANNER_INSTRUCTIONS, prompt[len(PLANNER_INSTRUCTIONS):][:settings.groq_context_chars])
            try:
                tasks = [TaskPlanItem.model_validate(item) for item in json.loads(raw)["tasks"]]
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError("The planner model returned a plan in an unexpected format.") from error
            return normalize_tasks(tasks), "groq"

        if settings.gemini_api_key:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            response = await client.aio.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            try:
                payload = json.loads(response.text or "{}")
                tasks = [TaskPlanItem.model_validate(item) for item in payload["tasks"]]
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError("The planner model returned a plan in an unexpected format.") from error
            return normalize_tasks(tasks), "gemini"

        # Use LangChain structured output when OpenAI API key is configured;
        # otherwise provide a predictable single-task fallback so the workflow remains functional offline.
        if settings.openai_api_key:
            from pydantic import BaseModel, Field
            from langchain_openai import ChatOpenAI

            # Define a schema wrapper expecting a list of TaskPlanItems.
            class TaskPlan(BaseModel):
                tasks: list[TaskPlanItem] = Field(min_length=1, max_length=MAX_TASKS)

            # Initialize ChatOpenAI with temperature 0 for deterministic task planning.
            model = ChatOpenAI(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                temperature=0,
            )
            # Bind the structured output schema to the model.
            planner = model.with_structured_output(TaskPlan)
            plan = await planner.ainvoke(prompt)
            return normalize_tasks(plan.tasks), "openai"

        # Fallback task for offline/local use without an external API key.
        return [
            TaskPlanItem(
                task_id="task-1",
                title="Implement requested change",
                description=requirement,
                acceptance_criteria=["Implementation satisfies the provided requirement"],
                validation_commands=[DEFAULT_VALIDATION],
            )
        ], "fallback"
