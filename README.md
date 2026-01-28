# X账号推文爬虫 🚀

专注抓取**指定账号**最近 24 小时的推文正文和元数据，输出 JSON 文件，适合定时任务每日运行。

## ✨ 功能概览

- ✅ 指定账号列表批量抓取
- ✅ 只保留最近 N 小时推文（默认 24 小时）
- ✅ 输出 JSON（包含推文正文、发布时间、互动统计、媒体信息等）

## 🚀 快速开始

### 1. 安装依赖
```bash
./setup.sh
# 或手动安装
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置认证
推荐使用 `.env`：
```bash
cp .env.example .env
# 编辑 .env 文件，填入认证信息
```

或者使用 `config.json`：
```bash
cp config_template.json config.json
# 编辑 config.json 填入认证信息
```

**优先级**: `.env` > `config.json` > 默认值

### 3. 配置需要抓取的账号
在 `config.json` 中配置：
```json
"user_targets": {
  "screen_names": ["elonmusk", "tim_cook"],
  "hours_back": 24,
  "include_retweets": true,
  "endpoints": {
    "user_by_screen_name": "YOUR_USER_BY_SCREEN_NAME_QUERY_ID/UserByScreenName",
    "user_tweets": "YOUR_USER_TWEETS_QUERY_ID/UserTweets"
  }
}
```

#### 获取 GraphQL Query ID
1. 登录 X（网页端）并打开开发者工具
2. 切换到 Network，筛选 `graphql`
3. 访问任意用户主页，找到 `UserByScreenName` 请求，复制路径中的 `Query ID`
4. 点击用户时间线加载推文，找到 `UserTweets` 请求，复制 `Query ID`

最终配置示例：
```
user_by_screen_name = "N0wQ1dG3XyZabc123/UserByScreenName"
user_tweets = "QweRty12345AbcDe/UserTweets"
```

### 4. 运行
```bash
# 使用 config.json 中的账号列表
python run_crawler.py

# 覆盖账号列表
python run_crawler.py --users elonmusk,tim_cook

# 覆盖回溯小时数
python run_crawler.py --hours-back 12

# 不包含转推
python run_crawler.py --no-retweets
```

## 📊 输出位置

- **输出目录**: `crawler_data/user_recent/`
- **文件命名**: `screen_name_YYYYMMDD_HHMMSS.json`

示例结构：
```json
{
  "user": {
    "id": "44196397",
    "name": "Elon Musk",
    "screen_name": "elonmusk",
    "followers_count": 100000000,
    "verified": true
  },
  "since": "2024-01-01T00:00:00+00:00",
  "until": "2024-01-02T00:00:00+00:00",
  "tweet_count": 12,
  "tweets": [
    {
      "id": "1234567890",
      "text": "Hello world",
      "created_at": "Mon Jan 01 12:00:00 +0000 2024",
      "lang": "en",
      "media": [],
      "stats": {
        "retweet_count": 10,
        "favorite_count": 100,
        "reply_count": 5,
        "quote_count": 2
      }
    }
  ]
}
```

## 🔧 环境变量

```bash
# X平台认证
X_AUTH_TOKEN=your_auth_token
X_CT0_TOKEN=your_ct0_token
X_BEARER_TOKEN=your_bearer_token
X_CSRF_TOKEN=your_csrf_token

# 代理配置（可选）
HTTP_PROXY=http://127.0.0.1:7890
HTTPS_PROXY=http://127.0.0.1:7890
```

## 📄 许可

MIT License
