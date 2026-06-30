"""
回测评估器 - 对应 quant_rules.md 第5部分评判标准（100分制）
"""
from dataclasses import dataclass
from backend.services.backtest.engine import BacktestResult


@dataclass
class EvaluationResult:
    total_score: float
    grade: str          # 优秀/良好/及格/不及格
    detail: dict
    passed: bool        # 是否通过最低标准
    suggestion: str


class BacktestEvaluator:
    """
    回测结果评估器
    完全对应 quant_rules.md 第5部分：年化/最大回撤/夏普/胜率+盈亏比 四维度打分
    """

    def evaluate(self, result: BacktestResult) -> EvaluationResult:
        detail = {}
        total = 0.0

        # 1. 年化收益率（30分）
        ar_score = self._score_annual_return(result.annual_return)
        detail["年化收益率"] = {
            "value": f"{result.annual_return:.1%}",
            "score": ar_score,
            "max": 30,
            "comment": self._ar_comment(result.annual_return),
        }
        total += ar_score

        # 2. 最大回撤（30分）
        dd_score = self._score_drawdown(result.max_drawdown)
        detail["最大回撤"] = {
            "value": f"{result.max_drawdown:.1%}",
            "score": dd_score,
            "max": 30,
            "comment": self._dd_comment(result.max_drawdown),
        }
        total += dd_score

        # 3. 夏普比率（25分）
        sh_score = self._score_sharpe(result.sharpe_ratio)
        detail["夏普比率"] = {
            "value": f"{result.sharpe_ratio:.2f}",
            "score": sh_score,
            "max": 25,
            "comment": self._sharpe_comment(result.sharpe_ratio),
        }
        total += sh_score

        # 4. 胜率+盈亏比组合（15分）
        wr_score = self._score_win_pnl(result.win_rate, result.profit_loss_ratio)
        detail["胜率/盈亏比"] = {
            "value": f"{result.win_rate:.1%} / {result.profit_loss_ratio:.2f}",
            "score": wr_score,
            "max": 15,
            "comment": self._wr_comment(result.win_rate, result.profit_loss_ratio),
        }
        total += wr_score

        # 等级判定
        if total >= 80:
            grade, passed = "优秀", True
            suggestion = "策略表现优秀，可考虑实盘验证（小仓位）"
        elif total >= 65:
            grade, passed = "良好", True
            suggestion = "策略表现良好，建议继续优化参数后小仓位测试"
        elif total >= 50:
            grade, passed = "及格", True
            suggestion = "策略勉强及格，需要优化选股条件或止损规则"
        else:
            grade, passed = "不及格", False
            suggestion = "策略不及格，请重新审视选股逻辑和风控规则"

        return EvaluationResult(
            total_score=round(total, 1),
            grade=grade,
            detail=detail,
            passed=passed,
            suggestion=suggestion,
        )

    # ===== 各维度评分 =====

    @staticmethod
    def _score_annual_return(ar: float) -> float:
        """年化收益率评分（30分）"""
        if ar >= 0.30:    return 30.0   # 优秀: >=30%
        elif ar >= 0.20:  return 24.0   # 良好: >=20%
        elif ar >= 0.15:  return 18.0   # 良好下: >=15%
        elif ar >= 0.08:  return 12.0   # 及格: >=8%
        elif ar >= 0.00:  return 6.0    # 低于8%但正收益
        else:             return 0.0    # 亏损

    @staticmethod
    def _score_drawdown(dd: float) -> float:
        """最大回撤评分（30分，回撤越小越好）"""
        if dd <= 0.10:    return 30.0   # 优秀: <=10%
        elif dd <= 0.15:  return 24.0
        elif dd <= 0.20:  return 18.0   # 良好: <=20%
        elif dd <= 0.30:  return 12.0   # 及格: <=30%
        elif dd <= 0.40:  return 6.0
        else:             return 0.0    # 超过40%不及格

    @staticmethod
    def _score_sharpe(sharpe: float) -> float:
        """夏普比率评分（25分）"""
        if sharpe >= 2.0:   return 25.0  # 优秀
        elif sharpe >= 1.5: return 20.0  # 良好
        elif sharpe >= 1.0: return 15.0  # 及格
        elif sharpe >= 0.5: return 8.0
        else:               return 0.0

    @staticmethod
    def _score_win_pnl(win_rate: float, pnl_ratio: float) -> float:
        """胜率+盈亏比组合评分（15分）"""
        # 胜率>=55% 且 盈亏比>=1.5 组合最佳
        if win_rate >= 0.55 and pnl_ratio >= 1.5:
            return 15.0
        elif win_rate >= 0.50 and pnl_ratio >= 1.3:
            return 12.0
        elif win_rate >= 0.45 and pnl_ratio >= 1.5:
            return 10.0   # 低胜率但盈亏比高
        elif win_rate >= 0.40 and pnl_ratio >= 2.0:
            return 10.0
        elif win_rate >= 0.50:
            return 7.0
        else:
            return 3.0

    @staticmethod
    def _ar_comment(ar: float) -> str:
        if ar >= 0.30: return "优秀（年化≥30%）"
        elif ar >= 0.15: return "良好（年化15%-30%）"
        elif ar >= 0.08: return "及格（年化8%-15%）"
        else: return "不及格（年化<8%）"

    @staticmethod
    def _dd_comment(dd: float) -> str:
        if dd <= 0.10: return "优秀（最大回撤≤10%）"
        elif dd <= 0.20: return "良好（最大回撤≤20%）"
        elif dd <= 0.30: return "及格（最大回撤≤30%）"
        else: return "不及格（最大回撤>30%）"

    @staticmethod
    def _sharpe_comment(sharpe: float) -> str:
        if sharpe >= 2.0: return "优秀（夏普≥2.0）"
        elif sharpe >= 1.5: return "良好（夏普1.5-2.0）"
        elif sharpe >= 1.0: return "及格（夏普1.0-1.5）"
        else: return "不及格（夏普<1.0）"

    @staticmethod
    def _wr_comment(win_rate: float, pnl_ratio: float) -> str:
        return f"胜率{win_rate:.1%}，盈亏比{pnl_ratio:.2f}x"
