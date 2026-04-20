"""
配置读取模块
"""
import json
import os


# 获取项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET_FILE = os.path.join(PROJECT_ROOT, "asset.json")


# ------------------------------
# 加载配置文件
# ------------------------------
def load_config():
    """
    加载 asset.json 配置文件

    Returns:
        dict: 配置内容
    """
    if not os.path.exists(ASSET_FILE):
        print(f"配置文件不存在: {ASSET_FILE}")
        return {}

    with open(ASSET_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


# ------------------------------
# 获取 YouTube API Key
# ------------------------------
def get_youtube_api_key():
    """
    获取 YouTube API Key

    Returns:
        str: API Key，如果不存在返回空字符串
    """
    config = load_config()
    return config.get("youtube_api_key", "")


# ------------------------------
# 获取指定配置项
# ------------------------------
def get_config(key, default=None):
    """
    获取指定配置项

    Args:
        key: 配置键名
        default: 默认值

    Returns:
        配置值，如果不存在返回默认值
    """
    config = load_config()
    return config.get(key, default)