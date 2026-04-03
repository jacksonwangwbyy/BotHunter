from pathlib import Path

from bothunter.config import load_config_bundle


def test_load_config_bundle_reads_repository_defaults() -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config_bundle(root / "config")

    assert config.app.project_name == "BotHunter"
    assert "python" in config.filters.keywords
    assert config.profile.name
    assert "backend" in config.messages.templates
