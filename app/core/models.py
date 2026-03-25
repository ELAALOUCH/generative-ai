
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Callable


class PipelineStatus(Enum):
    PENDING  = "pending"
    TOT      = "tot"
    REACT    = "react"
    COMPLETE = "complete"
    ERROR    = "error"


class ExecutionStatus(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    ERROR   = "error"


class NodeLevel(Enum):
    ROOT       = 0
    PROBLEM    = 1   # What kind of problem is this?
    ALGORITHM  = 2   # Which algorithm solves it optimally?
    STRUCTURES = 3   # Which data structures implement it?
    EDGE_CASES = 4   # What can go wrong?


class NodeStatus(Enum):
    PENDING  = "pending"
    EXPANDED = "expanded"
    PRUNED   = "pruned"
    SELECTED = "selected"   # final leaf chosen for ReAct


@dataclass
class TreeNode:
    """
    One node in the ToT exploration tree.
    Children are only generated if this node is expanded (not pruned).
    """
    id:       str
    level:    NodeLevel
    thought:  str         # the reasoning at this node
    score:    float       # 0.0–1.0 assigned by LLM evaluator
    status:   NodeStatus  = NodeStatus.PENDING
    children: list        = field(default_factory=list)  # list[TreeNode]
    parent_id: Optional[str] = None


@dataclass
class SolutionPlan:
    """
    Complete solution plan assembled from the best path in the tree.
    Passed to ReAct as the implementation specification.
    """
    problem_type:      str
    optimal_algorithm: str
    time_complexity:   str
    space_complexity:  str
    data_structures:   str
    edge_cases:        str
    path_ids:          list[str]   # IDs of nodes on the winning path


@dataclass
class ReactIteration:
    index:           int
    thought:         str
    generated_code:  str
    generated_tests: str
    test_stdout:     str
    test_stderr:     str
    tests_passed:    bool


@dataclass
class ExecutionResult:
    status:      ExecutionStatus
    stdout:      str
    stderr:      str
    exit_code:   int
    duration_ms: float


@dataclass
class PipelineResult:
    feature_request:  str
    tree_nodes:       list[TreeNode]
    solution_plan:    SolutionPlan
    react_iterations: list[ReactIteration]
    final_code:       str
    final_tests:      str
    tests_passed:     bool


@dataclass
class PipelineState:
    """
    Mutable state updated throughout execution for real-time UI rendering.
    on_progress fires after every significant step.
    """
    status:           PipelineStatus = PipelineStatus.PENDING
    current_step:     str = ""
    tree_nodes:       list[TreeNode] = field(default_factory=list)
    solution_plan:    Optional[SolutionPlan] = None
    react_iterations: list[ReactIteration] = field(default_factory=list)
    result:           Optional[PipelineResult] = None
    error:            Optional[str] = None
    on_progress:      Optional[Callable] = field(default=None, repr=False)

    def progress(self, status: PipelineStatus, message: str) -> None:
        self.status = status
        self.current_step = message
        if self.on_progress:
            self.on_progress(status, message)
