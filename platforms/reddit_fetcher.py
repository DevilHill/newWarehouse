"""
Reddit 平台数据抓取模块

功能：
- 抓取指定板块的帖子列表
- 抓取高热度帖子的评论
- 数据清洗并存入数据库

使用方式：
    from platforms.reddit_fetcher import sync_reddit
    result = sync_reddit(subreddit="programming", fetch_comments=True)
"""
from Common.http_utils import http_request
from Common.pgdb_common import insert_posts, insert_comments


# ------------------------------
# 获取Reddit帖子列表
# ------------------------------
def fetch_reddit_posts(subreddit="programming", limit=50):
    """
    获取Reddit帖子列表

    功能：
    - 调用Reddit JSON API获取最新帖子
    - 无需认证，公开接口

    参数：
        subreddit: 板块名称（如 programming, python）
        limit: 获取数量（最大100）

    返回：
        dict: http_request返回的请求结果
    """
    url = f"https://www.reddit.com/r/{subreddit}/new.json?limit={limit}"

    print(f"请求Reddit帖子: r/{subreddit}, 数量: {limit}")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
        "Referer": "https://www.reddit.com/",
    }

    return http_request(url, headers=headers)


# ------------------------------
# 解析Reddit帖子数据
# ------------------------------
def parse_reddit_posts(json_text, request_id=None):
    """
    解析Reddit JSON数据

    功能：
    - 提取帖子关键信息
    - 转换为social_posts表格式

    参数：
        json_text: JSON字符串
        request_id: API请求记录ID（可选）

    返回：
        tuple: (帖子列表, 成功数, 失败数)
    """
    import json

    print("DEBUG: 开始解析Reddit帖子数据")

    posts = []
    success_count = 0
    error_count = 0

    try:
        data = json.loads(json_text)
        children = data.get("data", {}).get("children", [])
    except Exception as e:
        print(f"ERROR: JSON解析失败: {e}")
        return [], 0, 0

    for child in children:
        try:
            post_data = child.get("data", {})
            if not post_data:
                error_count += 1
                continue

            # 构造统一格式
            post = {
                "post_id": post_data.get("id", "").strip(),
                "platform": "reddit",
                "title": post_data.get("title", "").strip(),
                "subreddit": post_data.get("subreddit", "").strip(),
                "author": post_data.get("author", "").strip(),
                "post_body": post_data.get("selftext", "").strip(),
                "created_utc": str(post_data.get("created_utc", "")),
                "score": post_data.get("score", 0),
                "upvote_ratio": post_data.get("upvote_ratio", 0.0),
                "num_comments": post_data.get("num_comments", 0),
                "num_crossposts": post_data.get("num_crossposts", 0),
                "url": post_data.get("url", "").strip(),
                "reddit_domain": post_data.get("domain", "").strip(),
                "request_id": request_id
            }

            if not post["post_id"]:
                error_count += 1
                continue

            posts.append(post)
            success_count += 1

        except Exception as e:
            print(f"WARNING: 解析单条帖子失败: {e}")
            error_count += 1

    print(f"帖子解析完成: 成功 {success_count} 条, 失败 {error_count} 条")
    return posts, success_count, error_count


# ------------------------------
# 获取帖子评论
# ------------------------------
def fetch_reddit_comments(post_id):
    """
    获取Reddit帖子评论

    功能：
    - 调用Reddit评论API
    - 返回原始JSON数据

    参数：
        post_id: 帖子ID

    返回：
        dict: http_request返回的请求结果
    """
    url = f"https://www.reddit.com/comments/{post_id}.json"

    print(f"DEBUG: 请求帖子评论: {post_id}")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
        "Referer": "https://www.reddit.com/",
    }

    return http_request(url, headers=headers)


# ------------------------------
# 解析评论数据（递归）
# ------------------------------
def parse_reddit_comments(json_data, post_id, depth=0):
    """
    解析Reddit评论JSON数据

    功能：
    - 递归解析嵌套评论
    - 转换为social_post_comments表格式

    参数：
        json_data: 评论JSON数据（字符串或对象）
        post_id: 所属帖子ID
        depth: 评论层级（0为顶层评论）

    返回：
        list: 评论列表
    """
    import json

    comments = []

    # 字符串转JSON
    if isinstance(json_data, str):
        try:
            json_data = json.loads(json_data)
        except:
            return comments

    # Reddit评论API返回的是数组，第二项是评论数据
    if not isinstance(json_data, list) or len(json_data) < 2:
        return comments

    comment_data = json_data[1].get("data", {}).get("children", [])

    for item in comment_data:
        kind = item.get("kind")
        data = item.get("data", {})

        # t1表示评论类型
        if kind != "t1":
            continue

        # 构造统一格式（不包含request_id，通过post_id关联帖子）
        comment = {
            "platform": "reddit",
            "post_id": post_id,
            "comment_id": data.get("id", ""),
            "author": data.get("author", ""),
            "body": data.get("body", ""),
            "score": data.get("score", 0),
            "ups": data.get("ups", 0),
            "created_utc": str(data.get("created_utc", "")),
            "subreddit": data.get("subreddit", ""),
            "depth": depth,
            "is_submitter": data.get("is_submitter", False),
            "permalink": data.get("permalink", ""),
            "link_id": data.get("link_id", "")
        }
        comments.append(comment)

        # 递归处理子评论
        replies = data.get("replies", {})
        if isinstance(replies, dict):
            children = replies.get("data", {}).get("children", [])
            for child in children:
                comments.extend(parse_reddit_comments(
                    [{}, {"data": {"children": [child]}}],
                    post_id,
                    depth + 1
                ))

    return comments


# ------------------------------
# 批量获取符合条件的帖子评论
# ------------------------------
def fetch_comments_for_posts(posts, score_threshold=50):
    """
    批量获取符合条件的帖子评论

    功能：
    - 筛选score超过阈值的帖子
    - 批量抓取评论

    参数：
        posts: 帖子列表
        score_threshold: score阈值（只抓取热度超过此值的帖子评论）

    返回：
        list: 所有评论
    """
    # 筛选高热度帖子
    filtered_posts = [p for p in posts if p.get("score", 0) > score_threshold]

    if not filtered_posts:
        print(f"没有帖子 score > {score_threshold}")
        return []

    print(f"共有 {len(filtered_posts)} 个帖子 score > {score_threshold}，开始抓取评论...")

    all_comments = []

    for i, post in enumerate(filtered_posts):
        post_id = post.get("post_id", "")
        score = post.get("score", 0)

        print(f"[{i+1}/{len(filtered_posts)}] 抓取帖子 {post_id} 评论 (score: {score})...")

        result = fetch_reddit_comments(post_id)

        if result["success"]:
            comments = parse_reddit_comments(result["text"], post_id)
            all_comments.extend(comments)
            print(f"获取 {len(comments)} 条评论")
        else:
            print(f"WARNING: 失败: {result['error']}")

    return all_comments


# ------------------------------
# Reddit同步主函数
# ------------------------------
def sync_reddit(subreddit="programming", limit=50, fetch_comments=True, score_threshold=50):
    """
    Reddit数据同步完整流程

    执行步骤：
    1. 获取指定板块帖子列表
    2. 解析并存入数据库
    3. 筛选高热度帖子获取评论
    4. 评论入库

    参数：
        subreddit: 板块名称
        limit: 帖子数量
        fetch_comments: 是否抓取评论
        score_threshold: 评论抓取的score阈值

    返回：
        dict: 同步结果
    """
    print("=" * 50)
    print(f"开始 Reddit 数据同步 - r/{subreddit}")
    print("=" * 50)

    result = {
        "success": False,
        "posts_fetched": 0,
        "posts_inserted": 0,
        "comments_fetched": 0,
        "comments_inserted": 0
    }

    try:
        # 步骤1: 抓取帖子
        print("=" * 20 + " 步骤1: 抓取帖子列表 " + "=" * 20)
        fetch_result = fetch_reddit_posts(subreddit, limit)

        if not fetch_result["success"]:
            print(f"ERROR: 请求失败: {fetch_result['error']}")
            return result

        # 步骤2: 解析帖子
        print("=" * 20 + " 步骤2: 解析帖子数据 " + "=" * 20)
        posts, success_count, error_count = parse_reddit_posts(fetch_result["text"], fetch_result.get("request_id"))
        result["posts_fetched"] = len(posts)

        if not posts:
            print("WARNING: 未获取到任何帖子数据")
            return result

        # 步骤3: 帖子入库
        print("=" * 20 + " 步骤3: 帖子数据入库 " + "=" * 20)
        inserted, skipped = insert_posts(posts, "reddit")
        result["posts_inserted"] = inserted

        # 步骤4: 抓取评论
        if fetch_comments:
            print("=" * 20 + f" 步骤4: 抓取评论 (score > {score_threshold}) " + "=" * 20)
            comments = fetch_comments_for_posts(posts, score_threshold)
            result["comments_fetched"] = len(comments)

            if comments:
                print("=" * 20 + " 步骤5: 评论数据入库 " + "=" * 20)
                inserted_comments, _ = insert_comments(comments)
                result["comments_inserted"] = inserted_comments

        result["success"] = True
        print(f"Reddit同步完成: 帖子 {result['posts_inserted']} 条, 评论 {result['comments_inserted']} 条")

    except Exception as e:
        print(f"ERROR: Reddit同步失败: {e}")

    return result