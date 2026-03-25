import json, re


def parse_json(text: str) -> dict | list:
    c = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", c)
    if m: c = m.group(1).strip()
    try: return json.loads(c)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON parse failed: {e}\nRaw:\n{text}") from e


def safe_dict(v) -> dict:
    if isinstance(v, dict): return v
    if isinstance(v, list):
        for i in v:
            if isinstance(i, dict): return i
    return {}


def safe_list(v) -> list:
    if isinstance(v, list): return v
    if isinstance(v, dict):
        for val in v.values():
            if isinstance(val, list): return val
    return []


def extract_code(text: str, lang: str = "python") -> str:
    m = re.search(rf"```{lang}\s*([\s\S]+?)\s*```", text)
    if m: return m.group(1).strip()
    m = re.search(r"```\s*([\s\S]+?)\s*```", text)
    if m: return m.group(1).strip()
    return text.strip()


def extract_labelled_block(text: str, label: str) -> str:
    m = re.search(rf"{label}\s*```python\s*([\s\S]+?)\s*```", text)
    return m.group(1).strip() if m else ""
