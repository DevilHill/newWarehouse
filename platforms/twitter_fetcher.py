"""
Twitter/X 平台数据抓取模块

功能：
- 通过Nitter RSS接口抓取推文
- 数据清洗并转换为统一格式
- 存入social_posts表

使用方式：
    from platforms.twitter_fetcher import sync_twitter
    result = sync_twitter()

注意：
- Nitter是Twitter的开源前端代理，通过RSS获取数据
- RSS只能获取推文内容，无法获取评论
- 如需获取评论，需要使用Twitter官方API（需付费）
"""
import feedparser
from Common.http_utils import http_request
from Common.pgdb_common import insert_posts


# ------------------------------
# 获取Nitter RSS内容
# ------------------------------
def fetch_nitter_rss(handle):
    """
    获取指定用户的Nitter RSS

    功能：
    - 通过Nitter代理获取Twitter用户的RSS feed
    - RSS包含用户最近的推文

    参数：
        handle: Twitter用户handle（如 @Epomaker 或 Epomaker）

    返回：
        dict: http_request返回的请求结果
    """
    handle = handle.lstrip("@")
    url = f"https://nitter.net/{handle}/rss"

    print(f"请求Nitter RSS: {url}")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    return http_request(url, headers=headers)


# ------------------------------
# 解析RSS数据
# ------------------------------
def parse_rss_feed(xml_data, brand_id="", request_id=None):
    """
    解析RSS XML数据

    功能：
    - 使用feedparser解析RSS
    - 提取推文关键信息
    - 转换为social_posts表格式

    参数：
        xml_data: RSS XML字符串
        brand_id: 品牌标识（用于标记数据来源）
        request_id: API请求记录ID

    返回：
        tuple: (帖子列表, 跳过数)
    """
    print("DEBUG: 开始解析RSS数据")
    feed = feedparser.parse(xml_data)

    posts = []
    skipped = 0

    for entry in feed.entries:
        try:
            post_id = entry.get('id', '').strip()
            title = entry.get('title', '').strip()
            author = entry.get('author', '').strip()
            summary = entry.get('summary', '').strip()
            pub_date = entry.get('published', '').strip()
            link = entry.get('link', '').strip()

            # 没有唯一ID则跳过
            if not post_id:
                skipped += 1
                continue

            # 构造统一格式
            posts.append({
                "post_id": post_id,
                "platform": "twitter",
                "title": title,
                "subreddit": None,
                "author": author,
                "post_body": summary,
                "created_utc": pub_date,
                "score": None,
                "upvote_ratio": None,
                "num_comments": None,
                "num_crossposts": None,
                "url": link,
                "reddit_domain": brand_id,
                "request_id": request_id
            })

        except Exception as e:
            print(f"WARNING: 解析单条推文失败: {e}")
            skipped += 1

    print(f"RSS解析完成: 成功 {len(posts)} 条, 跳过 {skipped} 条")
    return posts, skipped


# ------------------------------
# 从数据库账号抓取Twitter数据
# ------------------------------
def fetch_twitter_from_accounts():
    """
    从数据库配置抓取Twitter数据

    功能：
    - 读取social_accounts表中活跃的Twitter账号
    - 遍历每个账号获取推文
    - 合并所有推文数据

    返回：
        list: 所有帖子列表
    """
    from Common.pgdb_common import get_active_accounts

    # 获取活跃账号
    accounts = get_active_accounts(platform="twitter")

    if not accounts:
        print("WARNING: 未配置活跃的Twitter账号")
        return []

    all_posts = []
    print(f"共有 {len(accounts)} 个活跃Twitter账号，开始抓取...")

    for i, account in enumerate(accounts):
        handle = account.get("handle", "")
        display_name = account.get("display_name", handle)
        brand_id = account.get("brand_id", "")

        print(f"[{i+1}/{len(accounts)}] 抓取 {display_name} ({handle})...")

        # 获取RSS
        result = fetch_nitter_rss(handle)

        if not result["success"]:
            print(f"WARNING: 请求失败: {result['error']}")
            continue

        # 解析数据（传递request_id）
        posts, skipped = parse_rss_feed(result["text"], brand_id, result.get("request_id"))
        all_posts.extend(posts)

        print(f"获取 {len(posts)} 条推文")

    print(f"抓取完成，共获取 {len(all_posts)} 条推文")
    return all_posts


# ------------------------------
# Twitter同步主函数
# ------------------------------
def sync_twitter():
    """
    Twitter数据同步完整流程

    执行步骤：
    1. 从数据库获取活跃账号
    2. 通过Nitter RSS抓取推文
    3. 解析并转换为统一格式
    4. 存入social_posts表

    返回：
        dict: {
            "success": bool,
            "posts_fetched": int,
            "posts_inserted": int
        }
    """
    print("=" * 50)
    print("开始 Twitter 数据同步")
    print("=" * 50)

    result = {
        "success": False,
        "posts_fetched": 0,
        "posts_inserted": 0
    }

    try:
        # 步骤1: 抓取数据
        print("=" * 20 + " 步骤1: 抓取推文数据 " + "=" * 20)
        posts = fetch_twitter_from_accounts()
        result["posts_fetched"] = len(posts)

        if not posts:
            print("WARNING: 未获取到任何推文数据")
            return result

        # 步骤2: 存入数据库
        print("=" * 20 + " 步骤2: 推文数据入库 " + "=" * 20)
        inserted, skipped = insert_posts(posts, "twitter")
        result["posts_inserted"] = inserted
        result["success"] = True

        print(f"Twitter同步完成: 获取 {len(posts)} 条, 入库 {inserted} 条, 跳过 {skipped} 条")

    except Exception as e:
        print(f"ERROR: Twitter同步失败: {e}")

    return result