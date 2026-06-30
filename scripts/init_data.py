#!/usr/bin/env python
"""
数据初始化脚本 - 首次部署时运行
"""
import sys
import argparse
from loguru import logger


def init_database():
    """初始化数据库表结构"""
    from backend.core.database import init_db
    init_db()
    logger.info("数据库初始化完成")


def fetch_stock_list():
    """拉取全市场股票列表"""
    from backend.services.data_feed.data_updater import DataUpdater
    updater = DataUpdater()
    count = updater.update_stock_list()
    logger.info(f"股票列表更新完成: {count} 只")


def fetch_daily_history(days: int = 365):
    """拉取近N天历史行情"""
    from datetime import date, timedelta
    from backend.services.data_feed.data_updater import DataUpdater
    start = (date.today() - timedelta(days=days)).strftime("%Y%m%d")
    updater = DataUpdater()
    count = updater.update_daily_quotes(start_date=start)
    logger.info(f"历史行情更新完成: {count} 条记录")


def full_init(days: int = 365):
    """完整初始化流程"""
    logger.info("=== 开始完整初始化 ===")
    init_database()
    fetch_stock_list()
    fetch_daily_history(days)
    logger.info("=== 初始化完成 ===")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="数据初始化脚本")
    parser.add_argument("--db", action="store_true", help="仅初始化数据库")
    parser.add_argument("--stocks", action="store_true", help="仅更新股票列表")
    parser.add_argument("--history", type=int, default=365, help="拉取最近N天历史数据")
    parser.add_argument("--all", action="store_true", help="完整初始化")
    args = parser.parse_args()

    if args.db:
        init_database()
    elif args.stocks:
        fetch_stock_list()
    elif args.history:
        fetch_daily_history(args.history)
    elif args.all:
        full_init(args.history)
    else:
        full_init()
