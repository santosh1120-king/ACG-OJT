# Import date and time tools for timestamping events and runs.
from datetime import datetime
# Import Enum to represent restricted sets of allowed status strings.
from enum import Enum
# Import typing helpers for flexible payload values.
from typing import Any
# Import Pydantic base model and Field for data validation and schema definitions.
from pydantic import BaseModel, Field


class RunStatus(str, Enum):
    """The possible overall stages of an AI autonomous development workflow."""
    PLANNING = "planning"                    # Planner is generating tasks from the requirement.
    AWAITING_APPROVAL = "awaiting_approval"  # Plan is generated and waiting for human review.
    RUNNING = "running"                      # Approved plan is actively executing in sandbox.
    FAILED = "failed"                        # Workflow encountered an unrecoverable error.
    COMPLETED = "completed"                  # All tasks passed validation and final review.
    STOPPED = "stopped"                      # Workflow was stopped/cancelled by a human reviewer.
    PAUSED = "paused"                        # Workflow is temporarily paused.
    CANCELLED = "cancelled"                  # Workflow was explicitly cancelled.


class TaskStatus(str, Enum):
    """The execution state of an individual task in a plan."""
    PENDING = "pending"  # Task has not yet started.
    RUNNING = "running"  # Code is being generated or executed for this task.
    PASSED = "passed"    # Docker sandbox validation commands exited with code 0.
    FAILED = "failed"    # Validation checks failed.


class TaskPlanItem(BaseModel):
    """One discrete unit of work proposed by the planning agent."""
    task_id: str = Field(description="Unique identifier for the task, e.g. task-1")
    title: str = Field(description="Short, descriptive title of the task")
    description: str = Field(description="Detailed explanation of the change to implement")
    dependencies: list[str] = Field(default_factory=list, description="IDs of tasks that must finish before this task")
    priority: int = Field(default=1, ge=1, le=5, description="Priority rating from 1 (highest) to 5")
    acceptance_criteria: list[str] = Field(default_factory=list, description="Measurable conditions needed to pass")
    estimated_complexity: str = Field(default="medium", description="Low, medium, or high complexity estimate")
    validation_commands: list[str] = Field(default_factory=list, description="Shell commands executed in Docker to verify correctness")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="Current execution status of the task")


class StartRunRequest(BaseModel):
    """The information the frontend supplies to initiate a new autonomous workflow."""
    project_id: str | None = Field(default=None, description="Optional ID of the project associated with this run")
    requirement: str = Field(min_length=10, max_length=20000, description="The user-supplied software requirement text")
    repository_path: str = Field(default="/workspace", description="Path to the repository on the server")


class ProjectCreateRequest(BaseModel):
    """Validated fields used when a user registers a new project workspace."""
    name: str = Field(min_length=1, max_length=140, description="Project display name")
    description: str = Field(default="", max_length=4000, description="Optional description of the project")
    repository_path: str = Field(min_length=1, max_length=1000, description="Filesystem directory where project code resides")


class ProjectUpdateRequest(BaseModel):
    """Validated fields for editing an existing project."""
    name: str | None = Field(default=None, min_length=1, max_length=140, description="Updated project display name")
    description: str | None = Field(default=None, max_length=4000, description="Updated description")
    repository_path: str | None = Field(default=None, min_length=1, max_length=1000, description="Updated repository path")


class ApprovalRequest(BaseModel):
    """The human-in-the-loop governance decision on a planned workflow."""
    approved: bool = Field(description="True if the plan is approved to run; False to reject and stop")
    notes: str | None = Field(default=None, description="Optional notes or feedback provided by the human reviewer")


class CommandResult(BaseModel):
    """The captured output and status from executing a shell command inside Docker."""
    command: str = Field(description="The exact command string executed")
    stdout: str = Field(default="", description="Standard output captured from the command")
    stderr: str = Field(default="", description="Standard error output captured from the command")
    exit_code: int | None = Field(default=None, description="Exit code returned by the command process (0 = success)")
    duration_ms: int = Field(default=0, description="Execution time in milliseconds")
    timed_out: bool = Field(default=False, description="True if the command exceeded the configured timeout limit")


class ValidationResult(BaseModel):
    """The aggregated result of running validation commands for a task."""
    passed: bool = Field(description="True if all validation checks succeeded")
    results: list[CommandResult] = Field(default_factory=list, description="Output details for each individual command run")
    summary: str = Field(description="Human-readable summary of validation outcome")


class AgentEvent(BaseModel):
    """A live broadcast event published during workflow execution over WebSockets."""
    run_id: str = Field(description="ID of the workflow run that emitted this event")
    event_type: str = Field(description="Type of event, e.g. agent_transition, error, log")
    agent: str = Field(description="The specific subagent active when the event occurred (planner, coder, etc.)")
    message: str = Field(description="Descriptive message explaining what happened")
    payload: dict[str, Any] = Field(default_factory=dict, description="Arbitrary structured data relevant to the event")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="UTC timestamp of the event")


class AgentRunResponse(BaseModel):
    """The complete state of an AI workflow returned to API callers and the frontend."""
    id: str = Field(description="Unique UUID string for this workflow run")
    status: RunStatus = Field(description="Overall workflow status")
    current_agent: str = Field(description="Name of the currently executing agent component")
    repository_path: str | None = Field(default=None, description="Filesystem directory being modified")
    project_id: str | None = Field(default=None, description="Linked project UUID, if any")
    current_task_id: str | None = Field(default=None, description="ID of the task currently being executed")
    retry_count: int = Field(default=0, description="Number of times failed validation has triggered a retry")
    approval_state: str = Field(default="pending", description="Status of human governance approval (pending, approved, rejected)")
    tasks: list[TaskPlanItem] = Field(default_factory=list, description="List of all planned tasks and their statuses")
    review_summary: str | None = Field(default=None, description="Final summary generated by the Reviewer Agent")
