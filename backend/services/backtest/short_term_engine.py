"""短线策略回测引擎

核心特点：
- 使用新的短线策略体系
- 三维度评估：交易频率、胜率、盈亏比
- 支持多标的轮动回测
- A股规则：T+1、涨跌停、手续费
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from loguru import logger

from backend.services.strategy.base import BaseStrategy, Signal, SignalType
from backend.services.strategy import STRATEGY_REGISTRY
from backend.services.sim_account.account import SimAccount


@dataclass
class BacktestResult:
    """回测结果"""
    # 基本信息
    stock_code: str = ""
    stock_name: str = ""
    strategy_name: str = ""
    start_date: str = ""
    end_date: str = ""
    trading_days: int = 0

    # 三维度核心指标
    trade_count: int = 0           # 交易次数
    win_rate: float = 0.0          # 胜率
    profit_loss_ratio: float = 0.0  # 盈亏比

    # 收益指标
    total_return: float = 0.0       # 总收益率
    annualized_return: float = 0.0  # 年化收益率
    max_drawdown: float = 0.0       # 最大回撤
    sharpe_ratio: float = 0.0       # 夏普比率

    # 交易统计
    win_trades: int = 0
    lose_trades: int = 0
    avg_win_pct: float = 0.0        # 平均盈利百分比
    avg_loss_pct: float = 0.0       # 平均亏损百分比
    avg_holding_days: float = 0.0   # 平均持有天数
    max_consecutive_wins: int = 0   # 最大连胜
    max_consecutive_losses: int = 0 # 最大连亏

    # 期望值
    expected_value: float = 0.0     # 每笔交易期望收益
    monthly_expected_trades: int = 0 # 月预期交易次数
    monthly_expected_return: float = 0.0  # 月预期收益率

    # 三维度评分
    frequency_score: float = 0.0   # 频率得分 (0-100)
    winrate_score: float = 0.0     # 胜率得分 (0-100)
    plratio_score: float = 0.0     # 盈亏比得分 (0-100)
    overall_score: float = 0.0     # 综合得分

    # 净值曲线
    equity_curve: List[dict] = field(default_factory=list)
    # 交易记录
    trades: List[dict] = field(default_factory=list)
    # 策略评价
    evaluation: str = ""


class ShortTermBacktestEngine:
    """短线回测引擎"""

    def __init__(self):
        self.account: Optional[SimAccount] = None

    def run(self, df: pd.DataFrame, strategy_key: str,
            stock_code: str = "", stock_name: str = "",
            initial_capital: float = 100000.0,
            start_date: str = "", end_date: str = "",
            **strategy_params) -> BacktestResult:
        """运行单标的回测

        Args:
            df: 日线数据 (columns: date, open, high, low, close, volume, amount)
            strategy_key: 策略名称 (breakout/momentum/vwap/ma_burst/pullback)
            stock_code: 股票代码
            stock_name: 股票名称
            initial_capital: 初始资金
            start_date: 回测开始日期
            end_date: 回测结束日期
            **strategy_params: 策略参数

        Returns:
            BacktestResult
        """
        # 创建策略实例
        if strategy_key not in STRATEGY_REGISTRY:
            raise ValueError(f"未知策略: {strategy_key}, 可选: {list(STRATEGY_REGISTRY.keys())}")

        strategy = STRATEGY_REGISTRY[strategy_key](**strategy_params)

        # 初始化账户
        self.account = SimAccount(initial_capital=initial_capital)

        # 数据准备
        df = df.copy()
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date').reset_index(drop=True)

        # 日期过滤
        if start_date:
            df = df[df['date'] >= pd.to_datetime(start_date)]
        if end_date:
            df = df[df['date'] <= pd.to_datetime(end_date)]

        if len(df) < 10:
            return BacktestResult(
                stock_code=stock_code, stock_name=stock_name,
                strategy_name=strategy.name,
                evaluation="数据不足（少于10个交易日）"
            )

        # 设置attrs供策略使用
        df.attrs['stock_code'] = stock_code
        df.attrs['stock_name'] = stock_name

        # 逐日回测
        equity_curve = []
        holding = False
        entry_price = 0.0
        entry_date_idx = 0

        for i in range(20, len(df)):  # 留20天给指标计算
            current_date = df['date'].iloc[i].strftime('%Y-%m-%d')
            current_price = df['close'].iloc[i]

            # 新交易日
            self.account.new_trading_day(current_date)

            # 更新持仓价格
            if holding:
                self.account.update_price(stock_code, current_price)

            # 取截止当天的历史数据
            hist_df = df.iloc[:i+1].copy()
            hist_df.attrs['stock_code'] = stock_code
            hist_df.attrs['stock_name'] = stock_name

            if holding:
                # 已持仓：检查卖出信号
                holding_days = i - entry_date_idx
                exit_signal = strategy.check_exit(
                    hist_df, entry_price, holding_days
                )

                if exit_signal.signal_type == SignalType.SELL and holding_days >= 1:  # T+1
                    # 执行卖出
                    self.account.sell(
                        stock_code=stock_code,
                        price=current_price,
                        strategy_name=strategy.name,
                        signal_reason=exit_signal.reason,
                        trade_time=df['date'].iloc[i].to_pydatetime(),
                        force=True,  # 回测模式
                    )
                    holding = False
            else:
                # 未持仓：检查买入信号
                buy_signal = strategy.generate_signal(hist_df)

                if buy_signal.signal_type == SignalType.BUY:
                    # 用次日开盘价买入（更真实）
                    if i + 1 < len(df):
                        buy_price = df['open'].iloc[i+1]
                        # 涨跌停检查
                        prev_close = df['close'].iloc[i]
                        limit_up = prev_close * 1.1
                        limit_down = prev_close * 0.9
                        buy_price = min(max(buy_price, limit_down), limit_up)

                        record = self.account.buy(
                            stock_code=stock_code,
                            price=buy_price,
                            stock_name=stock_name,
                            strategy_name=strategy.name,
                            signal_reason=buy_signal.reason,
                            take_profit_price=buy_signal.suggested_take_profit,
                            stop_loss_price=buy_signal.suggested_stop_loss,
                            trade_time=df['date'].iloc[i+1].to_pydatetime(),
                        )
                        if record:
                            holding = True
                            entry_price = buy_price
                            entry_date_idx = i + 1

            # 记录净值
            equity_curve.append({
                'date': current_date,
                'total_assets': self.account.total_assets,
                'cash': self.account.cash,
                'position_value': self.account.market_value,
                'return_pct': self.account.total_profit_pct * 100,
            })

        # 计算结果
        result = self._calculate_result(
            df, strategy, stock_code, stock_name,
            equity_curve, initial_capital
        )

        return result

    def _calculate_result(self, df: pd.DataFrame, strategy: BaseStrategy,
                          stock_code: str, stock_name: str,
                          equity_curve: List[dict],
                          initial_capital: float) -> BacktestResult:
        """计算回测结果指标"""

        result = BacktestResult(
            stock_code=stock_code,
            stock_name=stock_name,
            strategy_name=strategy.name,
            start_date=equity_curve[0]['date'] if equity_curve else "",
            end_date=equity_curve[-1]['date'] if equity_curve else "",
            trading_days=len(equity_curve),
            equity_curve=equity_curve,
        )

        # 交易记录
        sell_records = [r for r in self.account.trade_records if r.direction == 'sell']
        result.trades = self.account.get_trade_history(100)
        result.trade_count = len(sell_records)
        result.win_trades = self.account.win_trades
        result.lose_trades = self.account.lose_trades

        # 胜率
        if result.trade_count > 0:
            result.win_rate = result.win_trades / result.trade_count

        # 盈亏比
        wins = [r.profit_pct for r in sell_records if r.profit > 0]
        losses = [abs(r.profit_pct) for r in sell_records if r.profit < 0]
        result.avg_win_pct = np.mean(wins) if wins else 0
        result.avg_loss_pct = np.mean(losses) if losses else 0
        result.profit_loss_ratio = result.avg_win_pct / result.avg_loss_pct if result.avg_loss_pct > 0 else 0

        # 期望值
        if result.trade_count > 0:
            result.expected_value = (
                result.win_rate * result.avg_win_pct -
                (1 - result.win_rate) * result.avg_loss_pct
            )

        # 月预期
        if result.trading_days > 0:
            months = result.trading_days / 22
            result.monthly_expected_trades = int(result.trade_count / months) if months > 0 else 0
            result.monthly_expected_return = result.expected_value * result.monthly_expected_trades

        # 收益率
        result.total_return = self.account.total_profit_pct
        if result.trading_days > 0:
            result.annualized_return = (1 + result.total_return) ** (252 / result.trading_days) - 1

        # 最大回撤
        if equity_curve:
            assets = [e['total_assets'] for e in equity_curve]
            peak = assets[0]
            max_dd = 0
            for a in assets:
                peak = max(peak, a)
                dd = (peak - a) / peak
                max_dd = max(max_dd, dd)
            result.max_drawdown = max_dd

        # 夏普比率
        if equity_curve and len(equity_curve) > 1:
            returns = pd.Series([e['total_assets'] for e in equity_curve]).pct_change().dropna()
            if returns.std() > 0:
                result.sharpe_ratio = (returns.mean() * 252 - 0.03) / (returns.std() * np.sqrt(252))

        # 平均持有天数
        holding_days_list = []
        buy_records = [r for r in self.account.trade_records if r.direction == 'buy']
        for i, sell_r in enumerate(sell_records):
            if i < len(buy_records):
                delta = (sell_r.trade_time - buy_records[i].trade_time).days
                holding_days_list.append(max(delta, 1))
        result.avg_holding_days = np.mean(holding_days_list) if holding_days_list else 0

        # 连胜/连亏
        if sell_records:
            streaks = [1 if r.profit > 0 else 0 for r in sell_records]
            max_win_streak = max_loss_streak = 0
            current_streak = 0
            for s in streaks:
                if s == 1:
                    current_streak += 1
                    max_win_streak = max(max_win_streak, current_streak)
                else:
                    current_streak = 0
            current_streak = 0
            for s in streaks:
                if s == 0:
                    current_streak += 1
                    max_loss_streak = max(max_loss_streak, current_streak)
                else:
                    current_streak = 0
            result.max_consecutive_wins = max_win_streak
            result.max_consecutive_losses = max_loss_streak

        # 三维度评分
        result.frequency_score = self._score_frequency(result.monthly_expected_trades)
        result.winrate_score = self._score_winrate(result.win_rate)
        result.plratio_score = self._score_plratio(result.profit_loss_ratio)
        result.overall_score = (
            result.frequency_score * 0.3 +
            result.winrate_score * 0.4 +
            result.plratio_score * 0.3
        )

        # 评价
        result.evaluation = self._generate_evaluation(result)

        return result

    def _score_frequency(self, monthly_trades: int) -> float:
        """频率评分: 月30笔=100分, 20笔=80分, 10笔=50分, 5笔=20分"""
        if monthly_trades >= 30:
            return 100
        elif monthly_trades >= 20:
            return 80 + (monthly_trades - 20) * 2
        elif monthly_trades >= 10:
            return 50 + (monthly_trades - 10) * 3
        elif monthly_trades >= 5:
            return 20 + (monthly_trades - 5) * 6
        else:
            return monthly_trades * 4

    def _score_winrate(self, win_rate: float) -> float:
        """胜率评分: 60%=100分, 55%=80分, 51%=60分, <50%=0分"""
        if win_rate >= 0.65:
            return 100
        elif win_rate >= 0.60:
            return 80 + (win_rate - 0.60) * 400
        elif win_rate >= 0.55:
            return 60 + (win_rate - 0.55) * 400
        elif win_rate >= 0.51:
            return 40 + (win_rate - 0.51) * 500
        elif win_rate >= 0.45:
            return (win_rate - 0.45) * 667
        else:
            return 0

    def _score_plratio(self, ratio: float) -> float:
        """盈亏比评分: 2.0=100分, 1.5=80分, 1.0=50分, <0.8=0分"""
        if ratio >= 2.0:
            return 100
        elif ratio >= 1.5:
            return 80 + (ratio - 1.5) * 40
        elif ratio >= 1.0:
            return 50 + (ratio - 1.0) * 60
        elif ratio >= 0.8:
            return (ratio - 0.8) * 250
        else:
            return 0

    def _generate_evaluation(self, r: BacktestResult) -> str:
        """生成策略评价"""
        lines = []

        # 核心判断
        if r.expected_value > 0:
            lines.append(f"✅ 正期望策略: 每笔预期收益{r.expected_value*100:.2f}%")
        else:
            lines.append(f"❌ 负期望策略: 每笔预期亏损{abs(r.expected_value)*100:.2f}%")

        # 三维度分析
        strengths = []
        weaknesses = []

        if r.frequency_score >= 60:
            strengths.append(f"交易频率良好(月{r.monthly_expected_trades}笔)")
        else:
            weaknesses.append(f"交易频率偏低(月{r.monthly_expected_trades}笔)")

        if r.winrate_score >= 60:
            strengths.append(f"胜率优秀({r.win_rate*100:.0f}%)")
        else:
            weaknesses.append(f"胜率不足({r.win_rate*100:.0f}%)")

        if r.plratio_score >= 60:
            strengths.append(f"盈亏比合理({r.profit_loss_ratio:.2f})")
        else:
            weaknesses.append(f"盈亏比偏低({r.profit_loss_ratio:.2f})")

        if strengths:
            lines.append(f"优势: {', '.join(strengths)}")
        if weaknesses:
            lines.append(f"待改进: {', '.join(weaknesses)}")

        # 月收益预估
        lines.append(f"月预期收益: {r.monthly_expected_return*100:.2f}%")

        return '\n'.join(lines)


def run_backtest(stock_code: str, strategy_key: str, df: pd.DataFrame,
                 stock_name: str = "", days: int = 30,
                 initial_capital: float = 100000.0,
                 **strategy_params) -> BacktestResult:
    """便捷回测函数

    Args:
        stock_code: 股票代码
        strategy_key: 策略名称
        df: 日线数据
        stock_name: 股票名称
        days: 回测天数（默认30天，实际会多取20天给指标计算）
        initial_capital: 初始资金
    """
    engine = ShortTermBacktestEngine()

    # 取最近N+20天数据（多20天给指标预热）
    if len(df) > days + 20:
        df = df.tail(days + 20)

    return engine.run(
        df=df,
        strategy_key=strategy_key,
        stock_code=stock_code,
        stock_name=stock_name,
        initial_capital=initial_capital,
        **strategy_params,
    )
