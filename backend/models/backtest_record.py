"""Backtest record model."""
from datetime import date
from sqlalchemy import String, Date, Float, Integer, Text, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import BaseModel


class BacktestRecord(BaseModel):
    """回测记录表"""

    __tablename__ = "backtest_record"

    strategy_name: Mapped[str] = mapped_column(String(50), nullable=False, comment="策略名称")
    strategy_version: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="策略版本")
    start_date: Mapped[date] = mapped_column(Date, nullable=False, comment="回测起始日期")
    end_date: Mapped[date] = mapped_column(Date, nullable=False, comment="回测结束日期")

    # 策略参数
    params: Mapped[dict | None] = mapped_column(JSON, nullable=True, comment="策略参数(JSON)")
    stock_pool: Mapped[str | None] = mapped_column(Text, nullable=True, comment="股票池描述")

    # 收益指标
    initial_capital: Mapped[float] = mapped_column(Float, default=1000000, comment="初始资金")
    final_capital: Mapped[float | None] = mapped_column(Float, nullable=True, comment="最终资金")
    total_return: Mapped[float | None] = mapped_column(Float, nullable=True, comment="总收益率(%)")
    annual_return: Mapped[float | None] = mapped_column(Float, nullable=True, comment="年化收益率(%)")
    benchmark_return: Mapped[float | None] = mapped_column(Float, nullable=True, comment="基准收益率(%)")
    excess_return: Mapped[float | None] = mapped_column(Float, nullable=True, comment="超额收益率(%)")

    # 风险指标
    max_drawdown: Mapped[float | None] = mapped_column(Float, nullable=True, comment="最大回撤(%)")
    sharpe_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, comment="夏普比率")
    calmar_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Calmar比率")
    sortino_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Sortino比率")
    volatility: Mapped[float | None] = mapped_column(Float, nullable=True, comment="年化波动率(%)")

    # 交易统计
    total_trades: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="总交易次数")
    win_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="盈利次数")
    loss_count: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="亏损次数")
    win_rate: Mapped[float | None] = mapped_column(Float, nullable=True, comment="胜率(%)")
    profit_loss_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, comment="盈亏比")
    avg_hold_days: Mapped[float | None] = mapped_column(Float, nullable=True, comment="平均持仓天数")

    # 评估结果
    total_eval_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="综合评分(0-100)")
    verdict: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="评判结论")
    warnings: Mapped[list | None] = mapped_column(JSON, nullable=True, comment="警告信息列表")

    __table_args__ = (
        Index("idx_backtest_record_strategy_name", "strategy_name"),
        Index("idx_backtest_record_start_date", "start_date"),
        Index("idx_backtest_record_annual_return", "annual_return"),
    )
