"""
基本面分析服务 - 对应 quant_rules.md 第2部分
输出三级判定：SAFE(安全) / WARNING(警告) / DANGER(危险)
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import pandas as pd
from loguru import logger


class Level(str, Enum):
    SAFE = "安全"
    WARNING = "警告"
    DANGER = "危险"


@dataclass
class CheckItem:
    name: str
    value: Optional[float]
    level: Level
    detail: str


@dataclass
class FundamentalReport:
    ts_code: str
    name: str
    items: list[CheckItem] = field(default_factory=list)
    danger_count: int = 0
    warning_count: int = 0
    can_buy: bool = True   # 任意一项DANGER即禁止买入

    def to_dict(self) -> dict:
        return {
            "ts_code": self.ts_code,
            "name": self.name,
            "can_buy": self.can_buy,
            "danger_count": self.danger_count,
            "warning_count": self.warning_count,
            "items": [
                {
                    "name": i.name,
                    "value": i.value,
                    "level": i.level.value,
                    "detail": i.detail,
                }
                for i in self.items
            ],
        }


class FundamentalAnalyzer:
    """
    标准化个股基本面分析
    完全对应 quant_rules.md 第2部分的排雷/盈利/现金流/估值清单
    """

    # ===================== 排雷指标阈值 =====================
    GOODWILL_RATIO_WARNING = 0.20   # 商誉/净资产 > 20% 警告
    GOODWILL_RATIO_DANGER = 0.50    # 商誉/净资产 > 50% 危险

    PLEDGE_RATIO_WARNING = 0.30     # 大股东质押率 > 30% 警告
    PLEDGE_RATIO_DANGER = 0.60      # 大股东质押率 > 60% 危险

    AR_GROWTH_WARNING = 1.5         # 应收账款增速/营收增速 > 1.5倍 警告
    AR_GROWTH_DANGER = 2.0          # > 2倍 危险

    DEBT_RATIO_WARNING = 0.65       # 资产负债率 > 65% 警告（非金融）
    DEBT_RATIO_DANGER = 0.80        # > 80% 危险

    # ===================== 盈利指标阈值 =====================
    ROE_SAFE = 0.15                 # ROE(扣非) >= 15%
    ROE_WARNING = 0.10              # ROE < 10% 警告
    ROE_DANGER = 0.00               # ROE <= 0 危险

    PROFIT_GROWTH_SAFE = 0.15       # 净利润增速 >= 15%
    PROFIT_GROWTH_WARNING = 0.00    # 净利润增速 < 0% 警告

    GROSS_MARGIN_SAFE = 0.40        # 毛利率 >= 40%
    GROSS_MARGIN_WARNING = 0.20     # 毛利率 < 20% 警告

    # ===================== 现金流阈值 =====================
    CF_RATIO_SAFE = 1.00            # 经营现金流/净利润 >= 1.0
    CF_RATIO_WARNING = 0.50         # < 0.5 警告
    CF_RATIO_DANGER = 0.00          # < 0 危险（现金流为负）

    # ===================== 估值阈值 =====================
    PE_PERCENTILE_SAFE = 0.50       # PE历史分位 < 50%
    PE_PERCENTILE_WARNING = 0.70    # > 70% 警告
    PE_PERCENTILE_DANGER = 0.90     # > 90% 危险

    def analyze(self, data: dict) -> FundamentalReport:
        """
        执行完整基本面体检
        :param data: 包含财务指标的字典（由数据采集层提供）
        :returns: FundamentalReport 含所有检查项及综合结论
        """
        report = FundamentalReport(
            ts_code=data.get("ts_code", ""),
            name=data.get("name", ""),
        )

        checks = [
            self._check_goodwill(data),
            self._check_pledge(data),
            self._check_ar_growth(data),
            self._check_debt_ratio(data),
            self._check_roe(data),
            self._check_profit_growth(data),
            self._check_gross_margin(data),
            self._check_cash_flow(data),
            self._check_pe_percentile(data),
        ]

        for item in checks:
            if item is not None:
                report.items.append(item)
                if item.level == Level.DANGER:
                    report.danger_count += 1
                    report.can_buy = False     # 任一DANGER禁止买入
                elif item.level == Level.WARNING:
                    report.warning_count += 1

        logger.debug(f"{report.ts_code} 基本面分析: danger={report.danger_count}, "
                     f"warning={report.warning_count}, can_buy={report.can_buy}")
        return report

    # ===== 排雷指标 =====

    def _check_goodwill(self, d: dict) -> Optional[CheckItem]:
        goodwill = d.get("goodwill")
        net_assets = d.get("net_assets")
        if goodwill is None or net_assets is None or net_assets <= 0:
            return None
        ratio = goodwill / net_assets
        if ratio > self.GOODWILL_RATIO_DANGER:
            level, detail = Level.DANGER, f"商誉/净资产={ratio:.1%}，并购商誉过高，减值风险极大"
        elif ratio > self.GOODWILL_RATIO_WARNING:
            level, detail = Level.WARNING, f"商誉/净资产={ratio:.1%}，关注商誉减值风险"
        else:
            level, detail = Level.SAFE, f"商誉/净资产={ratio:.1%}，商誉风险可控"
        return CheckItem("商誉风险", ratio, level, detail)

    def _check_pledge(self, d: dict) -> Optional[CheckItem]:
        ratio = d.get("major_holder_pledge_ratio")
        if ratio is None:
            return None
        if ratio > self.PLEDGE_RATIO_DANGER:
            level, detail = Level.DANGER, f"大股东质押率={ratio:.1%}，爆仓风险高"
        elif ratio > self.PLEDGE_RATIO_WARNING:
            level, detail = Level.WARNING, f"大股东质押率={ratio:.1%}，注意质押压力"
        else:
            level, detail = Level.SAFE, f"大股东质押率={ratio:.1%}，质押风险低"
        return CheckItem("股权质押风险", ratio, level, detail)

    def _check_ar_growth(self, d: dict) -> Optional[CheckItem]:
        ar_growth = d.get("ar_growth_rate")
        rev_growth = d.get("revenue_growth_rate")
        if ar_growth is None or rev_growth is None or abs(rev_growth) < 0.01:
            return None
        ratio = ar_growth / (rev_growth + 1e-9)
        if ratio > self.AR_GROWTH_DANGER:
            level, detail = Level.DANGER, f"应收账款增速是营收增速{ratio:.1f}倍，虚增收入嫌疑"
        elif ratio > self.AR_GROWTH_WARNING:
            level, detail = Level.WARNING, f"应收账款增速是营收增速{ratio:.1f}倍，关注回款质量"
        else:
            level, detail = Level.SAFE, f"应收账款增速合理"
        return CheckItem("应收账款风险", ratio, level, detail)

    def _check_debt_ratio(self, d: dict) -> Optional[CheckItem]:
        ratio = d.get("debt_ratio")
        is_financial = d.get("is_financial", False)
        if ratio is None or is_financial:   # 金融行业跳过
            return None
        if ratio > self.DEBT_RATIO_DANGER:
            level, detail = Level.DANGER, f"资产负债率={ratio:.1%}，偿债风险高"
        elif ratio > self.DEBT_RATIO_WARNING:
            level, detail = Level.WARNING, f"资产负债率={ratio:.1%}，负债偏高"
        else:
            level, detail = Level.SAFE, f"资产负债率={ratio:.1%}，财务健康"
        return CheckItem("资产负债率", ratio, level, detail)

    # ===== 盈利指标 =====

    def _check_roe(self, d: dict) -> Optional[CheckItem]:
        roe = d.get("roe_deducted")
        if roe is None:
            return None
        if roe <= self.ROE_DANGER:
            level, detail = Level.DANGER, f"ROE(扣非)={roe:.1%}，盈利能力极差"
        elif roe < self.ROE_WARNING:
            level, detail = Level.WARNING, f"ROE(扣非)={roe:.1%}，盈利能力偏弱"
        elif roe >= self.ROE_SAFE:
            level, detail = Level.SAFE, f"ROE(扣非)={roe:.1%}，盈利能力优秀"
        else:
            level, detail = Level.WARNING, f"ROE(扣非)={roe:.1%}，盈利能力一般"
        return CheckItem("ROE(扣非)", roe, level, detail)

    def _check_profit_growth(self, d: dict) -> Optional[CheckItem]:
        growth = d.get("net_profit_growth_rate")
        if growth is None:
            return None
        if growth < self.PROFIT_GROWTH_WARNING:
            level, detail = Level.WARNING, f"净利润增速={growth:.1%}，利润下滑"
        elif growth >= self.PROFIT_GROWTH_SAFE:
            level, detail = Level.SAFE, f"净利润增速={growth:.1%}，增长良好"
        else:
            level, detail = Level.WARNING, f"净利润增速={growth:.1%}，增长缓慢"
        return CheckItem("净利润增速", growth, level, detail)

    def _check_gross_margin(self, d: dict) -> Optional[CheckItem]:
        margin = d.get("gross_margin")
        if margin is None:
            return None
        if margin < self.GROSS_MARGIN_WARNING:
            level, detail = Level.WARNING, f"毛利率={margin:.1%}，产品竞争力弱"
        elif margin >= self.GROSS_MARGIN_SAFE:
            level, detail = Level.SAFE, f"毛利率={margin:.1%}，盈利能力强"
        else:
            level, detail = Level.SAFE, f"毛利率={margin:.1%}，合理水平"
        return CheckItem("毛利率", margin, level, detail)

    # ===== 现金流 =====

    def _check_cash_flow(self, d: dict) -> Optional[CheckItem]:
        ocf = d.get("operating_cash_flow")
        net_profit = d.get("net_profit")
        if ocf is None or net_profit is None or abs(net_profit) < 1e-6:
            return None
        ratio = ocf / net_profit
        if ratio < self.CF_RATIO_DANGER:
            level, detail = Level.DANGER, f"经营现金流/净利润={ratio:.2f}，现金流为负，利润质量极差"
        elif ratio < self.CF_RATIO_WARNING:
            level, detail = Level.WARNING, f"经营现金流/净利润={ratio:.2f}，利润含金量低"
        else:
            level, detail = Level.SAFE, f"经营现金流/净利润={ratio:.2f}，利润质量好"
        return CheckItem("现金流质量", ratio, level, detail)

    # ===== 估值 =====

    def _check_pe_percentile(self, d: dict) -> Optional[CheckItem]:
        pct = d.get("pe_percentile_5y")
        if pct is None:
            return None
        if pct > self.PE_PERCENTILE_DANGER:
            level, detail = Level.DANGER, f"PE历史分位={pct:.0%}，估值极度高估"
        elif pct > self.PE_PERCENTILE_WARNING:
            level, detail = Level.WARNING, f"PE历史分位={pct:.0%}，估值偏高"
        else:
            level, detail = Level.SAFE, f"PE历史分位={pct:.0%}，估值合理"
        return CheckItem("PE历史分位", pct, level, detail)
