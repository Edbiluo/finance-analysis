"""
回测引擎 - 对应 quant_rules.md 第5部分
基于事件驱动的日级回测框架
"""
from dataclasses import dataclass, field
from typing import Callable, Optional
import pandas as pd
import numpy as np
from loguru import logger


@dataclass
class Position:
    ts_code: str
    shares: float = 0.0
    cost: float = 0.0           # 平均成本
    current_price: float = 0.0

    @property
    def market_value(self) -> float:
        return self.shares * self.current_price

    @property
    def pnl_pct(self) -> float:
        if self.cost <= 0:
            return 0.0
        return (self.current_price - self.cost) / self.cost


@dataclass
class BacktestResult:
    strategy_name: str
    start_date: str
    end_date: str
    initial_capital: float
    final_capital: float
    # 评估指标
    total_return: float = 0.0
    annual_return: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    total_trades: int = 0
    # 逐日净值曲线
    equity_curve: list[float] = field(default_factory=list)
    trade_records: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "strategy_name": self.strategy_name,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "initial_capital": self.initial_capital,
            "final_capital": self.final_capital,
            "total_return": round(self.total_return, 4),
            "annual_return": round(self.annual_return, 4),
            "max_drawdown": round(self.max_drawdown, 4),
            "sharpe_ratio": round(self.sharpe_ratio, 4),
            "win_rate": round(self.win_rate, 4),
            "profit_loss_ratio": round(self.profit_loss_ratio, 4),
            "total_trades": self.total_trades,
        }


class BacktestEngine:
    """
    日级回测引擎（事件驱动）
    A股规则：T+1不能当日买卖、涨跌停无法成交、手续费双边0.03%+印花税0.1%
    """

    COMMISSION_RATE = 0.0003    # 手续费 0.03% 双边
    STAMP_TAX = 0.001           # 印花税 0.1% 仅卖方

    def __init__(
        self,
        initial_capital: float = 1_000_000.0,
        commission_rate: float = COMMISSION_RATE,
    ):
        self.initial_capital = initial_capital
        self.commission_rate = commission_rate
        self.cash = initial_capital
        self.positions: dict[str, Position] = {}
        self.equity_curve: list[float] = []
        self.trade_records: list[dict] = []
        self._pending_buys: set[str] = set()   # T+1 次日才能卖出

    def run(
        self,
        data: dict[str, pd.DataFrame],
        strategy_fn: Callable[[str, pd.DataFrame, dict], list[dict]],
        strategy_name: str = "unnamed",
    ) -> BacktestResult:
        """
        运行回测
        :param data: {ts_code: DataFrame(OHLCV)} 历史行情数据
        :param strategy_fn: 策略函数，输入(date, 当日行情dict, 当前持仓) 返回订单列表
                           订单格式: {"ts_code": "xxx", "action": "buy/sell", "ratio": 0.1}
        :param strategy_name: 策略名称
        """
        if not data:
            logger.error("回测数据为空")
            return BacktestResult(strategy_name, "", "", self.initial_capital, self.initial_capital)

        # 对齐所有股票的交易日期
        all_dates = sorted(set().union(*[set(df.index) for df in data.values()]))
        logger.info(f"开始回测: {strategy_name}, 交易日={len(all_dates)}, 标的={len(data)}")

        for i, trade_date in enumerate(all_dates):
            # 获取当日行情
            daily_quotes = {}
            for ts_code, df in data.items():
                if trade_date in df.index:
                    daily_quotes[ts_code] = df.loc[trade_date]

            if not daily_quotes:
                continue

            # 更新持仓市值
            for ts_code, pos in self.positions.items():
                if ts_code in daily_quotes:
                    pos.current_price = float(daily_quotes[ts_code]["close"])

            # 调用策略函数获取信号
            try:
                orders = strategy_fn(str(trade_date), daily_quotes, self.positions)
            except Exception as e:
                logger.error(f"策略函数异常: date={trade_date}, error={e}")
                orders = []

            # 执行订单（T+1限制：当日买入的T+1才能卖出）
            for order in orders:
                self._execute_order(order, daily_quotes, str(trade_date))

            # T+1：清除今日买入标记（明日可卖）
            self._pending_buys.clear()

            # 记录当日总资产
            total_equity = self.cash + sum(p.market_value for p in self.positions.values())
            self.equity_curve.append(total_equity)

        # 计算回测结果
        result = self._evaluate(strategy_name, str(all_dates[0]), str(all_dates[-1]))
        logger.info(f"回测完成: 年化={result.annual_return:.2%}, 最大回撤={result.max_drawdown:.2%}, "
                    f"夏普={result.sharpe_ratio:.2f}")
        return result

    def _execute_order(self, order: dict, quotes: dict, trade_date: str) -> None:
        """执行单笔订单（含涨跌停检测）"""
        ts_code = order.get("ts_code", "")
        action = order.get("action", "")
        ratio = order.get("ratio", 0.1)

        if ts_code not in quotes:
            return

        quote = quotes[ts_code]
        close = float(quote["close"])
        high = float(quote.get("high", close))
        low = float(quote.get("low", close))
        limit_up = float(quote.get("limit", close * 1.1))
        limit_down = float(quote.get("limit_down", close * 0.9))

        if action == "buy":
            # 涨停无法买入
            if close >= limit_up:
                logger.debug(f"涨停无法买入: {ts_code}")
                return

            # T+1：已持有当日买入的不重复买
            if ts_code in self.positions and ts_code in self._pending_buys:
                return

            amount = self.cash * ratio
            commission = amount * self.commission_rate
            actual_amount = amount - commission
            shares = actual_amount // (close * 100) * 100   # 整百股

            if shares <= 0 or actual_amount > self.cash:
                return

            cost = shares * close + commission
            self.cash -= cost

            if ts_code in self.positions:
                pos = self.positions[ts_code]
                total_cost = pos.cost * pos.shares + cost
                pos.shares += shares
                pos.cost = total_cost / pos.shares
            else:
                self.positions[ts_code] = Position(
                    ts_code=ts_code,
                    shares=shares,
                    cost=close + commission / shares,
                    current_price=close,
                )

            self._pending_buys.add(ts_code)
            self.trade_records.append({
                "date": trade_date, "ts_code": ts_code,
                "action": "buy", "price": close, "shares": shares,
            })

        elif action == "sell":
            # 跌停无法卖出 / T+1当日买入不能卖
            if close <= limit_down or ts_code in self._pending_buys:
                return

            if ts_code not in self.positions:
                return

            pos = self.positions[ts_code]
            sell_shares = pos.shares * ratio
            sell_shares = int(sell_shares // 100) * 100
            if sell_shares <= 0:
                return

            revenue = sell_shares * close
            commission = revenue * self.commission_rate
            stamp_tax = revenue * self.STAMP_TAX
            self.cash += revenue - commission - stamp_tax

            pos.shares -= sell_shares
            if pos.shares <= 0:
                del self.positions[ts_code]

            self.trade_records.append({
                "date": trade_date, "ts_code": ts_code,
                "action": "sell", "price": close, "shares": sell_shares,
            })

    def _evaluate(self, strategy_name: str, start_date: str, end_date: str) -> BacktestResult:
        """计算回测评估指标 - 对应 quant_rules.md 第5部分标准"""
        final_capital = self.equity_curve[-1] if self.equity_curve else self.initial_capital
        equity = np.array(self.equity_curve)

        # 总收益率
        total_return = (final_capital - self.initial_capital) / self.initial_capital

        # 年化收益率（假设252个交易日）
        n_days = len(equity)
        annual_return = (1 + total_return) ** (252 / max(n_days, 1)) - 1

        # 最大回撤
        peak = np.maximum.accumulate(equity)
        drawdown = (peak - equity) / (peak + 1e-9)
        max_drawdown = float(np.max(drawdown))

        # 夏普比率（无风险利率2.5%）
        daily_returns = np.diff(equity) / (equity[:-1] + 1e-9)
        excess_returns = daily_returns - 0.025 / 252
        sharpe = (np.mean(excess_returns) / (np.std(excess_returns) + 1e-9)) * np.sqrt(252)

        # 胜率和盈亏比（按笔计算）
        profits = [r for r in self._calc_trade_pnl() if r > 0]
        losses = [r for r in self._calc_trade_pnl() if r < 0]
        win_rate = len(profits) / (len(profits) + len(losses)) if (profits or losses) else 0
        avg_profit = np.mean(profits) if profits else 0
        avg_loss = abs(np.mean(losses)) if losses else 1e-9
        pnl_ratio = avg_profit / avg_loss

        return BacktestResult(
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            initial_capital=self.initial_capital,
            final_capital=final_capital,
            total_return=total_return,
            annual_return=annual_return,
            max_drawdown=max_drawdown,
            sharpe_ratio=float(sharpe),
            win_rate=win_rate,
            profit_loss_ratio=pnl_ratio,
            total_trades=len(self.trade_records),
            equity_curve=equity.tolist(),
            trade_records=self.trade_records,
        )

    def _calc_trade_pnl(self) -> list[float]:
        """按买卖配对计算每笔盈亏"""
        pnls = []
        buy_records: dict[str, list] = {}
        for r in self.trade_records:
            code = r["ts_code"]
            if r["action"] == "buy":
                buy_records.setdefault(code, []).append(r)
            elif r["action"] == "sell" and code in buy_records and buy_records[code]:
                buy_r = buy_records[code].pop(0)
                pnl = (r["price"] - buy_r["price"]) / buy_r["price"]
                pnls.append(pnl)
        return pnls
