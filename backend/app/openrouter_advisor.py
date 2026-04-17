import json
from typing import Any, Dict

from openai import OpenAI

from .config import Settings


class OpenRouterAdvisor:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = None
        self.extra_headers = {}
        if settings.openrouter_http_referer:
            self.extra_headers["HTTP-Referer"] = settings.openrouter_http_referer
        if settings.openrouter_app_title:
            self.extra_headers["X-Title"] = settings.openrouter_app_title

        if settings.openrouter_api_key and settings.openrouter_model:
            self.client = OpenAI(
                api_key=settings.openrouter_api_key,
                base_url=settings.openrouter_base_url,
                timeout=settings.openrouter_timeout_seconds,
                default_headers=self.extra_headers or None,
            )

    @property
    def is_configured(self) -> bool:
        return self.client is not None

    def placeholder_response(self, state_status: str) -> Dict[str, Any]:
        if not self.is_configured:
            return {
                "status": "disabled",
                "content": None,
                "warning": "OpenRouter is not configured. Showing rule-engine advice only.",
            }

        if state_status == "pending_roi":
            return {
                "status": "waiting",
                "content": None,
                "warning": "OpenRouter explanation will run after you save both the hand and river ROI.",
            }
        if state_status == "invalid":
            return {
                "status": "blocked",
                "content": None,
                "warning": "OpenRouter explanation is skipped until tile recognition is valid.",
            }
        return {
            "status": "waiting",
            "content": None,
            "warning": "OpenRouter explanation will run after the table state is stable.",
        }

    def explain(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self.client is None:
            return self.placeholder_response("ready")

        system_prompt = (
            "You are a Riichi Mahjong assistant, but you must not override the rule engine."
            " Use the structured JSON input and answer in concise English with three parts:"
            " 1. Recommended action; 2. Main reason; 3. Risk note."
            " Do not return JSON. Do not invent table state. If the evidence is weak, say so clearly."
        )
        user_prompt = json.dumps(payload, ensure_ascii=False)

        try:
            response = self.client.chat.completions.create(
                model=self.settings.openrouter_model,
                temperature=0.2,
                max_tokens=280,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except Exception as exc:
            return {
                "status": "error",
                "content": None,
                "warning": "OpenRouter request failed: %s" % exc,
            }

        content = (response.choices[0].message.content or "").strip()
        if not content:
            return {
                "status": "error",
                "content": None,
                "warning": "OpenRouter returned an empty response.",
            }

        return {"status": "ready", "content": content, "warning": None}
