from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from .config import ensure_playwright_hint, load_config, write_example_config
from .summarizer import summarize_session


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zhibo-extract", description="Monitor Douyin live rooms and summarize sessions.")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")

    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init-config", help="Create an example config file")
    init.add_argument("--output", default="config.yaml")
    init.add_argument("--force", action="store_true")

    sub.add_parser("login", help="Open Douyin and persist browser login state")

    discover = sub.add_parser("discover", help="Try to discover followed profiles from a Douyin following page")
    discover.add_argument("--output", default="discovered.yaml")
    discover.add_argument("--seconds", type=int, default=60)

    sub.add_parser("monitor", help="Start continuous monitoring")

    collect = sub.add_parser("collect", help="Collect one live room URL immediately")
    collect.add_argument("--name", required=True)
    collect.add_argument("--url", required=True)

    summarize = sub.add_parser("summarize", help="Regenerate a summary for an existing session directory")
    summarize.add_argument("--session", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init-config":
        try:
            path = write_example_config(args.output, overwrite=args.force)
        except FileExistsError as exc:
            parser.error(str(exc))
        print(f"配置已写入：{path}")
        return 0

    try:
        config = load_config(args.config)
    except (FileNotFoundError, RuntimeError) as exc:
        parser.error(str(exc))
    hint = ensure_playwright_hint()
    if hint:
        print(hint)

    if args.command == "login":
        from .monitor import login

        asyncio.run(login(config))
        return 0

    if args.command == "discover":
        from .monitor import discover_follows

        output = asyncio.run(discover_follows(config, args.output, args.seconds))
        print(f"候选主播配置已写入：{output}")
        return 0

    if args.command == "monitor":
        from .monitor import monitor

        try:
            asyncio.run(monitor(config))
        except KeyboardInterrupt:
            print("已停止监控。")
        return 0

    if args.command == "collect":
        from .monitor import collect_once

        session_dir = asyncio.run(collect_once(config, args.name, args.url))
        print(f"采集目录：{session_dir}")
        return 0

    if args.command == "summarize":
        summary_path = summarize_session(Path(args.session), config)
        print(f"总结已生成：{summary_path}")
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
