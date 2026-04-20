# 社交媒体数据抓取项目

本项目用于抓取 Twitter/X、Reddit、YouTube 三个平台的公开数据，并存储到 PostgreSQL 数据库中。

## 目录结构

```
test_script/
├── Common/                 # 公共模块
│   ├── config_reader.py    # 配置文件读取
│   ├── http_utils.py       # HTTP请求工具
│   ├── pgdb_common.py      # 数据库操作
│   └── logger_utils.py     # 日志工具（已改用print）
│
├── platforms/              # 平台抓取模块
│   ├── __init__.py         # 模块导出
│   ├── twitter_fetcher.py  # Twitter数据抓取
│   ├── reddit_fetcher.py   # Reddit数据抓取
│   └── youtube_fetcher.py  # YouTube数据抓取
│
├── sync_manager.py         # 统一同步入口
├── test_runner.py          # 测试入口
├── asset.json              # 配置文件（API Key等）
└── recycle/                # 废弃代码目录
```

---

## 环境配置

### 1. Python 虚拟环境

项目使用 Python 虚拟环境（.venv），激活方式：

```bash
# Windows
.venv\Scripts\activate

# 运行脚本
.venv\Scripts\python.exe script.py
```

### 2. PostgreSQL 数据库

数据库连接配置（在 `Common/pgdb_common.py` 中）：

```python
DB_CONFIG = {
    "dbname": "postgres",
    "user": "postgres",
    "password": "123456",
    "host": "localhost",
    "port": "5432"
}
```

### 3. API Key 配置

在 `asset.json` 文件中配置：

```json
{
    "youtube_api_key": "YOUR_API_KEY",
    "twitter_bearer_token": ""
}
```

### 4. 监控账号配置

账号数据存储在数据库 `social_accounts` 表中，字段说明：

| 字段 | 说明 |
|-----|------|
| platform | 平台名称（twitter/reddit/youtube） |
| handle | 账号handle（如 @Epomaker） |
| display_name | 显示名称 |
| is_active_monitoring | 是否启用监控 |

---

## 模块介绍

### Common 模块

#### config_reader.py - 配置读取

```python
from Common.config_reader import get_youtube_api_key, get_config

# 获取YouTube API Key
api_key = get_youtube_api_key()

# 获取任意配置项
value = get_config("key", default="default_value")
```

| 函数 | 说明 |
|-----|------|
| `load_config()` | 加载 asset.json 配置文件 |
| `get_youtube_api_key()` | 获取 YouTube API Key |
| `get_config(key, default)` | 获取指定配置项 |

---

#### http_utils.py - HTTP请求工具

```python
from Common.http_utils import http_request, build_url

# 发送GET请求
result = http_request("https://api.example.com/data")

# 构建带参数的URL
url = build_url("https://api.example.com", {"key": "value", "id": 123})
```

| 函数 | 说明 |
|-----|------|
| `http_request(url, method, headers, ...)` | 通用HTTP请求，返回包含 success、text、request_id 的字典 |
| `build_url(base_url, params)` | 构建带查询参数的完整URL |
| `get_proxy()` | 获取系统代理配置 |

**http_request 返回值：**

```python
{
    "success": bool,        # 请求是否成功
    "status_code": int,     # HTTP状态码
    "content": bytes,       # 响应原始内容
    "text": str,            # 响应文本内容
    "error": str,           # 错误信息
    "request_id": int       # API记录ID（自动记录到数据库）
}
```

---

#### pgdb_common.py - 数据库操作

```python
from Common.pgdb_common import insert_posts, insert_comments, get_active_accounts, insert_api_record

# 插入帖子数据
inserted, skipped = insert_posts(posts_list, "twitter")

# 插入评论数据
inserted, failed = insert_comments(comments_list)

# 获取活跃账号列表
accounts = get_active_accounts(platform="youtube")

# 记录API请求
request_id = insert_api_record("GET", "https://...", 200, "response_content")
```

| 函数 | 说明 |
|-----|------|
| `insert_records(table, records, conflict_cols)` | 通用插入方法，支持 ON CONFLICT 去重 |
| `insert_posts(posts, platform)` | 插入帖子到 social_posts 表 |
| `insert_comments(comments)` | 插入评论到 social_post_comments 表 |
| `get_active_accounts(platform)` | 获取活跃监控账号列表 |
| `insert_api_record(method, url, code, content)` | 记录API请求到 api_request_records 表 |
| `is_post_exists(post_id, platform)` | 判断帖子是否已存在 |

---

### Platforms 模块

#### twitter_fetcher.py - Twitter数据抓取

通过 Nitter RSS 接口抓取推文（免费，无需API Key）。

```python
from platforms.twitter_fetcher import sync_twitter, fetch_twitter_from_accounts

# 执行完整同步流程
result = sync_twitter()

# 仅抓取数据不入库
posts = fetch_twitter_from_accounts()
```

| 函数 | 说明 |
|-----|------|
| `fetch_nitter_rss(handle)` | 获取指定用户的Nitter RSS |
| `parse_rss_feed(xml_data, brand_id, request_id)` | 解析RSS XML数据 |
| `fetch_twitter_from_accounts()` | 从数据库账号抓取所有推文 |
| `sync_twitter()` | **主入口**：完整同步流程 |

**sync_twitter 返回值：**

```python
{
    "success": bool,
    "posts_fetched": int,    # 获取数量
    "posts_inserted": int    # 入库数量
}
```

---

#### reddit_fetcher.py - Reddit数据抓取

通过 Reddit JSON API 抓取帖子和评论（免费，无需API Key）。

```python
from platforms.reddit_fetcher import sync_reddit, fetch_reddit_posts, fetch_comments_for_posts

# 执行完整同步流程
result = sync_reddit(subreddit="programming", fetch_comments=True)

# 仅抓取帖子
posts_result = fetch_reddit_posts("python", limit=100)

# 仅抓取高热度帖子评论
comments = fetch_comments_for_posts(posts, score_threshold=100)
```

| 函数 | 说明 |
|-----|------|
| `fetch_reddit_posts(subreddit, limit)` | 获取板块帖子列表 |
| `parse_reddit_posts(json_text, request_id)` | 解析帖子JSON数据 |
| `fetch_reddit_comments(post_id)` | 获取帖子评论 |
| `parse_reddit_comments(json_data, post_id, depth)` | 递归解析评论数据 |
| `fetch_comments_for_posts(posts, score_threshold)` | 批量获取高热度帖子评论 |
| `sync_reddit(subreddit, limit, fetch_comments, score_threshold)` | **主入口**：完整同步流程 |

**sync_reddit 参数：**

| 参数 | 默认值 | 说明 |
|-----|-------|------|
| subreddit | "programming" | 板块名称 |
| limit | 50 | 帖子数量 |
| fetch_comments | True | 是否抓取评论 |
| score_threshold | 50 | 评论抓取的score阈值 |

**sync_reddit 返回值：**

```python
{
    "success": bool,
    "posts_fetched": int,
    "posts_inserted": int,
    "comments_fetched": int,
    "comments_inserted": int
}
```

---

#### youtube_fetcher.py - YouTube数据抓取

通过 YouTube Data API v3 抓取视频和评论（需要API Key）。

```python
from platforms.youtube_fetcher import sync_youtube, fetch_youtube_from_accounts, get_video_comments

# 执行完整同步流程
result = sync_youtube(fetch_comments=True)

# 仅抓取视频
videos = fetch_youtube_from_accounts(published_after="2026-01-01T00:00:00Z")

# 仅抓取视频评论
comments_result = get_video_comments("video_id", max_results=100)
```

| 函数 | 说明 |
|-----|------|
| `get_channel_id(handle)` | 通过handle获取channel_id |
| `search_channel_videos(channel_id, published_after, max_results)` | 搜索频道最新视频 |
| `get_video_details(video_ids)` | 获取视频详细信息 |
| `get_video_comments(video_id, max_results)` | 获取视频评论 |
| `prepare_posts(videos, brand_id, request_id)` | 转换视频数据为social_posts格式 |
| `fetch_youtube_from_accounts(published_after, max_results)` | 从数据库账号抓取视频 |
| `sync_youtube(published_after, max_results, fetch_comments, max_comments)` | **主入口**：完整同步流程 |

**sync_youtube 参数：**

| 参数 | 默认值 | 说明 |
|-----|-------|------|
| published_after | 最近30天 | ISO 8601时间，只抓取此时间之后的视频 |
| max_results_per_channel | 10 | 每个频道最大视频数 |
| fetch_comments | True | 是否抓取评论 |
| max_comments_per_video | 100 | 每个视频最大评论数 |

**sync_youtube 返回值：**

```python
{
    "success": bool,
    "videos_fetched": int,
    "posts_inserted": int,
    "comments_fetched": int,
    "comments_inserted": int
}
```

---

### sync_manager.py - 统一同步入口

提供统一的同步管理接口，支持单平台和多平台同步。

```python
from sync_manager import sync_platform, sync_all

# 同步指定平台
result = sync_platform("youtube")
result = sync_platform("reddit", subreddit="python", limit=100)
result = sync_platform("twitter")

# 同步所有平台
results = sync_all()
```

**命令行使用：**

```bash
# 同步所有平台
python sync_manager.py

# 同步指定平台
python sync_manager.py twitter
python sync_manager.py reddit
python sync_manager.py youtube
```

---

## 使用方式

### 1. 同步所有平台

```bash
# 命令行
python sync_manager.py

# 或代码调用
from sync_manager import sync_all
results = sync_all()
```

### 2. 单独抓取 Twitter

```bash
# 命令行
python sync_manager.py twitter

# 代码调用
from platforms.twitter_fetcher import sync_twitter
result = sync_twitter()
```

### 3. 单独抓取 Reddit

```bash
# 命令行
python sync_manager.py reddit

# 代码调用 - 使用默认参数
from platforms.reddit_fetcher import sync_reddit
result = sync_reddit()

# 代码调用 - 自定义参数
result = sync_reddit(
    subreddit="python",       # 板块名称
    limit=100,               # 帖子数量
    fetch_comments=True,     # 抓取评论
    score_threshold=100      # 只抓score>100的帖子评论
)
```

### 4. 单独抓取 YouTube

```bash
# 命令行
python sync_manager.py youtube

# 代码调用 - 使用默认参数
from platforms.youtube_fetcher import sync_youtube
result = sync_youtube()

# 代码调用 - 自定义参数
result = sync_youtube(
    published_after="2026-01-01T00:00:00Z",  # 时间范围
    max_results_per_channel=20,              # 每频道视频数
    fetch_comments=True,                     # 抓取评论
    max_comments_per_video=50                # 每视频评论数
)

# 只抓取视频不入库
videos = fetch_youtube_from_accounts(published_after="2026-03-01T00:00:00Z")
```

---

## 数据库表结构

### social_posts - 帖子表

| 字段 | 类型 | 说明 |
|-----|------|------|
| id | SERIAL | 主键 |
| platform | VARCHAR | 平台名称 |
| post_id | VARCHAR | 帖子唯一ID |
| title | TEXT | 标题 |
| author | VARCHAR | 作者 |
| post_body | TEXT | 正文内容 |
| score | INTEGER | 得分/播放量 |
| num_comments | INTEGER | 评论数 |
| url | TEXT | 原文链接 |
| request_id | INTEGER | API请求记录ID |

### social_post_comments - 评论表

| 字段 | 类型 | 说明 |
|-----|------|------|
| id | SERIAL | 主键 |
| platform | VARCHAR | 平台名称 |
| post_id | VARCHAR | 所属帖子ID |
| comment_id | VARCHAR | 评论唯一ID |
| author | VARCHAR | 作者 |
| body | TEXT | 评论内容 |
| score | INTEGER | 得分 |
| depth | INTEGER | 评论层级 |

### api_request_records - API请求记录表

| 字段 | 类型 | 说明 |
|-----|------|------|
| id | SERIAL | 主键（request_id） |
| request_method | VARCHAR | 请求方法 |
| request_url | TEXT | 请求URL |
| response_code | INTEGER | 响应状态码 |
| response_content | TEXT | 响应内容 |

---

## 注意事项

1. **Twitter**: 使用 Nitter RSS 接口，免费但只能获取推文，无法获取评论
2. **Reddit**: 使用 JSON API，免费，可获取帖子和评论
3. **YouTube**: 需要 YouTube Data API Key，可获取视频和评论
4. **去重机制**: 使用 `ON CONFLICT (platform, post_id)` 实现自动去重
5. **评论关联**: 评论表通过 `post_id` 关联帖子，不存储 `request_id`