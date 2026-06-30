"""
市场情绪记录表
"""
from sqlalchemy import Column, Integer, Float, String, Date, DateTime, Index
from sqlalchemy.sql import func

from backend.models.base import Base


class MarketSentiment(Base):
    """市场情绪记录表 - 记录每日市场情绪指标"""
    __tablename__ = "market_sentiment"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trade_date = Column(Date, nullable=False, comment="交易日期")

    # 涨跌家数
    advance_count = Column(Integer, comment="上涨家数")
    decline_count = Column(Integer, comment="下跌家数")
    flat_count = Column(Integer, comment="平盘家数")
    advance_decline_ratio = Column(Float, comment="涨跌比")

    # 涨停跌停
    limit_up_count = Column(Integer, comment="涨停家数(非一字)")
    limit_down_count = Column(Integer, comment="跌停家数")

    # 北向资金
    northbound_net = Column(Float, comment="北向资金净流入(亿)")
    northbound_net_5d = Column(Float, comment="近5日北向累计净流入(亿)")

    # 融资余额
    margin_balance = Column(Float, comment="两市融资余额(亿)")
    margin_balance_change = Column(Float, comment="融资余额日变化(亿)")
    margin_balance_change_rate = Column(Float, comment="融资余额变化率(%)")

    # 综合情绪评分(0-100)
    sentiment_score = Column(Float, comment="市场情绪综合评分(0-100)")
    position_suggestion = Column(Float, comment="建议仓位比例(0-1)")

    # 审计字段
    create_time = Column(DateTime, server_default=func.now(), comment="创建时间")
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    __table_args__ = (
        Index("idx_market_sentiment_trade_date", "trade_date", unique=True),
        {"comment": "市场情绪记录表"},
    )
