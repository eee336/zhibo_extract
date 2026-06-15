from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from .browser import open_browser_context
from .collector import collect_live
from .config import get_anchors
from .douyin import check_anchor_live, extract_profile_links, goto_with_settle
from .summarizer import summarize_session


async def login(config: dict[str, Any]) -> None:
    async with open_browser_context(config) as context:
        page = await context.new_page()
        await goto_with_settle(page, config["login"]["url"], config)
        print("请在打开的浏览器中完成抖音登录。完成后回到终端按回车保存会话。")
        await asyncio.to_thread(input)


async def discover_follows(config: dict[str, Any], output: str | Path, seconds: int) -> Path:
    async with open_browser_context(config) as context:
        page = await context.new_page()
        await goto_with_settle(page, config["discover"]["following_url"], config)
        print("正在尝试从当前关注页提取主播链接；如页面未加载完整，可以在浏览器里手动滚动。")
        deadline = asyncio.get_event_loop().time() + seconds
        interval = float(config["discover"].get("scroll_interval_seconds", 2))
        candidates: dict[str, dict[str, str]] = {}
        while asyncio.get_event_loop().time() < deadline:
            for item in await extract_profile_links(page):
                href = item["href"]
                if "/user/" in href and href not in candidates:
                    candidates[href] = {"name": item.get("text") or href.rsplit("/", 1)[-1], "profile_url": href, "live_url": ""}
            try:
                await page.evaluate("() => window.scrollBy(0, Math.floor(window.innerHeight * 0.8))")
            except Exception:
                pass
            await page.wait_for_timeout(int(interval * 1000))

    from .config import require_yaml

    yaml = require_yaml()

    out = Path(output).resolve()
    out.write_text(
        yaml.safe_dump({"anchors": list(candidates.values())}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return out


async def run_live_session(context, anchor: dict[str, Any], live_url: str, config: dict[str, Any]) -> Path:
    print(f"[{anchor['name']}] 已开播，进入直播间采集：{live_url}")
    session_dir = await collect_live(context, anchor, live_url, config)
    print(f"[{anchor['name']}] 直播采集结束，开始生成总结：{session_dir}")
    summary_path = await asyncio.to_thread(summarize_session, session_dir, config)
    print(f"[{anchor['name']}] 总结已生成：{summary_path}")
    return session_dir


async def monitor(config: dict[str, Any]) -> None:
    anchors = get_anchors(config)
    if not anchors:
        raise RuntimeError("No anchors configured. Add anchors to config.yaml first.")

    interval = float(config["monitor"].get("interval_seconds", 60))
    running: dict[str, asyncio.Task] = {}

    async with open_browser_context(config) as context:
        print(f"开始监控 {len(anchors)} 个主播。按 Ctrl+C 停止。")
        while True:
            finished = [name for name, task in running.items() if task.done()]
            for name in finished:
                task = running.pop(name)
                try:
                    task.result()
                except Exception as exc:
                    print(f"[{name}] 采集任务失败：{exc}")

            for anchor in anchors:
                name = anchor["name"]
                if name in running:
                    continue
                result = await check_anchor_live(context, anchor, config)
                if result.get("is_live") and result.get("live_url"):
                    running[name] = asyncio.create_task(run_live_session(context, anchor, result["live_url"], config))
                else:
                    print(f"[{name}] 未开播：{result.get('reason')}")

            await asyncio.sleep(interval)


async def collect_once(config: dict[str, Any], name: str, url: str) -> Path:
    anchor = {"name": name, "profile_url": "", "live_url": url}
    async with open_browser_context(config) as context:
        return await run_live_session(context, anchor, url, config)
