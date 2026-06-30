"""模拟账户核心逻辑"""
from datetime import datetime, date
from typing import List, Optional, Dict
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class SimPosition:
    """持仓数据"""
    stock_code: str
    stock_name: str = ""
    quantity: int = 0
    available_qty: int = 0  # 可卖数量(T+1)
    avg_cost: float = 0.0
    current_price: float = 0.0
    market_value: float = 0.0
    profit: float = 0.0
    profit_pct: float = 0.0
    strategy_name: str = ""
    entry_date: Optional[datetime] = None
    holding_days: int = 0
    take_profit_price: float = 0.0
    stop_loss_price: float = 0.0


@dataclass
class SimTradeRecord:
    """交易记录"""
    stock_code: str
    stock_name: str = ""
    direction: str = ""  # buy/sell
    price: float = 0.0
    quantity: int = 0
    amount: float = 0.0
    commission: float = 0.0
    tax: float = 0.0
    total_cost: float = 0.0
    profit: float = 0.0
    profit_pct: float = 0.0
    strategy_name: str = ""
    signal_reason: str = ""
    trade_time: datetime = field(default_factory=datetime.now)


@dataclass
class SimAccountSnapshot:
    """账户快照"""
    date: str = ""
    cash: float = 0.0
    market_value: float = 0.0
    total_assets: float = 0.0
    daily_profit: float = 0.0
    daily_profit_pct: float = 0.0
    cumulative_profit_pct: float = 0.0
    position_count: int = 0


class SimAccount:
    """模拟交易账户

    规则：
    - 初始资金：10万
    - 最大持仓：5只
    - T+1：买入当天不能卖出，次日才可卖
    - 最低买入：100股（1手）
    - 手续费：万3（最低5元）
    - 印花税：0.05%（仅卖出收取）
    """

    # 费率常量
    COMMISSION_RATE = 0.0003   # 万3佣金
    MIN_COMMISSION = 5.0       # 最低佣金5元
    TAX_RATE = 0.0005          # 印花税万5（仅卖出）
    MIN_LOT = 100              # 最小交易单位1手=100股
    MAX_POSITIONS = 10         # 最大持仓10只（每只10%仓位）

    def __init__(self, initial_capital: float = 100000.0, account_name: str = "默认账户"):
        self.account_name = account_name
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, SimPosition] = {}
        self.trade_records: List[SimTradeRecord] = []
        self.snapshots: List[SimAccountSnapshot] = []
        self.today = date.today().isoformat()

        # 统计
        self.total_trades = 0
        self.win_trades = 0
        self.lose_trades = 0

    @property
    def market_value(self) -> float:
        """持仓总市值"""
        return sum(p.market_value for p in self.positions.values())

    @property
    def total_assets(self) -> float:
        """总资产 = 现金 + 持仓市值"""
        return self.cash + self.market_value

    @property
    def total_profit(self) -> float:
        """总盈亏"""
        return self.total_assets - self.initial_capital

    @property
    def total_profit_pct(self) -> float:
        """总收益率"""
        return self.total_profit / self.initial_capital if self.initial_capital > 0 else 0

    @property
    def win_rate(self) -> float:
        """胜率"""
        total = self.win_trades + self.lose_trades
        return self.win_trades / total if total > 0 else 0

    @property
    def position_count(self) -> int:
        """当前持仓只数"""
        return len(self.positions)

    @property
    def available_slots(self) -> int:
        """可用仓位数"""
        return self.MAX_POSITIONS - self.position_count

    def calculate_commission(self, amount: float) -> float:
        """计算佣金"""
        commission = amount * self.COMMISSION_RATE
        return max(commission, self.MIN_COMMISSION)

    def calculate_tax(self, amount: float) -> float:
        """计算印花税（仅卖出）"""
        return amount * self.TAX_RATE

    def calculate_max_quantity(self, price: float, position_pct: float = 0.2) -> int:
        """计算最大可买数量

        Args:
            price: 买入价格
            position_pct: 使用资金比例

        Returns:
            可买手数 * 100
        """
        available_cash = self.cash * position_pct
        # 考虑佣金
        effective_cash = available_cash / (1 + self.COMMISSION_RATE)
        max_shares = int(effective_cash / price)
        # 向下取整到100的整数倍
        return (max_shares // self.MIN_LOT) * self.MIN_LOT

    def buy(self, stock_code: str, price: float, quantity: int = 0,
            stock_name: str = "", strategy_name: str = "", signal_reason: str = "",
            take_profit_price: float = 0.0, stop_loss_price: float = 0.0,
            trade_time: Optional[datetime] = None) -> Optional[SimTradeRecord]:
        """买入

        Args:
            stock_code: 股票代码
            price: 买入价格
            quantity: 买入数量（0=自动计算）
            stock_name: 股票名称
            strategy_name: 策略名称
            signal_reason: 信号原因
            take_profit_price: 止盈价
            stop_loss_price: 止损价
            trade_time: 交易时间（回测模式用）

        Returns:
            交易记录 or None（失败时）
        """
        # 检查仓位限制
        if stock_code not in self.positions and self.position_count >= self.MAX_POSITIONS:
            logger.warning(f"仓位已满({self.MAX_POSITIONS}只), 无法买入{stock_code}")
            return None

        # 自动计算数量
        if quantity <= 0:
            quantity = self.calculate_max_quantity(price, position_pct=1.0/self.MAX_POSITIONS)

        # 确保是100的整数倍
        quantity = (quantity // self.MIN_LOT) * self.MIN_LOT
        if quantity < self.MIN_LOT:
            logger.warning(f"资金不足, 无法买入{stock_code}, 需要至少{price * self.MIN_LOT:.0f}元")
            return None

        # 计算费用
        amount = price * quantity
        commission = self.calculate_commission(amount)
        total_cost = amount + commission

        # 检查资金
        if total_cost > self.cash:
            # 减少数量重试
            quantity = self.calculate_max_quantity(price, position_pct=0.95)
            if quantity < self.MIN_LOT:
                logger.warning(f"资金不足, 现金{self.cash:.0f}, 需要{total_cost:.0f}")
                return None
            amount = price * quantity
            commission = self.calculate_commission(amount)
            total_cost = amount + commission

        # 扣款
        self.cash -= total_cost

        # 更新持仓
        if stock_code in self.positions:
            pos = self.positions[stock_code]
            # 加仓：计算新的平均成本
            total_qty = pos.quantity + quantity
            pos.avg_cost = (pos.avg_cost * pos.quantity + price * quantity) / total_qty
            pos.quantity = total_qty
            pos.current_price = price
            pos.market_value = pos.quantity * pos.current_price
            pos.profit = (pos.current_price - pos.avg_cost) * pos.quantity
            pos.profit_pct = (pos.current_price - pos.avg_cost) / pos.avg_cost if pos.avg_cost > 0 else 0
        else:
            # 新开仓
            self.positions[stock_code] = SimPosition(
                stock_code=stock_code,
                stock_name=stock_name,
                quantity=quantity,
                available_qty=0,  # T+1: 买入当天不可卖
                avg_cost=price,
                current_price=price,
                market_value=price * quantity,
                profit=0.0,
                profit_pct=0.0,
                strategy_name=strategy_name,
                entry_date=trade_time or datetime.now(),
                holding_days=0,
                take_profit_price=take_profit_price,
                stop_loss_price=stop_loss_price,
            )

        # 记录交易
        record = SimTradeRecord(
            stock_code=stock_code,
            stock_name=stock_name,
            direction='buy',
            price=price,
            quantity=quantity,
            amount=amount,
            commission=commission,
            tax=0.0,
            total_cost=total_cost,
            profit=0.0,
            profit_pct=0.0,
            strategy_name=strategy_name,
            signal_reason=signal_reason,
            trade_time=trade_time or datetime.now(),
        )
        self.trade_records.append(record)
        self.total_trades += 1

        logger.info(f"[模拟买入] {stock_name}({stock_code}) {quantity}股 @ {price:.2f}, "
                    f"金额{amount:.0f}, 佣金{commission:.1f}, 剩余现金{self.cash:.0f}")

        return record

    def sell(self, stock_code: str, price: float, quantity: int = 0,
             strategy_name: str = "", signal_reason: str = "",
             trade_time: Optional[datetime] = None, force: bool = False) -> Optional[SimTradeRecord]:
        """卖出

        Args:
            stock_code: 股票代码
            price: 卖出价格
            quantity: 卖出数量（0=全部卖出）
            strategy_name: 策略名称
            signal_reason: 信号原因
            trade_time: 交易时间
            force: 是否强制卖出（忽略T+1，回测模式用）

        Returns:
            交易记录 or None
        """
        if stock_code not in self.positions:
            logger.warning(f"未持有{stock_code}, 无法卖出")
            return None

        pos = self.positions[stock_code]

        # T+1检查（非回测模式）
        available = pos.quantity if force else pos.available_qty
        if available <= 0:
            logger.warning(f"{stock_code} 今日买入不可卖出(T+1), 可卖{pos.available_qty}股")
            return None

        # 确定卖出数量
        if quantity <= 0:
            quantity = available
        else:
            quantity = min(quantity, available)
            quantity = (quantity // self.MIN_LOT) * self.MIN_LOT

        if quantity <= 0:
            return None

        # 计算费用
        amount = price * quantity
        commission = self.calculate_commission(amount)
        tax = self.calculate_tax(amount)
        net_amount = amount - commission - tax

        # 计算盈亏
        cost_amount = pos.avg_cost * quantity
        profit = net_amount - cost_amount - self.calculate_commission(cost_amount)  # 减去买入时的佣金摊销
        profit_pct = profit / cost_amount if cost_amount > 0 else 0

        # 更新现金
        self.cash += net_amount

        # 更新持仓
        pos.quantity -= quantity
        if not force:
            pos.available_qty -= quantity

        if pos.quantity <= 0:
            del self.positions[stock_code]
        else:
            pos.market_value = pos.quantity * pos.current_price
            pos.profit = (pos.current_price - pos.avg_cost) * pos.quantity
            pos.profit_pct = (pos.current_price - pos.avg_cost) / pos.avg_cost if pos.avg_cost > 0 else 0

        # 统计胜率
        if profit > 0:
            self.win_trades += 1
        else:
            self.lose_trades += 1

        # 记录交易
        record = SimTradeRecord(
            stock_code=stock_code,
            stock_name=pos.stock_name,
            direction='sell',
            price=price,
            quantity=quantity,
            amount=amount,
            commission=commission,
            tax=tax,
            total_cost=commission + tax,
            profit=profit,
            profit_pct=profit_pct,
            strategy_name=strategy_name or pos.strategy_name,
            signal_reason=signal_reason,
            trade_time=trade_time or datetime.now(),
        )
        self.trade_records.append(record)
        self.total_trades += 1

        logger.info(f"[模拟卖出] {pos.stock_name}({stock_code}) {quantity}股 @ {price:.2f}, "
                    f"金额{amount:.0f}, 佣金{commission:.1f}, 税{tax:.1f}, "
                    f"盈亏{profit:.0f}({profit_pct*100:.1f}%)")

        return record

    def update_price(self, stock_code: str, current_price: float):
        """更新持仓价格（实时行情刷新时调用）"""
        if stock_code in self.positions:
            pos = self.positions[stock_code]
            pos.current_price = current_price
            pos.market_value = pos.quantity * current_price
            pos.profit = (current_price - pos.avg_cost) * pos.quantity
            pos.profit_pct = (current_price - pos.avg_cost) / pos.avg_cost if pos.avg_cost > 0 else 0

    def new_trading_day(self, current_date: Optional[str] = None):
        """新的交易日开始

        - 更新T+1：昨天买入的今天可卖
        - 更新持仓天数
        - 记录日快照
        """
        self.today = current_date or date.today().isoformat()

        for pos in self.positions.values():
            # T+1: 所有持仓变为可卖
            pos.available_qty = pos.quantity
            # 持有天数+1
            pos.holding_days += 1

        # 记录快照
        snapshot = SimAccountSnapshot(
            date=self.today,
            cash=self.cash,
            market_value=self.market_value,
            total_assets=self.total_assets,
            daily_profit=0.0,  # 需要外部计算
            daily_profit_pct=0.0,
            cumulative_profit_pct=self.total_profit_pct,
            position_count=self.position_count,
        )
        self.snapshots.append(snapshot)

    def get_summary(self) -> dict:
        """获取账户摘要"""
        sell_records = [r for r in self.trade_records if r.direction == 'sell']
        avg_profit = sum(r.profit for r in sell_records) / len(sell_records) if sell_records else 0
        avg_win = sum(r.profit for r in sell_records if r.profit > 0) / max(self.win_trades, 1)
        avg_loss = abs(sum(r.profit for r in sell_records if r.profit < 0)) / max(self.lose_trades, 1)
        profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0

        return {
            'account_name': self.account_name,
            'initial_capital': self.initial_capital,
            'cash': round(self.cash, 2),
            'market_value': round(self.market_value, 2),
            'total_assets': round(self.total_assets, 2),
            'total_profit': round(self.total_profit, 2),
            'total_profit_pct': round(self.total_profit_pct * 100, 2),
            'total_trades': self.total_trades,
            'win_trades': self.win_trades,
            'lose_trades': self.lose_trades,
            'win_rate': round(self.win_rate * 100, 1),
            'profit_loss_ratio': round(profit_loss_ratio, 2),
            'avg_profit_per_trade': round(avg_profit, 2),
            'position_count': self.position_count,
            'available_slots': self.available_slots,
            'positions': [self._position_to_dict(p) for p in self.positions.values()],
        }

    def _position_to_dict(self, pos: SimPosition) -> dict:
        return {
            'stock_code': pos.stock_code,
            'stock_name': pos.stock_name,
            'quantity': pos.quantity,
            'available_qty': pos.available_qty,
            'avg_cost': round(pos.avg_cost, 3),
            'current_price': round(pos.current_price, 3),
            'market_value': round(pos.market_value, 2),
            'profit': round(pos.profit, 2),
            'profit_pct': round(pos.profit_pct * 100, 2),
            'strategy_name': pos.strategy_name,
            'holding_days': pos.holding_days,
            'take_profit_price': round(pos.take_profit_price, 3),
            'stop_loss_price': round(pos.stop_loss_price, 3),
        }

    def get_trade_history(self, limit: int = 50) -> List[dict]:
        """获取交易历史"""
        records = self.trade_records[-limit:]
        return [{
            'stock_code': r.stock_code,
            'stock_name': r.stock_name,
            'direction': r.direction,
            'price': round(r.price, 3),
            'quantity': r.quantity,
            'amount': round(r.amount, 2),
            'commission': round(r.commission, 2),
            'tax': round(r.tax, 2),
            'profit': round(r.profit, 2),
            'profit_pct': round(r.profit_pct * 100, 2),
            'strategy_name': r.strategy_name,
            'signal_reason': r.signal_reason,
            'trade_time': r.trade_time.strftime('%Y-%m-%d %H:%M:%S') if r.trade_time else '',
        } for r in reversed(records)]

    def reset(self):
        """重置账户"""
        self.cash = self.initial_capital
        self.positions.clear()
        self.trade_records.clear()
        self.snapshots.clear()
        self.total_trades = 0
        self.win_trades = 0
        self.lose_trades = 0
        logger.info(f"账户已重置, 初始资金: {self.initial_capital}")
