from app.core.llm_client import LLMClient
from app.core.models import (
    ReactIteration, SolutionPlan,
    PipelineState, PipelineStatus,
)
from app.utils.code_executor import CodeExecutor
from app.utils.parsers import extract_code, extract_labelled_block
from app.utils.test_sanitizer import sanitize_test_imports

_MAX_ITER = 3

_SYSTEM = """You are an expert Python developer specialised in algorithm implementation.
Non-negotiable rules:
1. Implement exactly the algorithm stated in the plan — no shortcuts.
2. Include a docstring with Time and Space complexity.
3. Use the exact data structures specified in the plan.
4. Handle every edge case listed in the plan.
5. Test file imports from solution.py — always: from solution import <name>
6. Clean Code: explicit names, SRP, no duplication."""

_FORMAT = """
Output format (copy exactly):

CODE
```python
# Your implementation here
# Docstring must include Time: O(?) and Space: O(?)
```

TESTS
```python
from solution import <function_name>

def test_example_1():
    ...

def test_edge_case():
    ...
```
"""


class ReActAgent:
    def __init__(self, llm: LLMClient, executor: CodeExecutor) -> None:
        self._llm      = llm
        self._executor = executor

    def run(
        self,
        feature_request: str,
        plan: SolutionPlan,
        state: PipelineState,
        iteration_offset: int = 0,
    ) -> tuple[list[ReactIteration], bool, str]:
        """
        Returns:
          iterations      — all ReactIteration objects
          tests_passed    — True if any iteration passed
          failure_context — summary of failures (for backtrack)
        """
        iterations: list[ReactIteration] = []
        prev_code  = ""
        prev_obs   = ""

        for i in range(1, _MAX_ITER + 1):
            global_i = iteration_offset + i

            # ── THOUGHT ──────────────────────────────────────────────────────
            state.progress(PipelineStatus.REACT,
                f"Iteration {global_i} — Thought: planning implementation...")
            thought = self._think(feature_request, plan, prev_code, prev_obs, i)

            # ── ACT ───────────────────────────────────────────────────────────
            state.progress(PipelineStatus.REACT,
                f"Iteration {global_i} — Act: generating code and tests...")
            code, tests = self._act(feature_request, plan, thought)

            # ── OBSERVE ───────────────────────────────────────────────────────
            state.progress(PipelineStatus.REACT,
                f"Iteration {global_i} — Observe: running tests...")
            result = self._executor.run_tests(code, tests)
            passed = result.status.value == "success"

            state.progress(PipelineStatus.REACT,
                f"Iteration {global_i} — "
                f"{'tests passed' if passed else 'tests failed'}")

            iterations.append(ReactIteration(
                index=global_i,
                thought=thought,
                generated_code=code,
                generated_tests=tests,
                test_stdout=result.stdout,
                test_stderr=result.stderr,
                tests_passed=passed,
            ))

            if passed:
                return iterations, True, ""

            # Feed real failure back into next Thought
            prev_code = code
            prev_obs  = self._fmt_obs(result.stdout, result.stderr)

        # All iterations failed — build context for backtrack
        failure_context = self._build_failure_context(iterations)
        return iterations, False, failure_context

    # ── private ───────────────────────────────────────────────────────────────

    def _think(
        self, feature: str, plan: SolutionPlan,
        prev_code: str, prev_obs: str, iteration: int
    ) -> str:
        constraint = f"""SOLUTION PLAN (must be followed):
  Problem type:      {plan.problem_type}
  Algorithm:         {plan.optimal_algorithm}
  Time complexity:   {plan.time_complexity}
  Space complexity:  {plan.space_complexity}
  Data structures:   {plan.data_structures}
  Edge cases:        {plan.edge_cases}"""

        if iteration == 1:
            prompt = f"""Feature: "{feature}"

{constraint}

Think step by step BEFORE writing any code:
1. What are the exact inputs and outputs?
2. Walk through the algorithm step by step in plain English.
3. Which Python built-ins / imports implement {plan.data_structures}?
4. Verify: does your plan achieve {plan.time_complexity}?
5. Which edge cases need explicit if-guards?
6. Write the function signature and docstring first."""

        else:
            prompt = f"""Feature: "{feature}"

{constraint}

Previous code attempt:
```python
{prev_code}
```

Test execution output:
{prev_obs}

Diagnose step by step:
1. Which exact tests failed? (quote the test name and assertion)
2. Which line in the code caused each failure?
3. Was the complexity {plan.time_complexity} preserved?
4. Which edge case was not handled?
5. What is the minimal fix?"""

        return self._llm.complete(_SYSTEM, prompt)

    def _act(
        self, feature: str, plan: SolutionPlan, thought: str
    ) -> tuple[str, str]:
        prompt = f"""Feature: "{feature}"
Algorithm: {plan.optimal_algorithm}
Time: {plan.time_complexity} | Space: {plan.space_complexity}
Data structures: {plan.data_structures}
Edge cases to handle: {plan.edge_cases}

Reasoning:
{thought}

{_FORMAT}

Implement "{feature}" now. Follow the format above exactly."""

        resp  = self._llm.complete(_SYSTEM, prompt)
        code  = extract_labelled_block(resp, "CODE") or extract_code(resp)
        tests = extract_labelled_block(resp, "TESTS")

        if not tests:
            tests = self._gen_tests(feature, code, plan)

        tests = sanitize_test_imports(tests, code)
        return code, tests

    def _gen_tests(
        self, feature: str, code: str, plan: SolutionPlan
    ) -> str:
        resp = self._llm.complete(_SYSTEM, f"""Feature: "{feature}"
Edge cases: {plan.edge_cases}

Implementation:
```python
{code}
```

Write comprehensive pytest tests covering every edge case.
Use: from solution import <name>

```python
from solution import <name>
...
```""")
        return sanitize_test_imports(extract_code(resp), code)

    def _fmt_obs(self, stdout: str, stderr: str) -> str:
        parts = []
        if stdout: parts.append(f"STDOUT:\n{stdout[:2000]}")
        if stderr: parts.append(f"STDERR:\n{stderr[:1000]}")
        return "\n\n".join(parts) or "No output captured."

    def _build_failure_context(self, iterations: list[ReactIteration]) -> str:
        parts = []
        for it in iterations:
            if not it.tests_passed:
                parts.append(
                    f"Iteration {it.index}:\n"
                    f"{self._fmt_obs(it.test_stdout, it.test_stderr)}"
                )
        return "\n---\n".join(parts)
