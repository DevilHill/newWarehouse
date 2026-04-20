"""
平台数据抓取模块
"""
from .twitter_fetcher import sync_twitter
from .reddit_fetcher import sync_reddit
from .youtube_fetcher import sync_youtube

__all__ = ['sync_twitter', 'sync_reddit', 'sync_youtube']