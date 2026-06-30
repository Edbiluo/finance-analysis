"""Financial data model for fundamental analysis."""
from datetime import date
from sqlalchemy import String, Date, Float, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class FinancialData(BaseModel):
    """财务数据表 - 关键财务指标"""

    __tablename__ = "financial_data"

    ts_code: Mapped[str] = mapped_column(String(10), nullable=False, comment="股票代码")
    report_date: Mapped[date] = mapped_column(Date, nullable=False, comment="报告期(如2024-03-31)")
    report_type: Mapped[str] = mapped_column(String(10), nullable=False, comment="报告类型(Q1/Q2/Q3/annual)")

    # 盈利指标
    roe: Mapped[float | None] = mapped_column(Float, nullable=True, comment="ROE(%)")
    roe_deducted: Mapped[float | None] = mapped_column(Float, nullable=True, comment="扣非ROE(%)")
    net_profit: Mapped[float | None] = mapped_column(Float, nullable=True, comment="净利润(元)")
    net_profit_deducted: Mapped[float | None] = mapped_column(Float, nullable=True, comment="扣非净利润(元)")
    net_profit_yoy: Mapped[float | None] = mapped_column(Float, nullable=True, comment="净利润同比增速(%)")
    revenue: Mapped[float | None] = mapped_column(Float, nullable=True, comment="营业收入(元)")
    revenue_yoy: Mapped[float | None] = mapped_column(Float, nullable=True, comment="营收同比增速(%)")
    gross_margin: Mapped[float | None] = mapped_column(Float, nullable=True, comment="毛利率(%)")
    net_margin: Mapped[float | None] = mapped_column(Float, nullable=True, comment="净利率(%)")

    # 资产负债指标
    debt_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, comment="资产负债率(%)")
    total_assets: Mapped[float | None] = mapped_column(Float, nullable=True, comment="总资产(元)")
    total_liabilities: Mapped[float | None] = mapped_column(Float, nullable=True, comment="总负债(元)")
    net_equity: Mapped[float | None] = mapped_column(Float, nullable=True, comment="归母净资产(元)")
    goodwill: Mapped[float | None] = mapped_column(Float, nullable=True, comment="商誉(元)")

    # 现金流指标
    operating_cf: Mapped[float | None] = mapped_column(Float, nullable=True, comment="经营活动现金流净额(元)")
    free_cf: Mapped[float | None] = mapped_column(Float, nullable=True, comment="自由现金流(元)")
    cf_to_profit: Mapped[float | None] = mapped_column(Float, nullable=True, comment="经营现金流/净利润")

    # 估值相关
    pe_ttm: Mapped[float | None] = mapped_column(Float, nullable=True, comment="PE(TTM)")
    pb: Mapped[float | None] = mapped_column(Float, nullable=True, comment="PB")
    ps_ttm: Mapped[float | None] = mapped_column(Float, nullable=True, comment="PS(TTM)")
    total_mv: Mapped[float | None] = mapped_column(Float, nullable=True, comment="总市值(元)")
    float_mv: Mapped[float | None] = mapped_column(Float, nullable=True, comment="流通市值(元)")

    # 其他重要指标
    accounts_receivable: Mapped[float | None] = mapped_column(Float, nullable=True, comment="应收账款(元)")
    inventory: Mapped[float | None] = mapped_column(Float, nullable=True, comment="存货(元)")
    cash_and_equivalents: Mapped[float | None] = mapped_column(Float, nullable=True, comment="货币资金(元)")
    short_term_debt: Mapped[float | None] = mapped_column(Float, nullable=True, comment="短期负债(元)")

    __table_args__ = (
        Index("idx_financial_data_ts_code", "ts_code"),
        Index("idx_financial_data_report_date", "report_date"),
        Index("idx_financial_data_ts_code_report_date", "ts_code", "report_date", unique=True),
    )
