"""模拟账户数据模型"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text
from sqlalchemy.sql import func
from backend.core.database import Base


class SimAccountModel(Base):
    """模拟账户"""
    __tablename__ = 'sim_account'

    id = Column(Integer, primary_key=True)
    account_name = Column(String(50), default='默认账户')
    initial_capital = Column(Float, default=100000.0)  # 初始资金10万
    cash = Column(Float, default=100000.0)             # 当前可用现金
    total_assets = Column(Float, default=100000.0)     # 总资产（现金+持仓市值）
    total_profit = Column(Float, default=0.0)          # 累计盈亏
    total_profit_pct = Column(Float, default=0.0)      # 累计收益率
    total_trades = Column(Integer, default=0)          # 总交易笔数
    win_trades = Column(Integer, default=0)            # 盈利笔数
    lose_trades = Column(Integer, default=0)           # 亏损笔数
    max_position_count = Column(Integer, default=5)    # 最大持仓只数
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SimPositionModel(Base):
    """模拟持仓"""
    __tablename__ = 'sim_position'

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, default=1)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(20), default='')
    # 持仓信息
    quantity = Column(Integer, default=0)          # 持仓数量
    available_qty = Column(Integer, default=0)     # 可卖数量（T+1规则）
    avg_cost = Column(Float, default=0.0)          # 持仓成本价
    current_price = Column(Float, default=0.0)     # 当前价格
    market_value = Column(Float, default=0.0)      # 持仓市值
    profit = Column(Float, default=0.0)            # 浮动盈亏
    profit_pct = Column(Float, default=0.0)        # 浮动盈亏百分比
    # 策略信息
    strategy_name = Column(String(50), default='')
    entry_date = Column(DateTime, nullable=True)
    holding_days = Column(Integer, default=0)
    take_profit_price = Column(Float, default=0.0)   # 止盈价
    stop_loss_price = Column(Float, default=0.0)     # 止损价
    # 状态
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SimTradeRecordModel(Base):
    """模拟交易记录"""
    __tablename__ = 'sim_trade_record'

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, default=1)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(20), default='')
    # 交易信息
    direction = Column(String(10), nullable=False)  # 'buy' or 'sell'
    price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)
    amount = Column(Float, nullable=False)          # 成交金额
    commission = Column(Float, default=0.0)         # 手续费
    tax = Column(Float, default=0.0)                # 印花税
    total_cost = Column(Float, default=0.0)         # 总费用（金额+手续费+税）
    # 盈亏（卖出时计算）
    profit = Column(Float, default=0.0)
    profit_pct = Column(Float, default=0.0)
    # 策略信息
    strategy_name = Column(String(50), default='')
    signal_reason = Column(Text, default='')
    # 时间
    trade_time = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


class SimAccountSnapshotModel(Base):
    """账户每日快照（用于绘制净值曲线）"""
    __tablename__ = 'sim_account_snapshot'

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, default=1)
    date = Column(String(10), nullable=False)  # YYYY-MM-DD
    cash = Column(Float, default=0.0)
    market_value = Column(Float, default=0.0)
    total_assets = Column(Float, default=0.0)
    daily_profit = Column(Float, default=0.0)
    daily_profit_pct = Column(Float, default=0.0)
    cumulative_profit_pct = Column(Float, default=0.0)
    position_count = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
