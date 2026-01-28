#!/usr/bin/env python3
"""
X HTTP爬虫 - 关注指定账号，抓取最近24小时推文
"""

import json
import os
import random
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from dateutil.parser import parse as parse_date

from config_loader import ConfigLoader


class XCrawler:
    def __init__(self, data_dir: str = "crawler_data", config_file: str = "config.json"):
        self.data_dir = Path(os.getenv("DATA_DIR", data_dir))
        self.data_dir.mkdir(exist_ok=True)
        for subdir in ["user_recent", "raw_responses"]:
            (self.data_dir / subdir).mkdir(exist_ok=True)

        self.config_loader = ConfigLoader(config_file)
        self.config = self.config_loader.config

        settings = self.config.get("settings", {})
        self.rate_limit = settings.get("requests_per_hour", 400)
        self.retry_attempts = settings.get("retry_attempts", 3)
        self.retry_delay = settings.get("retry_delay", 5)
        self.timeout = settings.get("timeout", 30)

        self.session = requests.Session()
        self.setup_session()

        self.base_url = "https://x.com/i/api/graphql"
        self.user_endpoints = self.config.get("user_targets", {}).get("endpoints", {})

        self.default_features = {
            "responsive_web_graphql_timeline_navigation_enabled": True,
            "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
            "verified_phone_label_enabled": False,
            "creator_subscriptions_tweet_preview_api_enabled": True,
            "tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled": True,
            "view_counts_everywhere_api_enabled": True,
            "longform_notetweets_consumption_enabled": True,
            "responsive_web_edit_tweet_api_enabled": True,
            "responsive_web_twitter_article_tweet_consumption_enabled": True,
            "freedom_of_speech_not_reach_fetch_enabled": True,
            "tweet_awards_web_tipping_enabled": False,
        }

        self.request_count = 0
        self.last_request_time = 0.0

    def setup_session(self) -> None:
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://x.com/home",
            "Origin": "https://x.com",
            "X-Requested-With": "XMLHttpRequest",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        })

        self.session.trust_env = False

        proxy_settings = self.config_loader.get_proxy_settings()
        if proxy_settings:
            self.session.proxies = proxy_settings
            print(f"🌐 使用代理: {proxy_settings}")

        self.load_authentication()

    def load_authentication(self) -> None:
        auth_config = self.config.get("authentication", {})
        cookies = auth_config.get("cookies", {})
        for key, value in cookies.items():
            if value and value != f"YOUR_{key.upper()}_HERE":
                self.session.cookies.set(key, value)

        headers = auth_config.get("headers", {})
        for key, value in headers.items():
            if value and not value.startswith("YOUR_"):
                self.session.headers[key] = value

        has_auth = any(
            value and not str(value).startswith("YOUR_")
            for value in {**cookies, **headers}.values()
        )

        if not has_auth:
            print("⚠️ 未检测到认证配置")
            print("请复制 config_template.json 为 config.json 并填入正确的认证信息")

    def rate_limit_check(self) -> None:
        current_time = time.time()
        if current_time - self.last_request_time > 3600:
            self.request_count = 0

        if self.request_count >= self.rate_limit:
            wait_time = 3600 - (current_time - self.last_request_time)
            if wait_time > 0:
                print(f"⏰ 达到限流上限，等待 {wait_time:.0f} 秒...")
                time.sleep(wait_time)
                self.request_count = 0

        delay = random.uniform(1.0, 2.0)
        time.sleep(delay)

        self.request_count += 1
        self.last_request_time = current_time

    def _normalize_endpoint(self, endpoint: str) -> Optional[str]:
        if not endpoint or endpoint.startswith("YOUR_"):
            return None
        return endpoint.strip("/")

    def make_graphql_request(
        self,
        endpoint: str,
        variables: Dict[str, Any],
        features: Optional[Dict[str, Any]] = None,
        field_toggles: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        normalized_endpoint = self._normalize_endpoint(endpoint)
        if not normalized_endpoint:
            print("❌ GraphQL endpoint 未配置，请检查 config.json")
            return None

        url = f"{self.base_url}/{normalized_endpoint}"
        params = {"variables": json.dumps(variables)}
        if features:
            params["features"] = json.dumps(features)
        if field_toggles:
            params["fieldToggles"] = json.dumps(field_toggles)

        for attempt in range(1, self.retry_attempts + 1):
            self.rate_limit_check()
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except Exception as exc:
                print(f"❌ 请求异常: {exc}")
                if attempt < self.retry_attempts:
                    time.sleep(self.retry_delay)
                continue

            if response.status_code == 200:
                try:
                    response_data = response.json()
                except json.JSONDecodeError as exc:
                    print(f"❌ JSON解析失败: {exc}")
                    return None

                self.save_raw_response(response, url, params)
                return response_data

            if response.status_code == 429:
                print("⚠️ 触发限流，等待 60 秒后重试...")
                time.sleep(60)
                continue

            print(f"❌ 请求失败: {response.status_code} - {response.text[:200]}")
            if attempt < self.retry_attempts:
                time.sleep(self.retry_delay)

        return None

    def save_raw_response(self, response: requests.Response, url: str, params: dict) -> None:
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
            raw_dir = self.data_dir / "raw_responses"
            raw_dir.mkdir(exist_ok=True)

            filename = f"{timestamp}_response.json"
            filepath = raw_dir / filename

            raw_data = {
                "url": url,
                "timestamp": datetime.now().isoformat(),
                "status": response.status_code,
                "headers": dict(response.headers),
                "params": params,
                "data": response.json() if response.status_code == 200 else {"error": response.text},
            }

            with open(filepath, "w", encoding="utf-8") as file:
                json.dump(raw_data, file, ensure_ascii=False, indent=2)
        except Exception as exc:
            print(f"⚠️ 保存原始响应失败: {exc}")

    def get_user_by_screen_name(self, screen_name: str) -> Optional[Dict[str, Any]]:
        endpoint = self.user_endpoints.get("user_by_screen_name")
        variables = {
            "screen_name": screen_name,
            "withSafetyModeUserFields": True,
            "withSuperFollowsUserFields": True,
        }
        response = self.make_graphql_request(endpoint, variables, features=self.default_features)
        if not response:
            return None

        user_result = (
            response.get("data", {})
            .get("user", {})
            .get("result", {})
        )
        if not user_result:
            return None

        legacy = user_result.get("legacy", {})
        core = user_result.get("core", {})

        return {
            "id": user_result.get("rest_id"),
            "name": core.get("name"),
            "screen_name": core.get("screen_name") or screen_name,
            "description": legacy.get("description"),
            "followers_count": legacy.get("followers_count", 0),
            "friends_count": legacy.get("friends_count", 0),
            "verified": user_result.get("verification", {}).get("verified", False),
            "is_blue_verified": user_result.get("is_blue_verified", False),
        }

    def get_user_tweets(
        self,
        user_id: str,
        cursor: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        endpoint = self.user_endpoints.get("user_tweets")
        variables: Dict[str, Any] = {
            "userId": user_id,
            "count": 40,
            "includePromotedContent": False,
            "withQuickPromoteEligibilityTweetFields": True,
            "withVoice": True,
            "withV2Timeline": True,
        }
        if cursor:
            variables["cursor"] = cursor

        return self.make_graphql_request(endpoint, variables, features=self.default_features)

    def parse_tweet(self, tweet_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            tweet = {
                "id": tweet_data.get("rest_id"),
                "text": "",
                "created_at": tweet_data.get("legacy", {}).get("created_at"),
                "lang": tweet_data.get("legacy", {}).get("lang"),
                "media": [],
                "retweet": None,
                "quoted": None,
                "user": None,
                "stats": {
                    "retweet_count": tweet_data.get("legacy", {}).get("retweet_count", 0),
                    "favorite_count": tweet_data.get("legacy", {}).get("favorite_count", 0),
                    "reply_count": tweet_data.get("legacy", {}).get("reply_count", 0),
                    "quote_count": tweet_data.get("legacy", {}).get("quote_count", 0),
                },
            }

            if "note_tweet" in tweet_data:
                note_tweet_result = (
                    tweet_data.get("note_tweet", {})
                    .get("note_tweet_results", {})
                    .get("result", {})
                )
                if note_tweet_result:
                    tweet["text"] = note_tweet_result.get("text", "")

            if not tweet["text"]:
                tweet["text"] = tweet_data.get("legacy", {}).get("full_text", "")

            user_results = (
                tweet_data.get("core", {})
                .get("user_results", {})
                .get("result", {})
            )
            if user_results:
                tweet["user"] = {
                    "id": user_results.get("rest_id"),
                    "name": user_results.get("core", {}).get("name"),
                    "screen_name": user_results.get("core", {}).get("screen_name"),
                    "description": user_results.get("legacy", {}).get("description"),
                    "followers_count": user_results.get("legacy", {}).get("followers_count", 0),
                    "friends_count": user_results.get("legacy", {}).get("friends_count", 0),
                    "verified": user_results.get("verification", {}).get("verified", False),
                    "is_blue_verified": user_results.get("is_blue_verified", False),
                }

            extended_entities = tweet_data.get("legacy", {}).get("extended_entities", {})
            if "media" in extended_entities:
                for media_item in extended_entities["media"]:
                    media_entry = {
                        "type": media_item.get("type"),
                        "id": media_item.get("id_str"),
                        "url": None,
                    }

                    if media_item.get("type") == "video":
                        variants = media_item.get("video_info", {}).get("variants", [])
                        best_variant = None
                        highest_bitrate = 0
                        for variant in variants:
                            if variant.get("content_type") == "video/mp4":
                                bitrate = variant.get("bitrate", 0)
                                if bitrate > highest_bitrate:
                                    highest_bitrate = bitrate
                                    best_variant = variant
                        if best_variant:
                            media_entry["url"] = best_variant.get("url")
                            media_entry["bitrate"] = best_variant.get("bitrate")
                    elif media_item.get("type") in ["photo", "animated_gif"]:
                        media_entry["url"] = media_item.get("media_url_https")

                    if media_entry["url"]:
                        tweet["media"].append(media_entry)

            if "retweeted_status_result" in tweet_data.get("legacy", {}):
                retweet_result = tweet_data["legacy"]["retweeted_status_result"].get("result")
                if retweet_result:
                    if retweet_result.get("__typename") == "TweetWithVisibilityResults":
                        actual_tweet = retweet_result.get("tweet")
                        if actual_tweet:
                            tweet["retweet"] = self.parse_tweet(actual_tweet)
                    else:
                        tweet["retweet"] = self.parse_tweet(retweet_result)

            if "quoted_status_result" in tweet_data:
                quoted_result = tweet_data["quoted_status_result"].get("result")
                if quoted_result:
                    tweet["quoted"] = self.parse_tweet(quoted_result)

            return tweet
        except Exception as exc:
            print(f"❌ 解析推文失败: {exc}")
            return None

    def extract_tweets_from_user_response(
        self,
        data: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        tweets: List[Dict[str, Any]] = []
        next_cursor = None

        user_result = (
            data.get("data", {})
            .get("user", {})
            .get("result", {})
        )
        timeline = (
            user_result.get("timeline_v2", {}).get("timeline")
            or user_result.get("timeline", {}).get("timeline")
            or {}
        )
        instructions = timeline.get("instructions", [])

        for instruction in instructions:
            instruction_type = instruction.get("type")
            if instruction_type in {"TimelineAddEntries", "TimelineReplaceEntry"}:
                entries = instruction.get("entries", [])
            elif instruction_type == "TimelineAddToModule":
                entries = instruction.get("moduleItems", [])
            else:
                continue

            for entry in entries:
                entry_id = entry.get("entryId", "")

                if entry_id.startswith("tweet-"):
                    content = entry.get("content", {})
                    item_content = content.get("itemContent", {})
                    tweet_data = item_content.get("tweet_results", {}).get("result", {})
                    if tweet_data.get("__typename") == "Tweet":
                        parsed = self.parse_tweet(tweet_data)
                        if parsed:
                            tweets.append(parsed)

                elif entry_id.startswith("profile-conversation-"):
                    items = entry.get("content", {}).get("items", [])
                    for item in items:
                        item_content = item.get("item", {}).get("itemContent", {})
                        if item_content.get("itemType") == "TimelineTweet":
                            tweet_data = item_content.get("tweet_results", {}).get("result", {})
                            if tweet_data.get("__typename") == "Tweet":
                                parsed = self.parse_tweet(tweet_data)
                                if parsed:
                                    tweets.append(parsed)

                elif "cursor" in entry_id:
                    cursor_content = entry.get("content", {})
                    if cursor_content.get("cursorType") == "Bottom":
                        next_cursor = cursor_content.get("value")

        return tweets, next_cursor

    def filter_recent_tweets(
        self,
        tweets: List[Dict[str, Any]],
        cutoff_time: datetime,
        include_retweets: bool,
    ) -> List[Dict[str, Any]]:
        recent: List[Dict[str, Any]] = []
        for tweet in tweets:
            if not include_retweets and tweet.get("retweet"):
                continue
            created_at = tweet.get("created_at")
            if not created_at:
                continue
            parsed_time = parse_date(created_at)
            if parsed_time.tzinfo is None:
                parsed_time = parsed_time.replace(tzinfo=timezone.utc)
            if parsed_time >= cutoff_time:
                recent.append(tweet)
        return recent

    def crawl_recent_posts_for_users(
        self,
        screen_names: List[str],
        hours_back: int,
        include_retweets: bool,
    ) -> Dict[str, List[Dict[str, Any]]]:
        results: Dict[str, List[Dict[str, Any]]] = {}
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)

        for screen_name in screen_names:
            print(f"\n👤 抓取 @{screen_name} 最近 {hours_back} 小时推文...")
            user_info = self.get_user_by_screen_name(screen_name)
            if not user_info or not user_info.get("id"):
                print(f"❌ 无法获取 @{screen_name} 用户ID")
                continue

            all_recent: List[Dict[str, Any]] = []
            cursor = None
            page = 0

            while True:
                page += 1
                response = self.get_user_tweets(user_info["id"], cursor=cursor)
                if not response:
                    break

                tweets, cursor = self.extract_tweets_from_user_response(response)
                if not tweets:
                    break

                recent_tweets = self.filter_recent_tweets(tweets, cutoff_time, include_retweets)
                all_recent.extend(recent_tweets)

                oldest_time = None
                for tweet in tweets:
                    created_at = tweet.get("created_at")
                    if not created_at:
                        continue
                    parsed_time = parse_date(created_at)
                    if parsed_time.tzinfo is None:
                        parsed_time = parsed_time.replace(tzinfo=timezone.utc)
                    if oldest_time is None or parsed_time < oldest_time:
                        oldest_time = parsed_time

                print(
                    f"📄 第 {page} 页: {len(tweets)} 条推文, "
                    f"命中 {len(recent_tweets)} 条"
                )

                if not cursor:
                    break
                if oldest_time and oldest_time < cutoff_time:
                    break

            results[screen_name] = all_recent
            self.save_user_recent_posts(user_info, all_recent, cutoff_time)

        return results

    def save_user_recent_posts(
        self,
        user_info: Dict[str, Any],
        tweets: List[Dict[str, Any]],
        cutoff_time: datetime,
    ) -> None:
        run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        screen_name = user_info.get("screen_name", "unknown")
        filepath = self.data_dir / "user_recent" / f"{screen_name}_{run_timestamp}.json"

        data = {
            "user": user_info,
            "since": cutoff_time.isoformat(),
            "until": datetime.now(timezone.utc).isoformat(),
            "tweet_count": len(tweets),
            "tweets": tweets,
        }

        with open(filepath, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)

        print(f"💾 已保存 @{screen_name} 数据: {filepath}")


if __name__ == "__main__":
    crawler = XCrawler()
    targets = crawler.config.get("user_targets", {})
    screen_names = targets.get("screen_names", [])
    hours_back = targets.get("hours_back", 24)
    include_retweets = targets.get("include_retweets", True)

    if not screen_names:
        print("❌ 未配置 user_targets.screen_names")
    else:
        crawler.crawl_recent_posts_for_users(screen_names, hours_back, include_retweets)
