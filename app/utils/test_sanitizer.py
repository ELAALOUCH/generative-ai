import re


def sanitize_test_imports(test_code: str, source_code: str) -> str:
    if not test_code.strip():
        return test_code
    r = test_code
    r = re.sub(r"from\s+your_module\s+import", "from solution import", r)
    r = re.sub(r"from\s+\bmodule\b\s+import",  "from solution import", r)
    r = re.sub(r"from\s+main\s+import",         "from solution import", r)
    r = re.sub(r"from\s+\bapp\b\s+import",      "from solution import", r)
    r = re.sub(r"from\s+\bcode\b\s+import",     "from solution import", r)
    r = re.sub(r"import\s+your_module\b",        "from solution import *", r)
    if "from solution import" not in r and source_code.strip():
        names = _public_names(source_code)
        if names:
            r = f"from solution import {', '.join(names)}\n" + r
    return r


def _public_names(src: str) -> list[str]:
    return [m.group(1) for m in
            re.finditer(r"^(?:def|class)\s+([A-Za-z][A-Za-z0-9_]*)", src, re.MULTILINE)
            if not m.group(1).startswith("_")]
