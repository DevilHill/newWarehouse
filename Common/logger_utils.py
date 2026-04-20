"""
通用日志工具模块

功能：
- 统一的日志格式
- 控制台输出
- 文件记录（可选）

使用方式：
    from Common.logger_utils import get_logger, step, info, error

    log = get_logger("my_module")
    log.info("普通信息")
    step("步骤名称")
"""
import logging
import sys
from datetime import datetime


# 日志格式
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


# ------------------------------
# 获取日志记录器
# ------------------------------
def get_logger(name="sync", level=logging.INFO):
    """
    获取日志记录器

    参数：
        name: 日志记录器名称
        level: 日志级别

    返回：
        logging.Logger: 日志记录器
    """
    logger = logging.getLogger(name)

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    logger.setLevel(level)

    # 控制台输出
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
    logger.addHandler(console_handler)

    return logger


# 创建默认日志记录器
_default_logger = get_logger("sync")


# ------------------------------
# 便捷方法
# ------------------------------
def info(message):
    """记录信息日志"""
    _default_logger.info(message)


def warning(message):
    """记录警告日志"""
    _default_logger.warning(message)


def error(message):
    """记录错误日志"""
    _default_logger.error(message)


def debug(message):
    """记录调试日志"""
    _default_logger.debug(message)


def step(step_name):
    """
    记录步骤日志

    参数：
        step_name: 步骤名称
    """
    _default_logger.info(f"{'='*20} {step_name} {'='*20}")


def progress(current, total, prefix="进度"):
    """
    记录进度日志

    参数：
        current: 当前进度
        total: 总数
        prefix: 前缀文本
    """
    _default_logger.info(f"{prefix}: {current}/{total} ({current*100//total if total > 0 else 0}%)")


def summary(results):
    """
    记录汇总日志

    参数：
        results: 结果字典
    """
    _default_logger.info("=" * 50)
    _default_logger.info("同步汇总:")
    _default_logger.info("=" * 50)

    for platform, result in results.items():
        status = "成功" if result.get("success") else "失败"
        posts = result.get("posts_inserted", 0)
        comments = result.get("comments_inserted", 0)
        _default_logger.info(f"  {platform.upper()}: {status} - 帖子 {posts} 条, 评论 {comments} 条")