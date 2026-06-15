from __future__ import annotations

import asyncio
from urllib.parse import urlparse


LIVE_HINTS = (
    "直播中",
    "正在直播",
    "进入直播间",
    "LIVE",
    "live.douyin.com",
)

END_HINTS = (
    "直播已结束",
    "本场直播已结束",
    "主播暂未开播",
    "暂未开播",
    "直播间不存在",
    "房间不存在",
    "已下播",
    "去看看其他直播",
)


def has_live_signal(text: str, url: str = "") -> bool:
    haystack = f"{text}\n{url}"
    return any(marker in haystack for marker in LIVE_HINTS)


def has_end_marker(text: str) -> bool:
    return any(marker in text for marker in END_HINTS)


def same_or_douyin_url(url: str) -> bool:
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return False
    return host.endswith("douyin.com")


async def safe_visible_text(page, timeout_ms: int = 5000) -> str:
    try:
        return await page.locator("body").inner_text(timeout=timeout_ms)
    except Exception:
        try:
            return await page.evaluate("() => document.body ? document.body.innerText : ''")
        except Exception:
            return ""


async def extract_page_links(page) -> list[dict[str, str]]:
    try:
        links = await page.evaluate(
            """() => Array.from(document.querySelectorAll('a[href]')).map((a) => ({
                href: a.href || '',
                text: (a.innerText || a.textContent || '').trim()
            }))"""
        )
    except Exception:
        return []

    candidates: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in links:
        href = str(item.get("href") or "").strip()
        text = str(item.get("text") or "").strip()
        if not href or href in seen or not same_or_douyin_url(href):
            continue
        candidates.append({"href": href, "text": text})
        seen.add(href)
    return candidates


async def extract_live_links(page) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    for item in await extract_page_links(page):
        href = item["href"]
        text = item.get("text", "")
        if "live.douyin.com" in href or "/live/" in href or has_live_signal(text, href):
            candidates.append(item)
    return candidates


async def extract_profile_links(page) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    for item in await extract_page_links(page):
        href = item["href"].split("?", 1)[0]
        if "/user/" not in href:
            continue
        text = item.get("text", "").strip()
        candidates.append({"href": href, "text": text})
    return candidates


async def goto_with_settle(page, url: str, config: dict) -> None:
    timeout = int(config["monitor"]["navigation_timeout_seconds"] * 1000)
    await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
    settle = float(config["monitor"].get("page_settle_seconds", 4))
    if settle > 0:
        await page.wait_for_timeout(int(settle * 1000))


async def check_anchor_live(context, anchor: dict, config: dict) -> dict:
    page = await context.new_page()
    configured_live_url = anchor.get("live_url") or ""
    entry_url = configured_live_url or anchor.get("profile_url") or ""

    if not entry_url:
        await page.close()
        return {"is_live": False, "reason": "missing_url", "live_url": ""}

    try:
        await goto_with_settle(page, entry_url, config)
        text = await safe_visible_text(page)
        title = await page.title()
        links = await extract_live_links(page)
        ended = has_end_marker(text)
        live_url = configured_live_url or (links[0]["href"] if links else "")

        if configured_live_url:
            is_live = not ended and (
                "live.douyin.com" in page.url
                or "/live/" in page.url
                or has_live_signal(text, page.url)
            )
        else:
            is_live = not ended and bool(live_url) and has_live_signal(text, live_url)

        return {
            "is_live": is_live,
            "reason": "live" if is_live else ("ended_or_offline" if ended else "no_live_signal"),
            "live_url": live_url,
            "page_url": page.url,
            "title": title,
            "candidates": links[:5],
        }
    except Exception as exc:
        return {"is_live": False, "reason": f"check_failed: {exc}", "live_url": "", "page_url": entry_url}
    finally:
        await page.close()
        await asyncio.sleep(0)
