"""
日志配置 - 使用Loguru
"""
import sys
from pathlib import Path
from loguru import logger

from backend.core.config import settings


def setup_logger():
    """配置全局日志"""
    log_dir = Path(settings.LOG_DIR)
    log_dir.mkdir(parents=True, exist_ok=True)

    # 移除默认handler
    logger.remove()

    # 控制台输出
    logger.add(
        sys.stdout,
        level=settings.LOG_LEVEL,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "<level>{message}</level>",
        colorize=True,
    )

    # 通用日志文件（按日轮转）
    logger.add(
        str(log_dir / "app_{time:YYYY-MM-DD}.log"),
        level="INFO",
        rotation="00:00",
        retention="30 days",
        compression="zip",
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
    )

    # 错误日志单独记录
    logger.add(
        str(log_dir / "error_{time:YYYY-MM-DD}.log"),
        level="ERROR",
        rotation="00:00",
        retention="60 days",
        compression="zip",
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
    )

    # 交易日志（最重要，单独保存）
    logger.add(
        str(log_dir / "trade_{time:YYYY-MM-DD}.log"),
        level="INFO",
        rotation="00:00",
        retention="365 days",  # 交易记录保留1年
        compression="zip",
        encoding="utf-8",
        filter=lambda record: "trade" in record["extra"].get("module", ""),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
    )

    return logger


# 初始化日志
setup_logger()

# 导出模块级别logger供业务使用
trade_logger = logger.bind(module="trade")
