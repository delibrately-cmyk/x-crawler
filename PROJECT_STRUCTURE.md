# 项目结构说明

## 📁 精简项目结构

```
x_crawler/
├── 🚀 核心文件
│   ├── crawler.py              # X账号推文爬虫引擎
│   └── run_crawler.py          # 命令行入口
│
├── ⚙️ 配置
│   ├── config.json             # API认证与账号列表配置
│   └── config_template.json    # 配置模板
│
├── 📊 数据目录
│   └── crawler_data/
│       ├── user_recent/        # 最近N小时推文输出
│       └── raw_responses/      # API原始响应
│
├── 🔧 工具 (可选)
│   └── tools/                  # 分析验证工具
│
├── 📦 环境
│   ├── requirements.txt        # 依赖列表
│   └── setup.sh                # 安装脚本
│
└── 📁 其他
    ├── README.md               # 使用说明
    └── archive/                # 历史文件存档
```

## 🚀 核心使用流程

1. **配置认证与账号列表**: `config.json`
2. **运行爬虫**: `python run_crawler.py`
3. **查看输出**: `crawler_data/user_recent/`

## 📋 文件功能说明

### 核心组件
- `crawler.py`: X账号推文抓取引擎，支持账号列表+时间窗口过滤
- `run_crawler.py`: 命令行接口，支持覆盖账号列表/时间窗口

### 配置系统
- `config.json`: API认证、请求限制、目标账号列表
- `config_template.json`: 配置模板

### 数据流向
```
API请求 → 原始响应(crawler_data/raw_responses/) → 过滤 → 输出JSON(crawler_data/user_recent/)
```
