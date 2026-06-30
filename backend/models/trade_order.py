"""Trade order model."""
from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, Text, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class TradeOrder(BaseModel):
    """交易订单记录表"""

    __tablename__ = "trade_order"

    ts_code: Mapped[str] = mapped_column(String(10), nullable=False, comment="股票代码")
    name: Mapped[str] = mapped_column(String(20), nullable=False, comment="股票名称")
    direction: Mapped[str] = mapped_column(String(4), nullable=False, comment="交易方向(buy/sell)")
    order_type: Mapped[str] = mapped_column(String(10), default="limit", comment="订单类型(limit/market)")

    # 价格与数量
    order_price: Mapped[float] = mapped_column(Float, nullable=False, comment="委托价格")
    filled_price: Mapped[float | None] = mapped_column(Float, nullable=True, comment="成交价格")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, comment="委托数量(股)")
    filled_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="成交数量(股)")
    amount: Mapped[float | None] = mapped_column(Float, nullable=True, comment="成交金额")
    commission: Mapped[float | None] = mapped_column(Float, nullable=True, comment="手续费")

    # 订单状态
    status: Mapped[str] = mapped_column(String(10), default="pending", comment="状态(pending/submitted/filled/partial/cancelled/failed)")
    order_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="委托时间")
    filled_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="成交时间")

    # 策略与风控
    strategy_name: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="策略名称")
    signal_source: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="信号来源(选股/止损/止盈/手动)")
    risk_check_result: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="风控检查结果(JSON)")
    risk_passed: Mapped[bool] = mapped_column(default=True, comment="是否通过风控")

    # 备注
    remark: Mapped[str | None] = mapped_column(Text, nullable=True, comment="备注")
    broker_order_id: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="券商订单号")

    __table_args__ = (
        Index("idx_trade_order_ts_code", "ts_code"),
        Index("idx_trade_order_direction", "direction"),
        Index("idx_trade_order_status", "status"),
        Index("idx_trade_order_order_time", "order_time"),
        Index("idx_trade_order_strategy_name", "strategy_name"),
    )
