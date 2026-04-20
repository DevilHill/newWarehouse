"""
统一数据同步管理器

功能：
- 提供统一的数据同步入口
- 支持单平台同步和多平台同步
- 统一的日志输出和结果汇总

使用方式：
    # 同步指定平台
    python sync_manager.py twitter
    python sync_manager.py reddit
    python sync_manager.py youtube

    # 同步所有平台
    python sync_manager.py

代码调用：
    from sync_manager import sync_platform, sync_all

    # 同步指定平台
    result = sync_platform("youtube")

    # 同步所有平台
    results = sync_all()
"""
import sys
from platforms import sync_twitter, sync_reddit, sync_youtube

# 支持的平台映射
PLATFORMS = {
    "twitter": sync_twitter,
    "reddit": sync_reddit,
    "youtube": sync_youtube
}


# ------------------------------
# 同步指定平台
# ------------------------------
def sync_platform(platform, **kwargs):
    """
    同步指定平台数据

    功能：
    - 调用对应平台的同步函数
    - 记录同步过程日志

    参数：
        platform: 平台名称（twitter/reddit/youtube）
        **kwargs: 传递给平台同步函数的参数
            - reddit: subreddit, limit, fetch_comments, score_threshold
            - youtube: published_after, max_results_per_channel, fetch_comments

    返回：
        dict: 同步结果
    """
    platform = platform.lower()

    # 检查平台是否支持
    if platform not in PLATFORMS:
        print(f"ERROR: 不支持的平台: {platform}")
        print(f"支持的平台: {list(PLATFORMS.keys())}")
        return {"success": False, "error": "不支持的平台"}

    print("=" * 50)
    print(f"开始同步: {platform.upper()}")
    print("=" * 50)

    # 调用平台同步函数
    sync_func = PLATFORMS[platform]
    return sync_func(**kwargs)


# ------------------------------
# 同步所有平台
# ------------------------------
def sync_all():
    """
    同步所有平台数据

    功能：
    - 依次调用各平台同步函数
    - 汇总所有平台的同步结果

    返回：
        dict: 各平台同步结果，键为平台名，值为结果字典
    """
    print("=" * 60)
    print("开始全平台数据同步")
    print("=" * 60)

    results = {}

    # 依次同步各平台
    for platform in PLATFORMS:
        results[platform] = sync_platform(platform)

    # 输出汇总
    print("=" * 50)
    print("同步汇总:")
    print("=" * 50)

    for platform, result in results.items():
        status = "成功" if result.get("success") else "失败"
        posts = result.get("posts_inserted", 0)
        comments = result.get("comments_inserted", 0)
        print(f"  {platform.upper()}: {status} - 帖子 {posts} 条, 评论 {comments} 条")

    return results


# ------------------------------
# 主入口
# ------------------------------
if __name__ == "__main__":
    # 命令行参数解析
    if len(sys.argv) > 1:
        # 同步指定平台
        platform = sys.argv[1]
        sync_platform(platform)
    else:
        # 同步所有平台
        sync_all()