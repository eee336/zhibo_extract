from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Iterable


NOISE_LINES = {
    "首页",
    "朋友",
    "关注",
    "商城",
    "消息",
    "我",
    "推荐",
    "搜索",
    "登录",
    "注册",
    "分享",
    "更多",
}


def slugify(value: str, fallback: str = "anchor") -> str:
    value = value.strip().lower()
    value = re.sub(r"\s+", "-", value)
    value = re.sub(r"[^\w\-\u4e00-\u9fff]+", "", value)
    value = value.strip("-_")
    return value or fallback


def normalize_lines(text: str, max_line_length: int = 240) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r", "\n").split("\n"):
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or line in NOISE_LINES:
            continue
        if len(line) > max_line_length:
            line = line[:max_line_length].rstrip() + "..."
        lines.append(line)
    return lines


def unique_new_lines(lines: Iterable[str], seen: set[str], limit: int) -> list[str]:
    fresh: list[str] = []
    for line in lines:
        digest = hashlib.sha1(line.encode("utf-8")).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        fresh.append(line)
        if len(fresh) >= limit:
            break
    return fresh


def fingerprint(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def iso_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def readable_ts(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value

