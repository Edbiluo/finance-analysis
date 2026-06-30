"""
数据源服务包

提供量化交易系统的数据获取、更新和管理功能。
支持多种数据源接入，当前主要使用 AKShare 作为数据提供商。
"""

from backend.services.data_feed.base import DataFeedBase
from backend.services.data_feed.akshare_feed import AKShareFeed
from backend.services.data_feed.data_updater import DataUpdater

__all__ = [
    "DataFeedBase",
    "AKShareFeed",
    "DataUpdater",
]
