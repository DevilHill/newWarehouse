"""
测试运行器
"""
from sync_manager import sync_platform, sync_all


if __name__ == "__main__":
    # 同步指定平台
    # sync_platform("youtube")
    # sync_platform("reddit")
    # sync_platform("twitter")

    # 同步所有平台
    sync_all()