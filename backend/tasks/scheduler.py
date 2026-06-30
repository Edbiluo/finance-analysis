"""
APScheduler 调度器配置模块

提供异步调度器的初始化、启动和关闭功能，适配 FastAPI 异步框架。
"""

from __future__ import annotations

import os
from typing import Optional

from apscheduler.executors.pool import ProcessPoolExecutor, ThreadPoolExecutor
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger
from pytz import timezone

# 时区配置：使用中国标准时间
TIMEZONE = timezone("Asia/Shanghai")

# 作业存储配置
job_stores: dict[str, MemoryJobStore] = {
    "default": MemoryJobStore(),
}

# 可选：使用 SQLAlchemy 持久化作业存储
_sqlalchemy_url: Optional[str] = os.getenv("SCHEDULER_DB_URL")
if _sqlalchemy_url:
    try:
        from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

        job_stores["persistent"] = SQLAlchemyJobStore(url=_sqlalchemy_url)
        logger.info("已启用 SQLAlchemy 持久化作业存储")
    except ImportError:
        logger.warning("未安装 SQLAlchemy，跳过持久化作业存储配置")

# 执行器配置
executors: dict[str, ThreadPoolExecutor | ProcessPoolExecutor] = {
    # 默认线程池，适用于 I/O 密集型任务（如数据抓取）
    "default": ThreadPoolExecutor(max_workers=10),
    # 进程池，适用于 CPU 密集型任务（如大批量数据计算）
    "processpool": ProcessPoolExecutor(max_workers=3),
}

# 作业默认配置
job_defaults: dict = {
    # 合并错过的执行：如果多次触发被错过，只执行一次
    "coalesce": True,
    # 同一作业最大并发实例数
    "max_instances": 1,
    # 错过触发的容忍时间（秒）：超过此时间的错过触发将被丢弃
    "misfire_grace_time": 60,
}

# 全局调度器实例
scheduler: AsyncIOScheduler = AsyncIOScheduler(
    jobstores=job_stores,
    executors=executors,
    job_defaults=job_defaults,
    timezone=TIMEZONE,
)


def start_scheduler() -> None:
    """
    启动调度器

    在 FastAPI 应用启动时调用（lifespan 或 startup event）。
    如果调度器已在运行则跳过。
    """
    if scheduler.running:
        logger.warning("调度器已在运行中，跳过重复启动")
        return

    scheduler.start()
    logger.info("APScheduler 调度器已启动 | 时区: Asia/Shanghai")
    logger.info(
        f"执行器配置: 线程池(max_workers=10), 进程池(max_workers=3)"
    )

    # 打印已注册的作业列表
    jobs = scheduler.get_jobs()
    if jobs:
        logger.info(f"已注册 {len(jobs)} 个调度作业:")
        for job in jobs:
            logger.info(f"  - {job.id}: {job.name} | 触发器: {job.trigger}")
    else:
        logger.info("当前无已注册的调度作业")


def shutdown_scheduler(wait: bool = True) -> None:
    """
    优雅关闭调度器

    在 FastAPI 应用关闭时调用。

    Args:
        wait: 是否等待正在执行的作业完成。默认 True，确保数据完整性。
    """
    if not scheduler.running:
        logger.warning("调度器未在运行，跳过关闭操作")
        return

    logger.info(f"正在关闭调度器 (wait={wait})...")
    scheduler.shutdown(wait=wait)
    logger.info("APScheduler 调度器已安全关闭")
