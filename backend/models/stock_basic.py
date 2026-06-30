"""Stock basic information model."""
from datetime import date
from sqlalchemy import String, Date, Float, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class StockBasic(BaseModel):
    """个股基础信息表"""

    __tablename__ = "stock_basic"

    ts_code: Mapped[str] = mapped_column(String(10), nullable=False, comment="股票代码(含交易所后缀,如000001.SZ)")
    symbol: Mapped[str] = mapped_column(String(6), nullable=False, comment="股票代码(纯数字)")
    name: Mapped[str] = mapped_column(String(20), nullable=False, comment="股票名称")
    area: Mapped[str] = mapped_column(String(10), nullable=True, comment="地区")
    industry: Mapped[str] = mapped_column(String(20), nullable=True, comment="所属行业")
    market: Mapped[str] = mapped_column(String(10), nullable=True, comment="市场类型(主板/创业板/科创板)")
    list_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="上市日期")
    delist_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="退市日期")
    is_hs: Mapped[str | None] = mapped_column(String(2), nullable=True, comment="是否沪深港通(H/S/N)")
    total_share: Mapped[float | None] = mapped_column(Float, nullable=True, comment="总股本(万股)")
    float_share: Mapped[float | None] = mapped_column(Float, nullable=True, comment="流通股本(万股)")
    status: Mapped[str] = mapped_column(String(2), default="L", comment="状态(L上市/D退市/P暂停)")

    __table_args__ = (
        Index("idx_stock_basic_ts_code", "ts_code", unique=True),
        Index("idx_stock_basic_symbol", "symbol"),
        Index("idx_stock_basic_industry", "industry"),
        Index("idx_stock_basic_market", "market"),
    )
