from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .douyin import goto_with_settle, has_end_marker, safe_visible_text
from .storage import append_jsonl, create_session_dir, write_json
from .text_utils import fingerprint, iso_now, normalize_lines, unique_new_lines


async def collect_live(context, anchor: dict[str, Any], live_url: str, config: dict[str, Any]) -> Path:
    page = await context.new_page()
    session_dir = create_session_dir(config, anchor["name"])
    events_path = session_dir / "events.jsonl"
    started_at = iso_now()

    metadata = {
        "anchor": anchor,
        "live_url": live_url,
        "started_at": started_at,
        "ended_at": None,
        "status": "running",
    }
    write_json(session_dir / "session.json", metadata)

    await goto_with_settle(page, live_url, config)
    if config["capture"].get("screenshot_on_start", True):
        try:
            await page.screenshot(path=str(session_dir / "screenshots" / "start.png"), full_page=True)
        except Exception:
            pass

    append_jsonl(
        events_path,
        {
            "ts": started_at,
            "type": "live_start",
            "anchor": anchor["name"],
            "url": page.url,
            "title": await page.title(),
        },
    )

    seen_lines: set[str] = set()
    seen_snapshots: set[str] = set()
    idle_end_checks = int(config["monitor"].get("idle_end_checks", 3))
    max_live_minutes = config["monitor"].get("max_live_minutes")
    max_seconds = float(max_live_minutes) * 60 if max_live_minutes else None
    poll_seconds = float(config["capture"].get("poll_seconds", 20))
    max_chars = int(config["capture"].get("max_text_chars_per_snapshot", 6000))
    max_lines = int(config["capture"].get("max_lines_per_snapshot", 160))
    keep_raw = bool(config["capture"].get("keep_raw_snapshots", False))

    consecutive_end = 0
    started_monotonic = time.monotonic()

    try:
        while True:
            ts = iso_now()
            title = await page.title()
            text = await safe_visible_text(page)
            text = text[:max_chars]
            lines = normalize_lines(text)
            fresh_lines = unique_new_lines(lines, seen_lines, max_lines)
            text_hash = fingerprint(text)

            ended = has_end_marker(text)
            consecutive_end = consecutive_end + 1 if ended else 0

            should_write_snapshot = fresh_lines or text_hash not in seen_snapshots or ended
            if should_write_snapshot:
                seen_snapshots.add(text_hash)
                event: dict[str, Any] = {
                    "ts": ts,
                    "type": "snapshot",
                    "url": page.url,
                    "title": title,
                    "ended_hint": ended,
                    "new_lines": fresh_lines,
                    "line_count": len(lines),
                    "text_hash": text_hash,
                }
                if keep_raw:
                    event["raw_text"] = text
                append_jsonl(events_path, event)

            if consecutive_end >= idle_end_checks:
                break

            if max_seconds and time.monotonic() - started_monotonic >= max_seconds:
                append_jsonl(
                    events_path,
                    {
                        "ts": iso_now(),
                        "type": "notice",
                        "message": f"Reached max_live_minutes={max_live_minutes}; stopping collection.",
                    },
                )
                break

            await page.wait_for_timeout(int(poll_seconds * 1000))
    finally:
        ended_at = iso_now()
        append_jsonl(
            events_path,
            {
                "ts": ended_at,
                "type": "live_end",
                "anchor": anchor["name"],
                "url": page.url,
                "title": await page.title(),
            },
        )
        metadata["ended_at"] = ended_at
        metadata["status"] = "finished"
        metadata["final_url"] = page.url
        write_json(session_dir / "session.json", metadata)
        await page.close()

    return session_dir

