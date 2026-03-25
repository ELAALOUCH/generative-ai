import uuid
from app.core.llm_client import LLMClient
from app.core.models import (
    NodeLevel, NodeStatus, SolutionPlan, TreeNode,
    PipelineState, PipelineStatus,
)
from app.utils.parsers import parse_json, safe_dict, safe_list

_PRUNE_THRESHOLD = 0.45   # nodes below this score are pruned
_K = 3                    # candidates per level

_ANALYST = """You are an expert algorithm analyst and computer scientist.
Your job is to reason carefully about problems and identify the theoretically optimal solution.
Always state Big-O complexity. A sub-optimal algorithm MUST score below 0.45."""


class TreeOfThoughtAgent:
    """
    BFS Tree of Thoughts with backtracking support.

    Normal path:  L1 → L2 → L3 → L4 → SolutionPlan
    Backtrack:    re-enter at L2 with next-best algorithm candidate
    """

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm
        self._all_nodes: list[TreeNode] = []

    def explore(
        self,
        feature_request: str,
        state: PipelineState,
        failure_context: str = "",
    ) -> SolutionPlan:
        """
        Run BFS exploration. Returns the best SolutionPlan found.
        failure_context is non-empty on backtrack calls.
        """
        is_backtrack = bool(failure_context)

        # ── Level 1: Problem classification ──────────────────────────────────
        if not is_backtrack:
            state.progress(PipelineStatus.TOT,
                "ToT L1 — Classifying the problem type...")
            l1_nodes = self._expand_level1(feature_request)
            self._register(l1_nodes)
            best_l1 = self._select_best(l1_nodes, level_label="L1", state=state)
        else:
            # On backtrack we reuse the best L1 node already explored
            l1_nodes = [n for n in self._all_nodes if n.level == NodeLevel.PROBLEM]
            best_l1  = self._select_best(l1_nodes, level_label="L1", state=state)
            state.progress(PipelineStatus.TOT,
                f"ToT BACKTRACK — reusing L1: '{best_l1.thought[:60]}'")

        # ── Level 2: Algorithm selection ──────────────────────────────────────
        state.progress(PipelineStatus.TOT,
            "ToT L2 — Selecting optimal algorithm...")
        l2_nodes = self._expand_level2(feature_request, best_l1.thought, failure_context)
        self._register(l2_nodes)
        best_l2 = self._select_best(l2_nodes, level_label="L2", state=state)

        # ── Level 3: Data structure selection ────────────────────────────────
        state.progress(PipelineStatus.TOT,
            "ToT L3 — Selecting data structures...")
        l3_nodes = self._expand_level3(
            feature_request, best_l1.thought, best_l2.thought)
        self._register(l3_nodes)
        best_l3 = self._select_best(l3_nodes, level_label="L3", state=state)

        # ── Level 4: Edge cases ───────────────────────────────────────────────
        state.progress(PipelineStatus.TOT,
            "ToT L4 — Identifying edge cases...")
        edge_cases = self._expand_level4(
            feature_request, best_l2.thought, best_l3.thought)

        # Mark winning path
        for node in [best_l1, best_l2, best_l3]:
            node.status = NodeStatus.SELECTED

        # Extract complexity from the algorithm node
        time_c, space_c = self._extract_complexity(best_l2.thought)

        plan = SolutionPlan(
            problem_type=best_l1.thought,
            optimal_algorithm=best_l2.thought,
            time_complexity=time_c,
            space_complexity=space_c,
            data_structures=best_l3.thought,
            edge_cases=edge_cases,
            path_ids=[best_l1.id, best_l2.id, best_l3.id],
        )

        state.progress(PipelineStatus.TOT,
            f"ToT complete — {time_c} algorithm selected")
        return plan

    def get_all_nodes(self) -> list[TreeNode]:
        return self._all_nodes

    # ── Level expansion ───────────────────────────────────────────────────────

    def _expand_level1(self, feature: str) -> list[TreeNode]:
        prompt = f"""Feature: "{feature}"

Generate {_K} distinct hypotheses about what TYPE of algorithmic problem this is.
Think broadly: graph traversal? dynamic programming? greedy? divide & conquer?
counting/hashing? string manipulation? simulation? search?

For each hypothesis, provide:
- A clear problem classification with justification
- How well this classification fits (score 0.0-1.0)

Respond with JSON array:
[
  {{
    "thought": "This is a [type] problem because [specific reason based on the feature]",
    "score": 0.XX
  }}
]"""
        return self._parse_nodes(
            self._llm.complete_json(_ANALYST, prompt), NodeLevel.PROBLEM)

    def _expand_level2(
        self, feature: str, problem_type: str, failure_context: str = ""
    ) -> list[TreeNode]:
        failure_note = ""
        if failure_context:
            failure_note = f"""
IMPORTANT — previous attempts failed with these errors:
{failure_context}
Avoid approaches that led to these failures. Consider a fundamentally different algorithm."""

        prompt = f"""Feature: "{feature}"
Problem type: {problem_type}
{failure_note}

Generate {_K} distinct algorithms that could solve this problem.
For each algorithm you MUST:
- Name it and explain how it applies specifically to this feature
- State the exact time complexity Big-O with justification
- State whether it is OPTIMAL or SUB-OPTIMAL for this problem class

SCORING RULES (strictly enforced):
- A provably sub-optimal algorithm (e.g., O(n²) when O(n log n) achievable) MUST score <= 0.40
- An optimal algorithm starts at minimum 0.70
- Weight: 50% time complexity optimality, 30% correctness likelihood, 20% simplicity

Respond with JSON array:
[
  {{
    "thought": "[Algorithm name]: [how it works]. Time: O(XX) [justification]. Space: O(XX). [OPTIMAL/SUB-OPTIMAL]",
    "score": 0.XX
  }}
]"""
        return self._parse_nodes(
            self._llm.complete_json(_ANALYST, prompt), NodeLevel.ALGORITHM)

    def _expand_level3(
        self, feature: str, problem_type: str, algorithm: str
    ) -> list[TreeNode]:
        prompt = f"""Feature: "{feature}"
Problem type: {problem_type}
Chosen algorithm: {algorithm}

Generate {_K} data structure combinations to implement this algorithm.
For each combination:
- Name all structures used and their roles
- State their per-operation complexity (lookup, insert, delete)
- Confirm they preserve the algorithm's time complexity

Scoring: prefer O(1) / O(log n) operations. Penalise choices that degrade complexity.

Respond with JSON array:
[
  {{
    "thought": "Use [structure1] for [role1] (O(??) per op), [structure2] for [role2]. Preserves O(??) overall.",
    "score": 0.XX
  }}
]"""
        return self._parse_nodes(
            self._llm.complete_json(_ANALYST, prompt), NodeLevel.STRUCTURES)

    def _expand_level4(
        self, feature: str, algorithm: str, structures: str
    ) -> str:
        prompt = f"""Feature: "{feature}"
Algorithm: {algorithm}
Data structures: {structures}

List ALL edge cases that must be handled. Be exhaustive:
- Empty or None inputs
- Single element
- All identical elements / duplicates
- k=0, k=1, k=len(input), k > len(input)
- Negative numbers / zero
- Very large inputs (overflow risk?)
- Any domain-specific edge cases for this problem

Return as a concise semicolon-separated list."""
        return self._llm.complete(_ANALYST, prompt).strip()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _parse_nodes(self, raw: str, level: NodeLevel) -> list[TreeNode]:
        items = safe_list(parse_json(raw))
        if not items:
            items = [{"thought": "Standard approach", "score": 0.5}]
        nodes = []
        for item in items:
            item  = safe_dict(item)
            score = round(float(item.get("score", 0.5)), 2)
            node  = TreeNode(
                id=str(uuid.uuid4())[:8],
                level=level,
                thought=item.get("thought", ""),
                score=score,
                status=NodeStatus.PRUNED if score < _PRUNE_THRESHOLD else NodeStatus.PENDING,
            )
            nodes.append(node)
        return nodes

    def _register(self, nodes: list[TreeNode]) -> None:
        self._all_nodes.extend(nodes)

    def _select_best(
        self, nodes: list[TreeNode], level_label: str, state: PipelineState
    ) -> TreeNode:
        active = [n for n in nodes if n.status != NodeStatus.PRUNED]
        if not active:
            active = nodes   # fallback: all pruned, pick best anyway
        best = max(active, key=lambda n: n.score)
        best.status = NodeStatus.EXPANDED

        # Mark others as pruned
        for n in nodes:
            if n is not best and n.status == NodeStatus.PENDING:
                n.status = NodeStatus.PRUNED

        state.progress(PipelineStatus.TOT,
            f"ToT {level_label} — selected: '{best.thought[:70]}' "
            f"(score {best.score:.2f})")

        pruned = [n for n in nodes if n.status == NodeStatus.PRUNED]
        if pruned:
            state.progress(PipelineStatus.TOT,
                f"ToT {level_label} — pruned {len(pruned)} candidate(s): "
                + ", ".join(f"'{n.thought[:35]}'" for n in pruned[:2]))
        return best

    def _extract_complexity(self, algorithm_thought: str) -> tuple[str, str]:
        import re
        time_m  = re.search(r"Time:\s*(O\([^)]+\))", algorithm_thought)
        space_m = re.search(r"Space:\s*(O\([^)]+\))", algorithm_thought)
        time_c  = time_m.group(1)  if time_m  else "O(?)"
        space_c = space_m.group(1) if space_m else "O(?)"
        return time_c, space_c
