from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from typing import Any

from .storage import read_jsonl
from .text_utils import readable_ts


def load_transcript(session_dir: Path, max_chars: int) -> str:
    events = read_jsonl(session_dir / "events.jsonl")
    parts: list[str] = []
    total = 0
    for event in events:
        if event.get("type") != "snapshot":
            continue
        ts = readable_ts(str(event.get("ts", "")))
        lines = event.get("new_lines") or []
        if not lines:
            continue
        chunk = "\n".join(f"[{ts}] {line}" for line in lines)
        if total + len(chunk) > max_chars:
            break
        parts.append(chunk)
        total += len(chunk)
    return "\n".join(parts)


def extractive_summary(session_dir: Path, config: dict[str, Any], note: str | None = None) -> str:
    events = read_jsonl(session_dir / "events.jsonl")
    snapshots = [event for event in events if event.get("type") == "snapshot"]
    start = next((event for event in events if event.get("type") == "live_start"), {})
    end = next((event for event in reversed(events) if event.get("type") == "live_end"), {})

    lines: list[str] = []
    for event in snapshots:
        ts = readable_ts(str(event.get("ts", "")))
        for line in event.get("new_lines") or []:
            if len(line) >= 2:
                lines.append(f"[{ts}] {line}")

    keywords = Counter()
    for line in lines:
        for token in line.replace("，", " ").replace("。", " ").replace(",", " ").split():
            token = token.strip("[]:：!！?？")
            if 2 <= len(token) <= 18 and not token.isdigit():
                keywords[token] += 1

    selected = lines[:30]
    top_keywords = "、".join(word for word, _ in keywords.most_common(12)) or "暂无"

    content = [
        "# 直播总结",
        "",
        f"- 主播：{start.get('anchor', '未知')}",
        f"- 开始采集：{readable_ts(str(start.get('ts', '')))}",
        f"- 结束采集：{readable_ts(str(end.get('ts', '')))}",
        f"- 采集快照：{len(snapshots)} 次",
        f"- 高频词：{top_keywords}",
        "",
        "## 概览",
        "",
        "本次未调用外部大模型，以下为基于页面可见文本生成的抽取式总结。直播间若没有显示字幕、评论或商品信息，摘要会比较有限。",
        "",
        "## 关键记录",
        "",
    ]
    if note:
        content.extend([f"> {note}", ""])
    if selected:
        content.extend(f"- {line}" for line in selected)
    else:
        content.append("- 未采集到足够的页面文本。")
    content.append("")
    return "\n".join(content)


def call_openai_compatible(transcript: str, session_dir: Path, config: dict[str, Any]) -> str:
    try:
        import httpx
    except ModuleNotFoundError as exc:
        raise RuntimeError("Missing dependency httpx. Install the project first: pip install -e .") from exc

    summary_config = config["summary"]
    api_key = os.getenv(summary_config.get("api_key_env", "OPENAI_API_KEY"), "")
    model = summary_config.get("model") or os.getenv("OPENAI_MODEL", "")
    base_url = str(summary_config.get("base_url") or "https://api.openai.com/v1").rstrip("/")

    if not api_key or not model:
        raise RuntimeError("OPENAI_API_KEY or summary.model is missing")
    if not transcript.strip():
        raise RuntimeError("No transcript text was collected")

    events = read_jsonl(session_dir / "events.jsonl")
    start = next((event for event in events if event.get("type") == "live_start"), {})

    prompt = f"""请基于下面的抖音直播间采集记录生成中文总结。

要求：
1. 只根据采集记录总结，不要编造没有出现的信息。
2. 输出结构包含：直播主题、主要内容、重要时间点、商品/活动/链接线索、观众互动、待跟进事项。
3. 如果记录不足，请明确说明哪些部分信息不足。

主播：{start.get('anchor', '未知')}
直播间：{start.get('url', '')}

采集记录：
{transcript}
"""

    payload = {
        "model": model,
        "temperature": float(summary_config.get("temperature", 0.2)),
        "messages": [
            {"role": "system", "content": "你是严谨的中文直播内容分析助手。"},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    with httpx.Client(timeout=120) as client:
        response = client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
    return data["choices"][0]["message"]["content"].strip() + "\n"


def summarize_session(session_dir: str | Path, config: dict[str, Any]) -> Path:
    path = Path(session_dir).resolve()
    max_chars = int(config["summary"].get("max_input_chars", 45000))
    provider = str(config["summary"].get("provider", "auto")).lower()
    transcript = load_transcript(path, max_chars)

    summary_text: str
    if provider in {"auto", "openai", "openai_compatible"}:
        try:
            summary_text = call_openai_compatible(transcript, path, config)
        except Exception as exc:
            summary_text = extractive_summary(path, config, note=f"外部总结不可用，已退回本地抽取式总结：{exc}")
    elif provider == "extractive":
        summary_text = extractive_summary(path, config)
    else:
        summary_text = extractive_summary(path, config, note=f"未知 summary.provider={provider}，已使用本地抽取式总结。")

    out = path / "summary.md"
    out.write_text(summary_text, encoding="utf-8")
    return out
