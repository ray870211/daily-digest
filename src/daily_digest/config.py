"""Load sources.yaml and discord webhook config."""

from pathlib import Path

import yaml


def load_sources(config_dir: Path) -> list[dict]:
    """Load sources from sources.yaml."""
    path = config_dir / "sources.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data.get("sources", [])


def load_webhook(config_dir: Path) -> str:
    """Load Discord webhook URL from discord-webhook.txt."""
    path = config_dir / "discord-webhook.txt"
    return path.read_text(encoding="utf-8").strip()
