"""Watchlist model for stock monitoring."""
from sqlalchemy import String, Float, Text, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class Watchlist(BaseModel):
    """自选盯盘股票表"""

    __tablename__ = "watchlist"

    ts_code: Mapped[str] = mapped_column(String(10), nullable=False, comment="股票代码")
    name: Mapped[str] = mapped_column(String(20), nullable=False, comment="股票名称")
    status: Mapped[str] = mapped_column(String(10), default="active", comment="监控状态(active/paused/triggered/expired)")

    # 监控条件
    monitor_conditions: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="监控条件(JSON)")
    # 示例: {"type": "price_break", "target_price": 15.5, "direction": "up"}
    # 示例: {"type": "volume_surge", "vol_ratio_threshold": 2.0}
    # 示例: {"type": "ma_cross", "fast_ma": 5, "slow_ma": 20, "direction": "golden"}

    # 触发记录
    trigger_count: Mapped[int] = mapped_column(default=0, comment="触发次数")
    last_trigger_msg: Mapped[str | None] = mapped_column(Text, nullable=True, comment="最近触发信息")

    # 买入参考
    target_price: Mapped[float | None] = mapped_column(Float, nullable=True, comment="目标买入价")
    stop_loss_price: Mapped[float | None] = mapped_column(Float, nullable=True, comment="止损价")
    position_pct: Mapped[float | None] = mapped_column(Float, nullable=True, comment="计划仓位比例(%)")
    reason: Mapped[str | None] = mapped_column(Text, nullable=True, comment="入选理由")
    tags: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="标签(逗号分隔)")

    __table_args__ = (
        Index("idx_watchlist_ts_code", "ts_code"),
        Index("idx_watchlist_status", "status"),
    )
