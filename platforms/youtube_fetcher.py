"""
YouTube 平台数据抓取模块

功能：
- 抓取指定频道的最新视频
- 抓取视频评论
- 数据清洗并存入数据库

使用方式：
    from platforms.youtube_fetcher import sync_youtube
    result = sync_youtube(published_after="2026-01-01T00:00:00Z")

注意：
- 需要配置YouTube API Key（在asset.json中设置youtube_api_key）
- 频道账号配置在数据库social_accounts表中
"""
from Common.http_utils import http_request, build_url
from Common.config_reader import get_youtube_api_key
from Common.pgdb_common import insert_posts, insert_comments, get_active_accounts

# YouTube API 基础URL
YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


# ------------------------------
# 获取频道ID
# ------------------------------
def get_channel_id(handle):
    """
    通过handle获取channel_id

    功能：
    - 调用YouTube Data API v3的channels接口
    - 通过forHandle参数查询频道

    参数：
        handle: YouTube频道handle（如 @KiwiEarsOfficial）

    返回：
        dict: {
            "success": bool,
            "channel_id": str,
            "channel_title": str,
            "request_id": int,
            "error": str
        }
    """
    api_key = get_youtube_api_key()
    if not api_key:
        return {"success": False, "channel_id": "", "channel_title": "", "request_id": None, "error": "API Key未配置"}

    # 构建请求URL
    params = {"key": api_key, "forHandle": handle.lstrip("@"), "part": "id,snippet"}
    url = build_url(f"{YOUTUBE_API_BASE}/channels", params)

    print(f"DEBUG: 获取频道ID: {handle}")

    result = http_request(url)

    if not result["success"]:
        return {"success": False, "channel_id": "", "channel_title": "", "request_id": result.get("request_id"), "error": result["error"]}

    import json
    try:
        data = json.loads(result["text"])
        items = data.get("items", [])
        if not items:
            return {"success": False, "channel_id": "", "channel_title": "", "request_id": result.get("request_id"), "error": "未找到频道"}

        channel = items[0]
        return {
            "success": True,
            "channel_id": channel.get("id", ""),
            "channel_title": channel.get("snippet", {}).get("title", ""),
            "request_id": result.get("request_id"),
            "error": None
        }
    except Exception as e:
        return {"success": False, "channel_id": "", "channel_title": "", "request_id": result.get("request_id"), "error": str(e)}


# ------------------------------
# 搜索频道视频
# ------------------------------
def search_channel_videos(channel_id, published_after=None, max_results=10):
    """
    搜索频道最新视频

    功能：
    - 调用YouTube search接口
    - 按发布时间排序

    参数：
        channel_id: 频道ID
        published_after: ISO 8601时间格式，只返回此时间之后的视频
        max_results: 最大返回数量

    返回：
        dict: {"success": bool, "video_ids": list, "request_id": int, "error": str}
    """
    from datetime import datetime, timedelta

    api_key = get_youtube_api_key()
    if not api_key:
        return {"success": False, "video_ids": [], "request_id": None, "error": "API Key未配置"}

    # 默认搜索最近30天
    if not published_after:
        published_after = (datetime.utcnow() - timedelta(days=30)).isoformat() + "Z"

    params = {
        "key": api_key,
        "channelId": channel_id,
        "order": "date",
        "publishedAfter": published_after,
        "type": "video",
        "maxResults": max_results,
        "part": "id"
    }
    url = build_url(f"{YOUTUBE_API_BASE}/search", params)

    print(f"DEBUG: 搜索频道视频: {channel_id}")

    result = http_request(url)

    if not result["success"]:
        return {"success": False, "video_ids": [], "request_id": result.get("request_id"), "error": result["error"]}

    import json
    try:
        data = json.loads(result["text"])
        video_ids = [item["id"]["videoId"] for item in data.get("items", [])]
        return {"success": True, "video_ids": video_ids, "request_id": result.get("request_id"), "error": None}
    except Exception as e:
        return {"success": False, "video_ids": [], "request_id": result.get("request_id"), "error": str(e)}


# ------------------------------
# 获取视频详情
# ------------------------------
def get_video_details(video_ids):
    """
    获取视频详细信息

    功能：
    - 调用YouTube videos接口
    - 获取snippet（标题、描述等）和statistics（播放量、点赞等）

    参数：
        video_ids: 视频ID列表

    返回：
        dict: {"success": bool, "videos": list, "request_id": int, "error": str}
    """
    api_key = get_youtube_api_key()
    if not api_key:
        return {"success": False, "videos": [], "request_id": None, "error": "API Key未配置"}

    if not video_ids:
        return {"success": True, "videos": [], "request_id": None, "error": None}

    params = {"key": api_key, "id": ",".join(video_ids), "part": "snippet,statistics"}
    url = build_url(f"{YOUTUBE_API_BASE}/videos", params)

    print(f"DEBUG: 获取视频详情: {len(video_ids)} 个视频")

    result = http_request(url)

    if not result["success"]:
        return {"success": False, "videos": [], "request_id": result.get("request_id"), "error": result["error"]}

    import json
    try:
        data = json.loads(result["text"])
        videos = []

        for item in data.get("items", []):
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})

            video = {
                "video_id": item.get("id", ""),
                "title": snippet.get("title", ""),
                "description": snippet.get("description", ""),
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""),
                "view_count": int(stats.get("viewCount", 0) or 0),
                "like_count": int(stats.get("likeCount", 0) or 0),
                "comment_count": int(stats.get("commentCount", 0) or 0),
                "request_id": result.get("request_id")
            }
            videos.append(video)

        return {"success": True, "videos": videos, "request_id": result.get("request_id"), "error": None}
    except Exception as e:
        return {"success": False, "videos": [], "request_id": result.get("request_id"), "error": str(e)}


# ------------------------------
# 获取视频评论
# ------------------------------
def get_video_comments(video_id, max_results=100):
    """
    获取视频评论

    功能：
    - 调用YouTube commentThreads接口
    - 获取热门评论

    参数：
        video_id: 视频ID
        max_results: 最大返回数量

    返回：
        dict: {"success": bool, "comments": list, "error": str}
    """
    api_key = get_youtube_api_key()
    if not api_key:
        return {"success": False, "comments": [], "error": "API Key未配置"}

    params = {
        "key": api_key,
        "videoId": video_id,
        "part": "snippet",
        "maxResults": max_results,
        "order": "relevance"
    }
    url = build_url(f"{YOUTUBE_API_BASE}/commentThreads", params)

    print(f"DEBUG: 获取视频评论: {video_id}")

    result = http_request(url)

    if not result["success"]:
        return {"success": False, "comments": [], "error": result["error"]}

    import json
    try:
        data = json.loads(result["text"])
        comments = []

        for item in data.get("items", []):
            snippet = item.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})

            # 构造统一格式（不包含request_id，通过post_id关联视频）
            comment = {
                "platform": "youtube",
                "post_id": video_id,
                "comment_id": item.get("id", ""),
                "author": snippet.get("authorDisplayName", ""),
                "body": snippet.get("textDisplay", ""),
                "score": snippet.get("likeCount", 0),
                "ups": snippet.get("likeCount", 0),
                "created_utc": snippet.get("publishedAt", ""),
                "subreddit": None,
                "depth": 0,
                "is_submitter": False,
                "permalink": f"https://www.youtube.com/watch?v={video_id}&lc={item.get('id', '')}",
                "link_id": video_id
            }
            comments.append(comment)

        return {"success": True, "comments": comments, "error": None}
    except Exception as e:
        return {"success": False, "comments": [], "error": str(e)}


# ------------------------------
# 转换为social_posts格式
# ------------------------------
def prepare_posts(videos, brand_id="", request_id=None):
    """
    将视频数据转换为social_posts表格式

    参数：
        videos: 视频列表
        brand_id: 品牌标识
        request_id: API请求记录ID

    返回：
        list: 格式化后的帖子列表
    """
    posts = []

    for video in videos:
        post = {
            "post_id": video.get("video_id", ""),
            "platform": "youtube",
            "title": video.get("title", ""),
            "subreddit": None,
            "author": video.get("channel_title", ""),
            "post_body": video.get("description", ""),
            "created_utc": video.get("published_at", ""),
            "score": video.get("view_count", 0),
            "upvote_ratio": None,
            "num_comments": video.get("comment_count", 0),
            "num_crossposts": video.get("like_count", 0),
            "url": f"https://www.youtube.com/watch?v={video.get('video_id', '')}",
            "reddit_domain": brand_id,
            "request_id": request_id
        }
        posts.append(post)

    return posts


# ------------------------------
# 从数据库账号抓取YouTube数据
# ------------------------------
def fetch_youtube_from_accounts(published_after=None, max_results_per_channel=10):
    """
    从数据库配置抓取YouTube数据

    功能：
    - 读取social_accounts表中活跃的YouTube账号
    - 遍历每个频道获取视频

    参数：
        published_after: ISO 8601时间，只抓取此时间之后的视频
        max_results_per_channel: 每个频道最大视频数

    返回：
        list: 所有视频列表
    """
    accounts = get_active_accounts(platform="youtube")

    if not accounts:
        print("WARNING: 未配置活跃的YouTube账号")
        return []

    all_videos = []
    print(f"共有 {len(accounts)} 个活跃YouTube频道，开始抓取...")

    for i, account in enumerate(accounts):
        handle = account.get("handle", "")
        display_name = account.get("display_name", handle)
        brand_id = account.get("brand_id", "")

        print(f"[{i+1}/{len(accounts)}] 处理 {display_name} ({handle})...")

        # 步骤1: 获取channel_id
        channel_result = get_channel_id(handle)
        if not channel_result["success"]:
            print(f"WARNING: 获取channel_id失败: {channel_result['error']}")
            continue

        print(f"channel_id: {channel_result['channel_id']}")

        # 步骤2: 搜索视频
        search_result = search_channel_videos(channel_result["channel_id"], published_after, max_results_per_channel)
        if not search_result["success"]:
            print(f"WARNING: 搜索失败: {search_result['error']}")
            continue

        if not search_result["video_ids"]:
            print("未找到新视频")
            continue

        print(f"找到 {len(search_result['video_ids'])} 个视频")

        # 步骤3: 获取详情
        detail_result = get_video_details(search_result["video_ids"])
        if not detail_result["success"]:
            print(f"WARNING: 获取详情失败: {detail_result['error']}")
            continue

        for video in detail_result["videos"]:
            video["brand_id"] = brand_id

        all_videos.extend(detail_result["videos"])
        print(f"成功获取 {len(detail_result['videos'])} 个视频")

    print(f"抓取完成，共获取 {len(all_videos)} 个视频")
    return all_videos


# ------------------------------
# YouTube同步主函数
# ------------------------------
def sync_youtube(published_after=None, max_results_per_channel=10, fetch_comments=True, max_comments_per_video=100):
    """
    YouTube数据同步完整流程

    执行步骤：
    1. 从数据库获取活跃账号
    2. 通过API获取频道视频
    3. 视频入库
    4. 获取视频评论
    5. 评论入库

    参数：
        published_after: ISO 8601时间，只抓取此时间之后的视频
        max_results_per_channel: 每个频道最大视频数
        fetch_comments: 是否抓取评论
        max_comments_per_video: 每个视频最大评论数

    返回：
        dict: 同步结果
    """
    print("=" * 50)
    print("开始 YouTube 数据同步")
    print("=" * 50)

    result = {
        "success": False,
        "videos_fetched": 0,
        "posts_inserted": 0,
        "comments_fetched": 0,
        "comments_inserted": 0
    }

    try:
        # 步骤1: 抓取视频
        print("=" * 20 + " 步骤1: 抓取频道视频 " + "=" * 20)
        videos = fetch_youtube_from_accounts(published_after, max_results_per_channel)
        result["videos_fetched"] = len(videos)

        if not videos:
            print("WARNING: 未获取到任何视频数据")
            return result

        # 步骤2: 视频入库
        print("=" * 20 + " 步骤2: 视频数据入库 " + "=" * 20)
        # 获取最新视频的request_id
        latest_request_id = videos[-1].get("request_id") if videos else None
        posts = prepare_posts(videos, request_id=latest_request_id)
        inserted, skipped = insert_posts(posts, "youtube")
        result["posts_inserted"] = inserted

        # 步骤3: 抓取评论
        if fetch_comments:
            print("=" * 20 + " 步骤3: 抓取视频评论 " + "=" * 20)
            all_comments = []

            for i, video in enumerate(videos):
                video_id = video.get("video_id", "")
                title = video.get("title", "")[:40]

                print(f"[{i+1}/{len(videos)}] {title}...")

                comment_result = get_video_comments(video_id, max_comments_per_video)
                if comment_result["success"]:
                    all_comments.extend(comment_result["comments"])
                    print(f"获取 {len(comment_result['comments'])} 条评论")
                else:
                    print(f"WARNING: 失败: {comment_result['error']}")

            result["comments_fetched"] = len(all_comments)

            # 步骤4: 评论入库
            if all_comments:
                print("=" * 20 + " 步骤4: 评论数据入库 " + "=" * 20)
                inserted_comments, _ = insert_comments(all_comments)
                result["comments_inserted"] = inserted_comments

        result["success"] = True
        print(f"YouTube同步完成: 视频 {result['posts_inserted']} 条, 评论 {result['comments_inserted']} 条")

    except Exception as e:
        print(f"ERROR: YouTube同步失败: {e}")

    return result