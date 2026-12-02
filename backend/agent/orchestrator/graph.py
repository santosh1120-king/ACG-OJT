"""LangGraph definitions for the durable, bounded agent workflow.

Graphs are intentionally built around narrow nodes owned by ``Orchestrator``. The graph decides
the next node; agents only return structured work products and never route themselves.
"""
# Import typing utilities for annotating state dictionaries and asynchronous node callbacks.
from typing import Any, Awaitable, Callable, TypedDict


class WorkflowState(TypedDict, total=False):
    """The central state dictionary carried across nodes in the LangGraph workflow."""
    run_id: str                      # Unique UUID for the active run
    requirement: str                 # The user's original requirement description
    repository_path: str             # Filesystem path to the project repository
    tasks: list[dict[str, Any]]      # List of all planned task dictionaries
    task_index: int                  # Index of the task currently being executed (0-based)
    retry_count: int                 # Cumulative number of validation retries attempted
    approval_state: str              # Governance status: 'pending', 'approved', or 'rejected'
    validation_passed: bool          # Result of the most recent validation step
    terminal_reason: str             # Error or termination message if workflow stops early
    # NOTE: LangGraph silently discards any key a node returns that is not declared here, so every
    # value nodes hand to each other (patch, validation, feedback...) MUST be listed below.
    patch: str                       # Unified diff produced by the coder for the current task
    patch_failed: bool               # True when the diff could not be produced or applied
    patch_error: str                 # Error text from the failed patch step
    applied_patch: str               # Diff currently applied to the workspace (reverted before a retry)
    validation: dict[str, Any]       # Serialized ValidationResult from the validator
    feedback: str                    # Failure diagnosis handed back to the coder on a retry
    retryable: bool                  # False when another attempt cannot help (e.g. Docker is unavailable)
    fatal_reason: str                # Set when the coder cannot work at all (for example no API key)


# Define a type alias for asynchronous graph node functions.
Node = Callable[[WorkflowState], Awaitable[dict[str, Any]]]


def build_planning_graph(load_context: Node, planner: Node, architect: Node, approval_gate: Node):
    """Create the planning half of a run and stop at the human approval interrupt.
    
    Flow:
      START -> load_project_context -> planner -> architect -> human_approval -> END
    """
    from langgraph.graph import END, START, StateGraph

    # Initialize a new state graph typed with WorkflowState.
    graph = StateGraph(WorkflowState)

    # Register each individual processing stage as a named node.
    graph.add_node("load_project_context", load_context)
    graph.add_node("planner", planner)
    graph.add_node("architect", architect)
    graph.add_node("human_approval", approval_gate)

    # Define sequential edges connecting the planning stages.
    graph.add_edge(START, "load_project_context")
    graph.add_edge("load_project_context", "planner")
    graph.add_edge("planner", "architect")
    graph.add_edge("architect", "human_approval")
    # Stop graph execution at the human approval gate so the server can wait for user input.
    graph.add_edge("human_approval", END)

    # Compile the graph into an executable Runnable.
    return graph.compile()


def build_execution_graph(task_selector: Node, coder: Node, executor: Node, validator: Node,
                          debugger: Node, reviewer: Node, retry_limit: int):
    """Create the execution graph with explicit validation and bounded retry transitions.
    
    Flow:
      START -> task_selector -> [has tasks: coder, all done: reviewer]
      coder -> executor -> validator
      validator -> [passed: task_selector (next task), failed: debugger]
      debugger -> [retries < limit: coder, retries exhausted: human_intervention]
      reviewer -> END
      human_intervention -> END
    """
    from langgraph.graph import END, START, StateGraph

    def after_select(state: WorkflowState) -> str:
        """Route to reviewer if all tasks are finished, otherwise process the next task."""
        return "reviewer" if state.get("task_index", 0) >= len(state.get("tasks", [])) else "coder"

    def after_validation(state: WorkflowState) -> str:
        """Route back to task selector if validation passed, or to debugger if validation failed."""
        return "task_selector" if state.get("validation_passed") else "debugger"

    def after_debugger(state: WorkflowState) -> str:
        """Retry code generation if within retry limit; otherwise stop and request human help."""
        if state.get("retryable") is False:
            return "human_intervention"
        # `retry_count` already includes the failure just diagnosed, so `retry_limit` retries are allowed.
        return "coder" if state.get("retry_count", 0) <= retry_limit else "human_intervention"

    async def human_intervention(state: WorkflowState) -> dict[str, Any]:
        """Terminal node entered when retries are exhausted or a retry cannot help."""
        if state.get("retryable") is False:
            return {"terminal_reason": "Validation cannot continue automatically; human intervention is required."}
        return {"terminal_reason": "Retry limit exhausted; human intervention is required."}

    # Initialize the execution state graph.
    graph = StateGraph(WorkflowState)

    # Add execution nodes.
    graph.add_node("task_selector", task_selector)
    graph.add_node("coder", coder)
    graph.add_node("executor", executor)
    graph.add_node("validator", validator)
    graph.add_node("debugger", debugger)
    graph.add_node("reviewer", reviewer)
    graph.add_node("human_intervention", human_intervention)

    # Connect START to the task selector.
    graph.add_edge(START, "task_selector")

    # Conditional branching: either code the next task or begin the final review.
    graph.add_conditional_edges("task_selector", after_select, {"coder": "coder", "reviewer": "reviewer"})

    # Linear execution from coder to executor, then from executor to validator.
    graph.add_edge("coder", "executor")
    graph.add_edge("executor", "validator")

    # Conditional branching on validation result: select next task or run diagnosis.
    graph.add_conditional_edges("validator", after_validation, {"task_selector": "task_selector", "debugger": "debugger"})

    # Conditional branching on retry limits: attempt another fix or halt for human intervention.
    graph.add_conditional_edges("debugger", after_debugger, {"coder": "coder", "human_intervention": "human_intervention"})

    # Both reviewer and human intervention lead to termination.
    graph.add_edge("reviewer", END)
    graph.add_edge("human_intervention", END)

    # Compile the complete execution graph.
    return graph.compile()
