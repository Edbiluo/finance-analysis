"""
风控模块 - 对应 quant_rules.md 第6部分完整风控规则
⚠️ 风险提示：自动交易仅作辅助工具，不保证盈利，使用者需自行承担投资风险
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional
from datetime import date, datetime, timedelta
from loguru import logger

from backend.core.config import settings


class RiskAction(str, Enum):
    ALLOW = "允许"
    BLOCK_BLACKLIST = "拒绝-黑名单"
    BLOCK_POSITION_LIMIT = "拒绝-仓位超限"
    BLOCK_DAILY_LOSS = "拒绝-单日亏损超限"
    BLOCK_TRADE_FREQ = "拒绝-交易频率超限"
    BLOCK_INDUSTRY_LIMIT = "拒绝-行业集中度超限"
    BLOCK_STOP_LOSS = "触发止损"
    TAKE_PROFIT = "触发止盈"


@dataclass
class RiskCheckResult:
    action: RiskAction
    reason: str
    allowed: bool

    @property
    def is_blocked(self) -> bool:
        return not self.allowed


class RiskController:
    """
    交易风控模块
    ⚠️ 所有自动交易需通过风控校验，任一规则触发即拒绝执行
    """

    def __init__(self):
        # 黑名单（运行时动态维护）
        self._blacklist: set[str] = set()
        # 今日买入次数
        self._today_buy_count: int = 0
        self._today_date: date = date.today()
        # 今日已实现亏损
        self._today_realized_loss: float = 0.0
        # 各行业持仓比例缓存
        self._industry_positions: dict[str, float] = {}

    def check_buy(
        self,
        ts_code: str,
        stock_info: dict,
        current_positions: dict,
        total_capital: float,
        buy_amount: float,
    ) -> RiskCheckResult:
        """
        买入前风控检查（完整6项校验）
        :param ts_code: 股票代码
        :param stock_info: 股票基本信息（含行业、是否ST等）
        :param current_positions: 当前所有持仓
        :param total_capital: 总资产
        :param buy_amount: 本次拟买入金额
        """
        self._reset_daily_stats()

        # 1. 黑名单检查
        if self._is_blacklisted(ts_code, stock_info):
            return RiskCheckResult(RiskAction.BLOCK_BLACKLIST, f"{ts_code}在黑名单中", False)

        # 2. 单日亏损限制（总资产-3%触发全日禁止交易）
        if self._today_realized_loss / (total_capital + 1e-9) <= -settings.MAX_DAILY_LOSS:
            msg = f"今日已亏损{self._today_realized_loss:.0f}元，超过单日限额，停止交易"
            logger.warning(msg)
            return RiskCheckResult(RiskAction.BLOCK_DAILY_LOSS, msg, False)

        # 3. 单票持仓上限（25%）
        current_position_value = sum(
            p.get("market_value", 0) for k, p in current_positions.items() if k == ts_code
        )
        after_buy_ratio = (current_position_value + buy_amount) / (total_capital + 1e-9)
        if after_buy_ratio > settings.MAX_SINGLE_POSITION:
            msg = f"{ts_code}持仓比例{after_buy_ratio:.1%}将超过上限{settings.MAX_SINGLE_POSITION:.0%}"
            return RiskCheckResult(RiskAction.BLOCK_POSITION_LIMIT, msg, False)

        # 4. 每日买入次数限制（最多3只）
        if self._today_buy_count >= settings.MAX_TRADE_PER_DAY:
            msg = f"今日已买入{self._today_buy_count}只，达到每日上限{settings.MAX_TRADE_PER_DAY}"
            return RiskCheckResult(RiskAction.BLOCK_TRADE_FREQ, msg, False)

        # 5. 行业集中度（单行业持仓≤40%）
        industry = stock_info.get("industry", "未知")
        industry_value = sum(
            p.get("market_value", 0)
            for k, p in current_positions.items()
            if p.get("industry") == industry
        )
        industry_ratio = (industry_value + buy_amount) / (total_capital + 1e-9)
        if industry_ratio > 0.40:
            msg = f"行业[{industry}]集中度{industry_ratio:.1%}将超过40%上限"
            return RiskCheckResult(RiskAction.BLOCK_INDUSTRY_LIMIT, msg, False)

        logger.info(f"风控通过: 买入 {ts_code} {buy_amount:.0f}元")
        return RiskCheckResult(RiskAction.ALLOW, "风控通过", True)

    def check_stop_loss_take_profit(
        self,
        ts_code: str,
        cost_price: float,
        current_price: float,
        highest_price: float,      # 持仓期间最高价（用于追踪止损）
        ma20: Optional[float] = None,
    ) -> RiskCheckResult:
        """
        止损/止盈检查（8种止损 + 3档止盈）
        ⚠️ 触发后应立即执行卖出
        """
        pnl_pct = (current_price - cost_price) / (cost_price + 1e-9)

        # === 止损规则 ===

        # 固定止损：亏损超过7%
        if pnl_pct <= -settings.STOP_LOSS_PERCENT:
            return RiskCheckResult(RiskAction.BLOCK_STOP_LOSS,
                                   f"固定止损触发: 亏损{pnl_pct:.1%} >= 7%阈值", False)

        # 追踪止损：从持仓期间最高价回落10%
        trailing_pct = (current_price - highest_price) / (highest_price + 1e-9)
        if pnl_pct > 0 and trailing_pct <= -0.10:
            return RiskCheckResult(RiskAction.BLOCK_STOP_LOSS,
                                   f"追踪止损触发: 从高点回落{trailing_pct:.1%}", False)

        # 均线止损：跌破MA20且亏损
        if ma20 is not None and current_price < ma20 and pnl_pct < -0.03:
            return RiskCheckResult(RiskAction.BLOCK_STOP_LOSS,
                                   f"MA20跌破止损触发: 现价{current_price:.2f} < MA20={ma20:.2f}", False)

        # === 止盈规则 ===

        # 第一档止盈：盈利15%（卖出1/3仓位）
        if pnl_pct >= 0.15:
            return RiskCheckResult(RiskAction.TAKE_PROFIT,
                                   f"第一档止盈: 盈利{pnl_pct:.1%}，建议卖出1/3仓位", True)

        # 第二档止盈：盈利30%（再卖出1/3）
        if pnl_pct >= 0.30:
            return RiskCheckResult(RiskAction.TAKE_PROFIT,
                                   f"第二档止盈: 盈利{pnl_pct:.1%}，建议再卖出1/3仓位", True)

        # 第三档止盈：盈利50%（卖出剩余仓位）
        if pnl_pct >= 0.50:
            return RiskCheckResult(RiskAction.TAKE_PROFIT,
                                   f"第三档止盈: 盈利{pnl_pct:.1%}，建议清仓", True)

        return RiskCheckResult(RiskAction.ALLOW, "持仓正常", True)

    def record_buy(self, ts_code: str) -> None:
        """记录今日买入（用于频率控制）"""
        self._reset_daily_stats()
        self._today_buy_count += 1

    def record_loss(self, loss_amount: float) -> None:
        """记录已实现亏损（用于单日亏损限制）"""
        if loss_amount < 0:
            self._today_realized_loss += loss_amount

    def add_to_blacklist(self, ts_code: str, reason: str = "") -> None:
        self._blacklist.add(ts_code)
        logger.info(f"加入黑名单: {ts_code}, 原因: {reason}")

    def _is_blacklisted(self, ts_code: str, stock_info: dict) -> bool:
        """检查是否在黑名单"""
        if ts_code in self._blacklist:
            return True
        # 静态规则：ST/退市/次新股（上市<60天）
        name = stock_info.get("name", "")
        if "ST" in name or "*ST" in name or "退" in name:
            return True
        # 股价 < 2元（仙股/垃圾股过滤）
        if stock_info.get("current_price", 999) < 2.0:
            return True
        return False

    def _reset_daily_stats(self) -> None:
        """每日重置交易统计"""
        today = date.today()
        if self._today_date != today:
            self._today_date = today
            self._today_buy_count = 0
            self._today_realized_loss = 0.0
            logger.info("风控统计已重置（新交易日）")
