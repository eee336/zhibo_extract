from __future__ import annotations

import os
import re
import importlib.util
from copy import deepcopy
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "browser": {
        "user_data_dir": ".douyin-profile",
        "headless": False,
        "channel": "chromium",
        "viewport": {"width": 1440, "height": 1000},
    },
    "storage": {"output_dir": "sessions"},
    "login": {"url": "https://www.douyin.com/"},
    "discover": {
        "following_url": "https://www.douyin.com/user/self?showTab=follow",
        "scroll_interval_seconds": 2,
    },
    "monitor": {
        "interval_seconds": 60,
        "page_settle_seconds": 4,
        "navigation_timeout_seconds": 45,
        "idle_end_checks": 3,
        "max_live_minutes": None,
    },
    "capture": {
        "poll_seconds": 20,
        "max_text_chars_per_snapshot": 6000,
        "max_lines_per_snapshot": 160,
        "keep_raw_snapshots": False,
        "screenshot_on_start": True,
    },
    "summary": {
        "provider": "auto",
        "language": "zh-CN",
        "max_input_chars": 45000,
        "base_url": "${OPENAI_BASE_URL:-https://api.openai.com/v1}",
        "api_key_env": "OPENAI_API_KEY",
        "model": "${OPENAI_MODEL:-gpt-4o-mini}",
        "temperature": 0.2,
    },
    "anchors": [],
}


ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)(?::-([^}]*))?\}")

FALLBACK_EXAMPLE_CONFIG = """browser:
  user_data_dir: .douyin-profile
  headless: false
  channel: chromium
  viewport:
    width: 1440
    height: 1000

storage:
  output_dir: sessions

login:
  url: "https://www.douyin.com/"

monitor:
  interval_seconds: 60
  page_settle_seconds: 4
  navigation_timeout_seconds: 45
  idle_end_checks: 3
  max_live_minutes:

capture:
  poll_seconds: 20
  max_text_chars_per_snapshot: 6000
  max_lines_per_snapshot: 160
  keep_raw_snapshots: false
  screenshot_on_start: true

summary:
  provider: auto
  language: zh-CN
  max_input_chars: 45000
  base_url: "${OPENAI_BASE_URL:-https://api.openai.com/v1}"
  api_key_env: OPENAI_API_KEY
  model: "${OPENAI_MODEL:-gpt-4o-mini}"
  temperature: 0.2

anchors:
  - name: 示例主播
    profile_url: "https://www.douyin.com/user/SEC_UID"
    live_url: ""
"""


def require_yaml():
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise RuntimeError("Missing dependency PyYAML. Install the project first: pip install -e .") from exc
    return yaml


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def expand_env(value: Any) -> Any:
    if isinstance(value, str):
        return ENV_PATTERN.sub(lambda m: os.getenv(m.group(1), m.group(2) or ""), value)
    if isinstance(value, list):
        return [expand_env(item) for item in value]
    if isinstance(value, dict):
        return {key: expand_env(item) for key, item in value.items()}
    return value


def resolve_path(base_dir: Path, value: str | Path) -> str:
    path = Path(str(value)).expanduser()
    if path.is_absolute():
        return str(path)
    return str((base_dir / path).resolve())


def load_config(path: str | Path = "config.yaml") -> dict[str, Any]:
    yaml = require_yaml()
    config_path = Path(path).expanduser().resolve()
    if not config_path.exists():
        raise FileNotFoundError(
            f"Config file not found: {config_path}. Run `zhibo-extract init-config` first."
        )

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    data = expand_env(deep_merge(DEFAULT_CONFIG, raw))
    base_dir = config_path.parent

    data["__config_path"] = str(config_path)
    data["__base_dir"] = str(base_dir)
    data["browser"]["user_data_dir"] = resolve_path(base_dir, data["browser"]["user_data_dir"])
    data["storage"]["output_dir"] = resolve_path(base_dir, data["storage"]["output_dir"])
    return data


def write_example_config(path: str | Path = "config.yaml", overwrite: bool = False) -> Path:
    target = Path(path).expanduser().resolve()
    if target.exists() and not overwrite:
        raise FileExistsError(f"{target} already exists. Use --force to overwrite it.")

    source = Path(__file__).resolve().parents[2] / "config.example.yaml"
    if source.exists():
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        target.write_text(FALLBACK_EXAMPLE_CONFIG, encoding="utf-8")
    return target


def ensure_playwright_hint() -> str:
    if importlib.util.find_spec("playwright"):
        return ""
    return "Missing dependency Playwright. Install the project first: pip install -e ."


def get_anchors(config: dict[str, Any]) -> list[dict[str, Any]]:
    anchors = config.get("anchors") or []
    normalized: list[dict[str, Any]] = []
    for idx, anchor in enumerate(anchors, start=1):
        if not isinstance(anchor, dict):
            continue
        name = str(anchor.get("name") or f"anchor-{idx}").strip()
        profile_url = str(anchor.get("profile_url") or "").strip()
        live_url = str(anchor.get("live_url") or "").strip()
        if profile_url or live_url:
            normalized.append({**anchor, "name": name, "profile_url": profile_url, "live_url": live_url})
    return normalized
