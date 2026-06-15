from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator


@asynccontextmanager
async def open_browser_context(config: dict) -> AsyncIterator[object]:
    from playwright.async_api import async_playwright

    browser_config = config["browser"]
    user_data_dir = Path(browser_config["user_data_dir"])
    user_data_dir.mkdir(parents=True, exist_ok=True)

    playwright = await async_playwright().start()
    channel = browser_config.get("channel") or None
    if channel == "chromium":
        channel = None

    context = await playwright.chromium.launch_persistent_context(
        user_data_dir=str(user_data_dir),
        headless=bool(browser_config.get("headless", False)),
        channel=channel,
        viewport=browser_config.get("viewport") or {"width": 1440, "height": 1000},
    )
    try:
        yield context
    finally:
        await context.close()
        await playwright.stop()

