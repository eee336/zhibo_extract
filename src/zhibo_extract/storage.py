from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .text_utils import slugify


def create_session_dir(config: dict[str, Any], anchor_name: str) -> Path:
    root = Path(config["storage"]["output_dir"])
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = root / slugify(anchor_name) / stamp
    (path / "screenshots").mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path: Path, data: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(data, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows

