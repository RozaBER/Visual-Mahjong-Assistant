from app.config import Settings


def test_settings_reloads_env_file_on_each_instantiation(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)

    env_path = tmp_path / ".env"
    env_path.write_text("OPENROUTER_API_KEY=first-key\nOPENROUTER_MODEL=first-model\n")

    first = Settings(base_dir=tmp_path)
    assert first.openrouter_api_key == "first-key"
    assert first.openrouter_model == "first-model"

    env_path.write_text("OPENROUTER_API_KEY=second-key\nOPENROUTER_MODEL=second-model\n")

    second = Settings(base_dir=tmp_path)
    assert second.openrouter_api_key == "second-key"
    assert second.openrouter_model == "second-model"
