#!/usr/bin/env python3
"""
配置加载器 - 支持从.env文件和config.json加载配置
优先级: .env > config.json > 默认值
"""

import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class ConfigLoader:
    """统一的配置管理器"""

    def __init__(self, config_file="config.json"):
        self.config_file = Path(config_file)
        self.config = self._load_config()

    def _load_config(self):
        """加载配置，优先级: .env > config.json > 默认值"""
        config = {
            "authentication": {
                "cookies": {},
                "headers": {},
            },
            "settings": {
                "requests_per_hour": 400,
                "retry_attempts": 3,
                "retry_delay": 5,
                "timeout": 30,
            },
            "user_targets": {
                "screen_names": [],
                "hours_back": 24,
                "include_retweets": True,
                "endpoints": {
                    "user_by_screen_name": "YOUR_USER_BY_SCREEN_NAME_QUERY_ID/UserByScreenName",
                    "user_tweets": "YOUR_USER_TWEETS_QUERY_ID/UserTweets",
                },
            },
            "proxy": {
                "http": None,
                "https": None,
            },
        }

        if self.config_file.exists():
            with open(self.config_file, "r", encoding="utf-8") as file:
                json_config = json.load(file)
                self._deep_update(config, json_config)

        if os.getenv("X_AUTH_TOKEN"):
            config["authentication"]["cookies"]["auth_token"] = os.getenv("X_AUTH_TOKEN")
        if os.getenv("X_CT0_TOKEN"):
            config["authentication"]["cookies"]["ct0"] = os.getenv("X_CT0_TOKEN")
        if os.getenv("X_BEARER_TOKEN"):
            config["authentication"]["headers"]["Authorization"] = os.getenv("X_BEARER_TOKEN")
        if os.getenv("X_CSRF_TOKEN"):
            config["authentication"]["headers"]["X-Csrf-Token"] = os.getenv("X_CSRF_TOKEN")

        if os.getenv("HTTP_PROXY"):
            config["proxy"]["http"] = os.getenv("HTTP_PROXY")
        if os.getenv("HTTPS_PROXY"):
            config["proxy"]["https"] = os.getenv("HTTPS_PROXY")

        if os.getenv("REQUESTS_PER_HOUR"):
            config["settings"]["requests_per_hour"] = int(os.getenv("REQUESTS_PER_HOUR"))
        if os.getenv("RETRY_ATTEMPTS"):
            config["settings"]["retry_attempts"] = int(os.getenv("RETRY_ATTEMPTS"))
        if os.getenv("RETRY_DELAY"):
            config["settings"]["retry_delay"] = int(os.getenv("RETRY_DELAY"))
        if os.getenv("TIMEOUT"):
            config["settings"]["timeout"] = int(os.getenv("TIMEOUT"))

        return config

    def _deep_update(self, base, update):
        """深度更新字典"""
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_update(base[key], value)
            else:
                base[key] = value

    def get(self, key_path, default=None):
        """通过点分路径获取配置值"""
        keys = key_path.split(".")
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def save_to_json(self, output_file=None):
        """保存当前配置到JSON文件"""
        output_file = output_file or self.config_file
        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(self.config, file, ensure_ascii=False, indent=2)
        print(f"✅ 配置已保存到: {output_file}")

    def validate(self):
        """验证必要的配置是否存在"""
        errors = []

        if not self.get("authentication.cookies.auth_token"):
            errors.append("缺少 auth_token (X_AUTH_TOKEN)")
        if not self.get("authentication.cookies.ct0"):
            errors.append("缺少 ct0 (X_CT0_TOKEN)")

        if errors:
            print("⚠️ 配置验证失败:")
            for error in errors:
                print(f"  ❌ {error}")
            return False

        print("✅ 配置验证通过")
        return True

    def get_proxy_settings(self):
        """获取代理设置"""
        proxy = self.config.get("proxy", {})
        if proxy.get("http") or proxy.get("https"):
            return {
                "http": proxy.get("http"),
                "https": proxy.get("https"),
            }
        return None


def main():
    """测试配置加载"""
    print("🔧 配置加载器测试")

    loader = ConfigLoader()

    print("\n📋 当前配置:")
    auth_token = loader.get("authentication.cookies.auth_token", "未设置")
    ct0_token = loader.get("authentication.cookies.ct0", "未设置")
    print(f"  Auth Token: {str(auth_token)[:20]}...")
    print(f"  CT0 Token: {str(ct0_token)[:20]}...")
    print(f"  代理设置: {loader.get_proxy_settings() or '未设置'}")

    print("\n🔍 验证配置:")
    loader.validate()

    if not loader.validate():
        print("\n💡 配置方法:")
        print("1. 复制 .env.example 为 .env 并填入你的配置")
        print("2. 或运行 python auth_setup.py 自动获取认证信息")


if __name__ == "__main__":
    main()
