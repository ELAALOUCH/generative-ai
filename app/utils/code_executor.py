import os, subprocess, sys, tempfile, time
from app.core.models import ExecutionResult, ExecutionStatus

_TIMEOUT = 20


class CodeExecutor:
    def run_code(self, source: str) -> ExecutionResult:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(source); path = f.name
        try:    return self._run([sys.executable, path])
        finally: os.unlink(path)

    def run_tests(self, source: str, tests: str) -> ExecutionResult:
        if not source.strip() or not tests.strip():
            return ExecutionResult(ExecutionStatus.ERROR, "",
                                   "No code or tests provided.", -1, 0.0)
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "solution.py"),      "w").write(source)
            open(os.path.join(tmp, "test_solution.py"), "w").write(
                f"import sys,os\nsys.path.insert(0,r'{tmp}')\n{tests}")
            return self._run(
                [sys.executable, "-m", "pytest",
                 os.path.join(tmp, "test_solution.py"),
                 "-v", "--tb=short", "--no-header"], cwd=tmp)

    def _run(self, cmd: list, cwd=None) -> ExecutionResult:
        t = time.perf_counter()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=_TIMEOUT, cwd=cwd)
            ms = round((time.perf_counter()-t)*1000, 2)
            st = ExecutionStatus.SUCCESS if p.returncode == 0 else ExecutionStatus.FAILURE
            return ExecutionResult(st, p.stdout, p.stderr, p.returncode, ms)
        except subprocess.TimeoutExpired:
            return ExecutionResult(ExecutionStatus.ERROR, "",
                f"Timeout after {_TIMEOUT}s.", -1,
                round((time.perf_counter()-t)*1000, 2))
        except Exception as e:
            return ExecutionResult(ExecutionStatus.ERROR, "", str(e), -1, 0.0)
