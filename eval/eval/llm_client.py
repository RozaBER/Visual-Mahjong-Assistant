"""OpenRouter LLM client for requesting discard decisions."""

import json
import os
import time
from pathlib import Path
from typing import Optional, Tuple

from dotenv import load_dotenv
from openai import OpenAI

from .tiles import validate_tile

_EVAL_DIR = Path(__file__).resolve().parents[1]


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout: float = 60.0,
    ):
        load_dotenv(_EVAL_DIR / ".env")
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "OPENROUTER_API_KEY not set. Put it in .env or pass api_key."
            )
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=base_url,
            timeout=timeout,
        )

    def request_discard(
        self,
        system_prompt: str,
        user_prompt: str,
        model_id: str,
        temperature: float = 0.0,
        max_tokens: int = 150,
    ) -> Tuple[Optional[str], int]:
        """Call LLM, return (parsed discard tile or None, latency_ms)."""
        start = time.perf_counter()
        try:
            response = self.client.chat.completions.create(
                model=model_id,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            latency = int((time.perf_counter() - start) * 1000)
            content = (response.choices[0].message.content or "").strip()
            discard = self._parse_discard(content)
            return discard, latency
        except Exception:
            latency = int((time.perf_counter() - start) * 1000)
            return None, latency

    def _parse_discard(self, content: str) -> Optional[str]:
        """Parse JSON response to extract discard tile."""
        content = content.strip()
        # Strip markdown code fence
        if content.startswith("```"):
            content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        try:
            data = json.loads(content)
            tile = data.get("discard", "")
            if isinstance(tile, str) and validate_tile(tile):
                return tile
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
            pass
        return None


class MockLLMClient:
    """Mock client that always uses engine fallback (for testing)."""

    def request_discard(
        self,
        system_prompt: str,
        user_prompt: str,
        model_id: str,
        temperature: float = 0.0,
        max_tokens: int = 150,
    ) -> Tuple[Optional[str], int]:
        return None, 0
