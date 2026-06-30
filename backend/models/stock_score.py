"""Stock scoring model for multi-factor ranking."""
from datetime import date
from sqlalchemy import String, Date, Float, Integer, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class StockScore(BaseModel):
    """选股因子打分表 - 多因子综合评分"""

    __tablename__ = "stock_score"

    ts_code: Mapped[str] = mapped_column(String(10), nullable=False, comment="股票代码")
    score_date: Mapped[date] = mapped_column(Date, nullable=False, comment="评分日期")

    # 基本面分数(满分40)
    fundamental_score: Mapped[float] = mapped_column(Float, default=0, comment="基本面总分(0-40)")
    roe_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="ROE得分(0-10)")
    profit_growth_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="净利润增速得分(0-8)")
    revenue_growth_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="营收增速得分(0-6)")
    gross_margin_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="毛利率得分(0-5)")
    debt_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="负债率得分(0-4)")
    cashflow_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="现金流得分(0-4)")
    pe_percentile_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="PE分位得分(0-3)")

    # 技术面分数(满分30)
    technical_score: Mapped[float] = mapped_column(Float, default=0, comment="技术面总分(0-30)")
    ma_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="均线排列得分(0-8)")
    macd_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="MACD得分(0-6)")
    volume_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="量价配合得分(0-6)")
    rsi_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="RSI得分(0-4)")
    breakout_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="突破形态得分(0-4)")
    boll_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="布林带得分(0-2)")

    # 情绪面分数(满分30)
    sentiment_score: Mapped[float] = mapped_column(Float, default=0, comment="情绪面总分(0-30)")
    main_flow_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="主力资金得分(0-8)")
    north_fund_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="北向资金得分(0-6)")
    dragon_tiger_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="龙虎榜得分(0-5)")
    margin_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="融资余额得分(0-4)")
    block_trade_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="大宗交易得分(0-3)")
    chip_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="筹码集中度得分(0-4)")

    # 综合
    total_score: Mapped[float] = mapped_column(Float, default=0, comment="总分(0-100)")
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="排名")
    rank_level: Mapped[str | None] = mapped_column(String(10), nullable=True, comment="推荐等级(强烈推荐/推荐/观望/回避)")

    __table_args__ = (
        Index("idx_stock_score_ts_code", "ts_code"),
        Index("idx_stock_score_score_date", "score_date"),
        Index("idx_stock_score_ts_code_score_date", "ts_code", "score_date", unique=True),
        Index("idx_stock_score_total_score", "total_score"),
        Index("idx_stock_score_rank", "rank"),
    )
