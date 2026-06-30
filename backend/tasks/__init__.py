"""
tasks 包 - 量化交易系统定时任务模块

提供 APScheduler 调度器配置和所有作业定义的统一导出。

使用示例（在 FastAPI 应用中）：

    from contextlib import asynccontextmanager
    from fastapi import FastAPI
    from backend.tasks import register_all_jobs, start_scheduler, shutdown_scheduler

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        register_all_jobs()
        start_scheduler()
        yield
        shutdown_scheduler()

    app = FastAPI(lifespan=lifespan)
"""

from __future__ import annotations

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger

from .jobs import (
    is_trading_day,
    is_trading_hours,
    job_intraday_signal_scan,
    job_post_market_block_trade,
    job_post_market_collection,
    job_post_market_dragon_tiger,
    job_pre_market_data_update,
    job_weekly_full_update,
)
from .scheduler import (
    TIMEZONE,
    scheduler,
    shutdown_scheduler,
    start_scheduler,
)


def register_all_jobs() -> None:
    """
    注册所有调度作业

    将全部定时任务添加到调度器中，包含正确的触发器配置。
    应在 start_scheduler() 之前调用。
    """
    # ---- 盘前作业：工作日 8:30 ----
    scheduler.add_job(
        job_pre_market_data_update,
        trigger=CronTrigger(
            day_of_week="mon-fri",
            hour=8,
            minute=30,
            timezone=TIMEZONE,
        ),
        id="pre_market_data_update",
        name="盘前数据更新",
        replace_existing=True,
    )
    logger.info("已注册作业: 盘前数据更新 (工作日 08:30)")

    # ---- 盘中作业：工作日交易时段每 30 秒 ----
    # 上午时段 9:30-11:30
    scheduler.add_job(
        job_intraday_signal_scan,
        trigger=IntervalTrigger(
            seconds=30,
            start_date="2024-01-01 09:30:00",
            end_date="2099-12-31 11:30:00",
            timezone=TIMEZONE,
        ),
        id="intraday_signal_scan_morning",
        name="盘中信号扫描(上午)",
        replace_existing=True,
    )
    # 下午时段 13:00-15:00
    scheduler.add_job(
        job_intraday_signal_scan,
        trigger=IntervalTrigger(
            seconds=30,
            start_date="2024-01-01 13:00:00",
            end_date="2099-12-31 15:00:00",
            timezone=TIMEZONE,
        ),
        id="intraday_signal_scan_afternoon",
        name="盘中信号扫描(下午)",
        replace_existing=True,
    )
    logger.info("已注册作业: 盘中信号扫描 (交易时段每30秒)")

    # ---- 盘后作业：工作日 15:30 ----
    scheduler.add_job(
        job_post_market_collection,
        trigger=CronTrigger(
            day_of_week="mon-fri",
            hour=15,
            minute=30,
            timezone=TIMEZONE,
        ),
        id="post_market_collection",
        name="盘后数据采集",
        replace_existing=True,
    )

    scheduler.add_job(
        job_post_market_dragon_tiger,
        trigger=CronTrigger(
            day_of_week="mon-fri",
            hour=15,
            minute=30,
            timezone=TIMEZONE,
        ),
        id="post_market_dragon_tiger",
        name="盘后龙虎榜采集",
        replace_existing=True,
    )

    scheduler.add_job(
        job_post_market_block_trade,
        trigger=CronTrigger(
            day_of_week="mon-fri",
            hour=15,
            minute=30,
            timezone=TIMEZONE,
        ),
        id="post_market_block_trade",
        name="盘后大宗交易采集",
        replace_existing=True,
    )
    logger.info("已注册作业: 盘后数据采集 (工作日 15:30, 共3个)")

    # ---- 周末作业：周六 10:00 ----
    scheduler.add_job(
        job_weekly_full_update,
        trigger=CronTrigger(
            day_of_week="sat",
            hour=10,
            minute=0,
            timezone=TIMEZONE,
        ),
        id="weekly_full_update",
        name="周末全量更新",
        replace_existing=True,
    )
    logger.info("已注册作业: 周末全量更新 (周六 10:00)")


__all__: list[str] = [
    # 调度器
    "scheduler",
    "start_scheduler",
    "shutdown_scheduler",
    # 注册入口
    "register_all_jobs",
    # 作业函数
    "job_pre_market_data_update",
    "job_intraday_signal_scan",
    "job_post_market_collection",
    "job_post_market_dragon_tiger",
    "job_post_market_block_trade",
    "job_weekly_full_update",
    # 辅助函数
    "is_trading_day",
    "is_trading_hours",
]
