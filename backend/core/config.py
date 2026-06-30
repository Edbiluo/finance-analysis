"""
应用配置 - 读取.env环境变量
"""
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """应用配置类"""
    # 项目基本信息
    APP_NAME: str = "A股量化盯盘交易系统"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # 数据库
    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'data' / 'finance.db'}"

    # 数据源
    DATA_SOURCE: str = "akshare"  # akshare 或 tushare
    TUSHARE_TOKEN: Optional[str] = None

    # 交易配置
    BROKER_TYPE: str = "easytrader"  # easytrader
    BROKER_CLIENT: str = "ths"  # ths(同花顺) / eastmoney(东方财富)
    BROKER_ACCOUNT: Optional[str] = None
    BROKER_PASSWORD: Optional[str] = None

    # 风控参数
    MAX_SINGLE_POSITION: float = 0.25  # 单票最大仓位25%
    MAX_DAILY_LOSS: float = 0.03  # 单日最大亏损3%
    MAX_TRADE_PER_DAY: int = 3  # 每日最多买入3只
    STOP_LOSS_PERCENT: float = 0.07  # 固定止损7%
    INITIAL_POSITION: float = 0.10  # 初始建仓10%

    # 盯盘配置
    MONITOR_INTERVAL: int = 10  # 盯盘轮询间隔(秒)
    TRADE_START_TIME: str = "09:30"
    TRADE_END_TIME: str = "15:00"
    LUNCH_START: str = "11:30"
    LUNCH_END: str = "13:00"

    # 通知配置
    NOTIFY_TYPE: str = "console"  # console / wechat / dingtalk
    WECHAT_WEBHOOK: Optional[str] = None
    DINGTALK_WEBHOOK: Optional[str] = None

    # 日志
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = str(BASE_DIR / "logs")

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    class Config:
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"


settings = Settings()
