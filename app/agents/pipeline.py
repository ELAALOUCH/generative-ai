from app.core.llm_client import LLMClient
from app.core.models import PipelineResult, PipelineState, PipelineStatus
from app.agents.tot_agent import TreeOfThoughtAgent
from app.agents.react_agent import ReActAgent
from app.utils.code_executor import CodeExecutor

_MAX_ROUNDS = 2


class CodeGenerationPipeline:
    def __init__(self) -> None:
        llm            = LLMClient()
        executor       = CodeExecutor()
        self._tot      = TreeOfThoughtAgent(llm)
        self._react    = ReActAgent(llm, executor)

    def run(self, feature_request: str, state: PipelineState) -> PipelineResult:
        all_iterations = []
        final_plan     = None
        failure_context = ""
        iter_offset    = 0

        for round_num in range(1, _MAX_ROUNDS + 1):

            # ── Tree of Thoughts ──────────────────────────────────────────────
            if round_num == 1:
                state.progress(PipelineStatus.TOT,
                    "Starting Tree of Thoughts exploration...")
            else:
                state.progress(PipelineStatus.TOT,
                    f"Backtracking to ToT (round {round_num}) — "
                    f"re-exploring with failure context...")

            plan = self._tot.explore(
                feature_request, state,
                failure_context=failure_context,
            )
            final_plan = plan
            state.solution_plan = plan
            state.tree_nodes    = self._tot.get_all_nodes()

            # ── ReAct ─────────────────────────────────────────────────────────
            state.progress(PipelineStatus.REACT,
                f"Starting ReAct loop (round {round_num})...")

            iterations, passed, failure_context = self._react.run(
                feature_request, plan, state,
                iteration_offset=iter_offset,
            )
            all_iterations.extend(iterations)
            state.react_iterations = all_iterations
            iter_offset += len(iterations)

            if passed:
                break

            if round_num < _MAX_ROUNDS:
                state.progress(PipelineStatus.REACT,
                    "All ReAct iterations failed — backtracking to ToT...")

        # Final result
        last  = all_iterations[-1]
        result = PipelineResult(
            feature_request=feature_request,
            tree_nodes=self._tot.get_all_nodes(),
            solution_plan=final_plan,
            react_iterations=all_iterations,
            final_code=last.generated_code,
            final_tests=last.generated_tests,
            tests_passed=last.tests_passed,
        )
        state.result = result
        state.progress(
            PipelineStatus.COMPLETE,
            f"Done — tests {'passed' if last.tests_passed else 'failed'} "
            f"— {final_plan.time_complexity if final_plan else ''}",
        )
        return result
