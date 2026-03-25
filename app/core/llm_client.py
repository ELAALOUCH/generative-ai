import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
_MODEL = "gpt-4o"
_MAX_TOKENS = 4096


class LLMClient:
    def __init__(self) -> None:
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise EnvironmentError("OPENAI_API_KEY not set. Copy .env.example to .env.")
        self._client = OpenAI(api_key=key)

    def complete(self, system: str, user: str) -> str:
        r = self._client.chat.completions.create(
            model=_MODEL, max_tokens=_MAX_TOKENS,
            messages=[{"role": "system", "content": system},
                      {"role": "user",   "content": user}])
        return r.choices[0].message.content

    def complete_json(self, system: str, user: str) -> str:
        r = self._client.chat.completions.create(
            model=_MODEL, max_tokens=_MAX_TOKENS,
            response_format={"type": "json_object"},
            messages=[{"role": "system",
                       "content": system + "\nRespond with valid JSON only."},
                      {"role": "user", "content": user}])
        return r.choices[0].message.content
