"""
交易接口基类定义

定义量化交易系统的抽象交易接口和数据模型。
适用于中国A股市场。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class OrderDirection(Enum):
    """委托方向"""
    BUY = "buy"
    SELL = "sell"


class OrderStatus(Enum):
    """委托状态"""
    PENDING = "pending"          # 未报
    SUBMITTED = "submitted"     # 已报
    PARTIAL_FILLED = "partial"  # 部分成交
    FILLED = "filled"           # 已成交
    CANCELLED = "cancelled"     # 已撤单
    REJECTED = "rejected"       # 废单


@dataclass
class OrderResult:
    """委托结果"""
    order_id: str                          # 委托编号
    stock_code: str                        # 股票代码 (如 "600519")
    stock_name: str = ""                   # 股票名称
    direction: OrderDirection = OrderDirection.BUY  # 买卖方向
    price: float = 0.0                     # 委托价格
    amount: int = 0                        # 委托数量 (股)
    status: OrderStatus = OrderStatus.PENDING  # 委托状态
    message: str = ""                      # 返回消息/错误信息
    success: bool = True                   # 是否成功提交
    order_time: datetime = field(default_factory=datetime.now)  # 委托时间


@dataclass
class Position:
    """持仓信息"""
    stock_code: str                        # 股票代码
    stock_name: str = ""                   # 股票名称
    total_amount: int = 0                  # 总持仓量 (股)
    available_amount: int = 0              # 可用数量 (可卖出)
    frozen_amount: int = 0                 # 冻结数量
    cost_price: float = 0.0               # 成本价
    current_price: float = 0.0            # 当前价
    market_value: float = 0.0             # 市值
    profit: float = 0.0                   # 盈亏金额
    profit_ratio: float = 0.0            # 盈亏比例 (小数, 如 0.05 表示 5%)
    today_buy_amount: int = 0             # 今日买入数量
    today_sell_amount: int = 0            # 今日卖出数量
    position_ratio: float = 0.0          # 仓位占比


@dataclass
class Balance:
    """账户资金信息"""
    total_assets: float = 0.0             # 总资产
    available_cash: float = 0.0           # 可用资金
    frozen_cash: float = 0.0             # 冻结资金
    market_value: float = 0.0            # 持仓市值
    total_profit: float = 0.0            # 总盈亏
    today_profit: float = 0.0            # 当日盈亏
    today_profit_ratio: float = 0.0      # 当日盈亏比例


@dataclass
class Trade:
    """成交记录"""
    trade_id: str                          # 成交编号
    order_id: str                          # 委托编号
    stock_code: str                        # 股票代码
    stock_name: str = ""                   # 股票名称
    direction: OrderDirection = OrderDirection.BUY  # 买卖方向
    price: float = 0.0                     # 成交价格
    amount: int = 0                        # 成交数量 (股)
    trade_amount: float = 0.0             # 成交金额
    commission: float = 0.0               # 佣金
    stamp_tax: float = 0.0               # 印花税
    transfer_fee: float = 0.0            # 过户费
    trade_time: datetime = field(default_factory=datetime.now)  # 成交时间


@dataclass
class Order:
    """委托记录"""
    order_id: str                          # 委托编号
    stock_code: str                        # 股票代码
    stock_name: str = ""                   # 股票名称
    direction: OrderDirection = OrderDirection.BUY  # 买卖方向
    price: float = 0.0                     # 委托价格
    amount: int = 0                        # 委托数量 (股)
    filled_amount: int = 0                # 已成交数量
    filled_price: float = 0.0            # 成交均价
    status: OrderStatus = OrderStatus.PENDING  # 委托状态
    order_time: datetime = field(default_factory=datetime.now)  # 委托时间
    cancel_time: Optional[datetime] = None  # 撤单时间


class BaseTrader(ABC):
    """
    交易接口抽象基类

    所有交易实现（easytrader、模拟盘等）必须继承此类并实现所有抽象方法。
    """

    @abstractmethod
    def buy(self, stock_code: str, price: float, amount: int) -> OrderResult:
        """
        买入股票

        Args:
            stock_code: 股票代码，如 "600519" 或 "000001"
            price: 委托价格
            amount: 委托数量（必须为100的整数倍）

        Returns:
            OrderResult: 委托结果
        """
        ...

    @abstractmethod
    def sell(self, stock_code: str, price: float, amount: int) -> OrderResult:
        """
        卖出股票

        Args:
            stock_code: 股票代码
            price: 委托价格
            amount: 委托数量

        Returns:
            OrderResult: 委托结果
        """
        ...

    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """
        撤销委托

        Args:
            order_id: 委托编号

        Returns:
            bool: 是否成功撤单
        """
        ...

    @abstractmethod
    def get_positions(self) -> list[Position]:
        """
        获取当前持仓

        Returns:
            list[Position]: 持仓列表
        """
        ...

    @abstractmethod
    def get_balance(self) -> Balance:
        """
        获取账户资金信息

        Returns:
            Balance: 账户余额信息
        """
        ...

    @abstractmethod
    def get_today_trades(self) -> list[Trade]:
        """
        获取当日成交记录

        Returns:
            list[Trade]: 当日成交列表
        """
        ...

    @abstractmethod
    def get_today_orders(self) -> list[Order]:
        """
        获取当日委托记录

        Returns:
            list[Order]: 当日委托列表
        """
        ...
