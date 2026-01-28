#!/usr/bin/env python3
"""X账号推文爬虫 - 仅抓取指定账号最近24小时推文"""

import argparse
from typing import List

from crawler import XCrawler


def parse_users(value: str) -> List[str]:
    return [item.strip().lstrip("@").lower() for item in value.split(",") if item.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="X账号推文爬虫 - 指定账号最近24小时推文")
    parser.add_argument(
        "--config",
        type=str,
        default="config.json",
        help="指定配置文件路径 (默认: config.json)",
    )
    parser.add_argument(
        "--hours-back",
        type=int,
        default=None,
        help="回溯小时数 (默认: config.json中的user_targets.hours_back)",
    )
    parser.add_argument(
        "--users",
        type=str,
        default=None,
        help="逗号分隔的账号列表 (覆盖config.json中的user_targets.screen_names)",
    )
    parser.add_argument(
        "--no-retweets",
        action="store_true",
        help="不包含转推内容 (默认包含)",
    )

    args = parser.parse_args()

    crawler = XCrawler(config_file=args.config)
    targets = crawler.config.get("user_targets", {})

    screen_names = targets.get("screen_names", [])
    if args.users:
        screen_names = parse_users(args.users)

    if not screen_names:
        print("❌ 未配置账号列表，请设置 user_targets.screen_names 或使用 --users")
        return

    hours_back = args.hours_back if args.hours_back is not None else targets.get("hours_back", 24)
    include_retweets = targets.get("include_retweets", True)
    if args.no_retweets:
        include_retweets = False

    print("🚀 X账号推文爬虫")
    print(f"👥 账号数量: {len(screen_names)}")
    print(f"⏱️  回溯时间: 最近 {hours_back} 小时")
    print(f"🔁 包含转推: {'是' if include_retweets else '否'}")

    crawler.crawl_recent_posts_for_users(screen_names, hours_back, include_retweets)


if __name__ == "__main__":
    main()
