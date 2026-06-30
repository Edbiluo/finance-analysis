"""Stock daily market data model."""
from datetime import date
from sqlalchemy import String, Date, Float, BigInteger, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class StockDaily(BaseModel):
    """日线行情表 - OHLCV + 常用技术指标预计算"""

    __tablename__ = "stock_daily"

    ts_code: Mapped[str] = mapped_column(String(10), nullable=False, comment="股票代码")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, comment="交易日期")
    open: Mapped[float] = mapped_column(Float, nullable=False, comment="开盘价")
    high: Mapped[float] = mapped_column(Float, nullable=False, comment="最高价")
    low: Mapped[float] = mapped_column(Float, nullable=False, comment="最低价")
    close: Mapped[float] = mapped_column(Float, nullable=False, comment="收盘价")
    pre_close: Mapped[float | None] = mapped_column(Float, nullable=True, comment="昨收价")
    change: Mapped[float | None] = mapped_column(Float, nullable=True, comment="涨跌额")
    pct_chg: Mapped[float | None] = mapped_column(Float, nullable=True, comment="涨跌幅(%)")
    vol: Mapped[float | None] = mapped_column(Float, nullable=True, comment="成交量(手)")
    amount: Mapped[float | None] = mapped_column(Float, nullable=True, comment="成交额(千元)")
    turnover_rate: Mapped[float | None] = mapped_column(Float, nullable=True, comment="换手率(%)")

    # 预计算技术指标
    ma5: Mapped[float | None] = mapped_column(Float, nullable=True, comment="5日均线")
    ma10: Mapped[float | None] = mapped_column(Float, nullable=True, comment="10日均线")
    ma20: Mapped[float | None] = mapped_column(Float, nullable=True, comment="20日均线")
    ma60: Mapped[float | None] = mapped_column(Float, nullable=True, comment="60日均线")
    vol_ma5: Mapped[float | None] = mapped_column(Float, nullable=True, comment="5日均量")
    vol_ma20: Mapped[float | None] = mapped_column(Float, nullable=True, comment="20日均量")
    macd_dif: Mapped[float | None] = mapped_column(Float, nullable=True, comment="MACD DIF")
    macd_dea: Mapped[float | None] = mapped_column(Float, nullable=True, comment="MACD DEA")
    macd_hist: Mapped[float | None] = mapped_column(Float, nullable=True, comment="MACD柱状")
    rsi_14: Mapped[float | None] = mapped_column(Float, nullable=True, comment="RSI(14)")
    boll_upper: Mapped[float | None] = mapped_column(Float, nullable=True, comment="布林带上轨")
    boll_mid: Mapped[float | None] = mapped_column(Float, nullable=True, comment="布林带中轨")
    boll_lower: Mapped[float | None] = mapped_column(Float, nullable=True, comment="布林带下轨")

    __table_args__ = (
        Index("idx_stock_daily_ts_code", "ts_code"),
        Index("idx_stock_daily_trade_date", "trade_date"),
        Index("idx_stock_daily_ts_code_trade_date", "ts_code", "trade_date", unique=True),
    )
