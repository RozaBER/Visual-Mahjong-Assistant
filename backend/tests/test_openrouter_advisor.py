from app.config import Settings
from app.openrouter_advisor import OpenRouterAdvisor


def test_openrouter_advisor_is_disabled_without_key():
    settings = Settings(openrouter_api_key="", openrouter_model="")
    advisor = OpenRouterAdvisor(settings)
    result = advisor.explain({"hello": "world"})
    assert result["status"] == "disabled"
    assert "OpenRouter" in result["warning"]


def test_openrouter_advisor_reports_waiting_when_state_is_not_ready():
    settings = Settings(openrouter_api_key="key", openrouter_model="model")
    advisor = OpenRouterAdvisor(settings)

    result = advisor.placeholder_response("unstable")

    assert result["status"] == "waiting"
    assert "stable" in result["warning"]
