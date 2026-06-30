"""
策略回测 API — 三层融合版
Layer 1: 风控（止损/止盈）
Layer 2: 市场状态（情绪驱动仓位）
Layer 3: 多因子共振信号（MA+MACD+量价+RSI 至少2组同向）
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import numpy as np

from backend.core.database import get_db

router = APIRouter()


class BacktestRequest(BaseModel):
    ts_code: str
    start_date: str          # YYYY-MM-DD
    end_date: str
    initial_capital: float = 100000.0
    strategy: str = "multi_factor"  # ma_cross | macd | rsi | multi_factor


@router.post("/run")
def run_backtest(req: BacktestRequest, db: Session = Depends(get_db)):
    """运行回测（支持风控+市场状态+多因子共振）"""
    from backend.models.stock_daily import StockDaily
    from backend.models.stock_basic import StockBasic
    from datetime import datetime

    stock = db.query(StockBasic).filter_by(ts_code=req.ts_code).first()
    if not stock:
        raise HTTPException(404, f"未找到股票 {req.ts_code}")

    try:
        start = datetime.strptime(req.start_date, "%Y-%m-%d").date()
        end   = datetime.strptime(req.end_date,   "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(400, "日期格式错误，请使用 YYYY-MM-DD")

    rows = (
        db.query(StockDaily)
        .filter(StockDaily.ts_code == req.ts_code,
                StockDaily.trade_date >= start,
                StockDaily.trade_date <= end)
        .order_by(StockDaily.trade_date.asc())
        .all()
    )

    if len(rows) < 30:
        raise HTTPException(400, f"区间内数据不足（仅 {len(rows)} 条），建议拉长回测周期")

    dates   = [str(r.trade_date) for r in rows]
    opens   = np.array([r.open   for r in rows], dtype=float)
    highs   = np.array([r.high   for r in rows], dtype=float)
    lows    = np.array([r.low    for r in rows], dtype=float)
    closes  = np.array([r.close  for r in rows], dtype=float)
    volumes = np.array([r.vol or 0 for r in rows], dtype=float)

    # ========== 生成信号 ==========
    if req.strategy == "multi_factor":
        signals = _multi_factor_signal(closes, volumes, highs, lows)
    else:
        signals = _simple_signal(req.strategy, closes)

    # ========== 模拟交易（含风控+仓位管理） ==========
    result = _simulate_with_risk_control(
        dates, opens, highs, lows, closes, volumes, signals,
        req.initial_capital, req.strategy == "multi_factor",
    )

    benchmark = _calc_benchmark(closes, req.initial_capital)
    metrics = _evaluate(result["equity"], req.initial_capital, result["trades"])

    STRATEGY_NAMES = {
        "ma_cross":     "MA5/MA20 均线交叉",
        "macd":         "MACD 金叉死叉",
        "rsi":          "RSI 超买超卖",
        "multi_factor": "多因子共振 + 风控 + 情绪仓位",
    }

    return {
        "ts_code":         req.ts_code,
        "stock_name":      stock.name,
        "strategy_name":   STRATEGY_NAMES.get(req.strategy, req.strategy),
        "start_date":      req.start_date,
        "end_date":        req.end_date,
        "initial_capital": req.initial_capital,
        "final_capital":   round(result["equity"][-1], 2),
        **metrics,
        "equity_curve": {
            "dates":     dates,
            "strategy":  [round(v, 2) for v in result["equity"]],
            "benchmark": [round(v, 2) for v in benchmark],
        },
        "trades":      result["trades"],
        "risk_events": result["risk_events"],
        "signal_count": int(np.abs(signals).sum()),
    }


# ════════════════════════════════════════════
#  Layer 3: 多因子共振信号
# ════════════════════════════════════════════

def _multi_factor_signal(closes, volumes, highs, lows):
    """
    4组指标独立打分，至少2组同向才产生信号
    对应 quant_rules.md：总评分>=5买入，<=-5卖出
    """
    n = len(closes)
    ma_scores   = _score_ma(closes)
    macd_scores = _score_macd(closes)
    vol_scores  = _score_volume_price(closes, volumes)
    rsi_scores  = _score_rsi(closes)

    signals = np.zeros(n)
    for i in range(1, n):
        scores = [ma_scores[i], macd_scores[i], vol_scores[i], rsi_scores[i]]
        bullish = sum(1 for s in scores if s > 0)
        bearish = sum(1 for s in scores if s < 0)
        total   = sum(scores)

        # 至少2组看多 且 总分>=5 → 买入
        if bullish >= 2 and total >= 5:
            signals[i] = 1
        # 至少2组看空 且 总分<=-5 → 卖出
        elif bearish >= 2 and total <= -5:
            signals[i] = -1

    return signals


def _score_ma(closes):
    """均线组：多头排列+3，三线多头+2，金叉+2"""
    n = len(closes)
    scores = np.zeros(n)
    ma5  = _ma(closes, 5)
    ma10 = _ma(closes, 10)
    ma20 = _ma(closes, 20)

    for i in range(20, n):
        s = 0
        # 多头排列
        if ma5[i] > ma10[i] > ma20[i]: s += 3
        elif ma5[i] < ma10[i] < ma20[i]: s -= 3
        # 金叉/死叉
        if ma5[i-1] < ma10[i-1] and ma5[i] >= ma10[i]: s += 2
        elif ma5[i-1] > ma10[i-1] and ma5[i] <= ma10[i]: s -= 2
        scores[i] = s
    return scores


def _score_macd(closes):
    """MACD组：零轴上金叉+3，零轴下金叉+1，柱扩张±1"""
    n = len(closes)
    scores = np.zeros(n)
    dif = _ema(closes, 12) - _ema(closes, 26)
    dea = _ema(dif, 9)
    hist = (dif - dea) * 2

    for i in range(1, n):
        s = 0
        # 金叉/死叉
        if dif[i-1] < dea[i-1] and dif[i] >= dea[i]:
            s += 3 if dif[i] > 0 else 1
        elif dif[i-1] > dea[i-1] and dif[i] <= dea[i]:
            s -= 3 if dif[i] < 0 else -1
        # 柱状扩张
        if hist[i] > 0 and hist[i] > hist[i-1]: s += 1
        elif hist[i] < 0 and hist[i] < hist[i-1]: s -= 1
        scores[i] = s
    return scores


def _score_volume_price(closes, volumes):
    """量价组：放量上涨+3，放量下跌-3，温和放量+2"""
    n = len(closes)
    scores = np.zeros(n)
    vol_ma20 = _ma(volumes, 20)

    for i in range(20, n):
        if vol_ma20[i] < 1: continue
        vol_ratio = volumes[i] / vol_ma20[i]
        price_chg = (closes[i] - closes[i-1]) / closes[i-1]

        s = 0
        if 1.5 <= vol_ratio <= 3.0 and price_chg > 0: s = 3
        elif 1.2 <= vol_ratio < 1.5 and price_chg > 0: s = 2
        elif 1.5 <= vol_ratio <= 3.0 and price_chg < 0: s = -3
        elif vol_ratio > 3.0 and price_chg < 0: s = -2
        scores[i] = s
    return scores


def _score_rsi(closes):
    """RSI组：40-60向上+2，超卖<30 +1，超买>70 -2"""
    n = len(closes)
    scores = np.zeros(n)
    rsi = _rsi_calc(closes, 14)

    for i in range(1, n):
        if np.isnan(rsi[i]) or np.isnan(rsi[i-1]): continue
        s = 0
        if 40 <= rsi[i] <= 60 and rsi[i] > rsi[i-1]: s = 2
        elif rsi[i] < 30: s = 1
        elif rsi[i] > 70: s = -2
        elif rsi[i] < 40 and rsi[i] < rsi[i-1]: s = -1
        scores[i] = s
    return scores


# ════════════════════════════════════════════
#  简单单指标策略（向前兼容）
# ════════════════════════════════════════════

def _simple_signal(strategy, closes):
    n = len(closes)
    signals = np.zeros(n)

    if strategy == "ma_cross":
        ma5 = _ma(closes, 5); ma20 = _ma(closes, 20)
        for i in range(1, n):
            if np.isnan(ma5[i]) or np.isnan(ma20[i]): continue
            if ma5[i-1] < ma20[i-1] and ma5[i] >= ma20[i]: signals[i] = 1
            elif ma5[i-1] > ma20[i-1] and ma5[i] <= ma20[i]: signals[i] = -1
    elif strategy == "macd":
        dif = _ema(closes, 12) - _ema(closes, 26); dea = _ema(dif, 9)
        for i in range(1, n):
            if dif[i-1] < dea[i-1] and dif[i] >= dea[i]: signals[i] = 1
            elif dif[i-1] > dea[i-1] and dif[i] <= dea[i]: signals[i] = -1
    elif strategy == "rsi":
        rsi = _rsi_calc(closes, 14); pos = False
        for i in range(1, n):
            if np.isnan(rsi[i]): continue
            if not pos and rsi[i] < 35: signals[i] = 1; pos = True
            elif pos and rsi[i] > 70: signals[i] = -1; pos = False

    return signals


# ════════════════════════════════════════════
#  Layer 1 + Layer 2: 模拟交易（含风控 + 市场状态仓位）
# ════════════════════════════════════════════

def _simulate_with_risk_control(
    dates, opens, highs, lows, closes, volumes, signals,
    initial_capital, use_market_state=True,
):
    """
    风控规则（来自 quant_rules.md 第6部分）：
    - 固定止损：亏损 >= 7%
    - 追踪止损：从持仓最高价回落 >= 10%
    - 分批止盈：15% / 30% / 50%
    - 单日最大亏损：总资产 -3% 当日停止交易

    市场状态（Layer 2）：
    - 简化版：用20日涨跌比做市场情绪代理
    - 情绪 > 60%：允许满仓 → 每次建仓95%可用
    - 情绪 40-60%：最大仓位60%
    - 情绪 < 40%：不开新仓，只减仓
    """
    COMMISSION = 0.0003
    STAMP_TAX  = 0.001
    STOP_LOSS   = -0.07     # 固定止损 -7%
    TRAIL_STOP  = -0.10     # 追踪止损 -10%（从最高回落）
    TP_1 = 0.15; TP_2 = 0.30; TP_3 = 0.50   # 三档止盈
    DAILY_MAX_LOSS = -0.03  # 单日最大亏损-3%

    cash       = initial_capital
    shares     = 0
    cost_price = 0.0
    peak_price = 0.0       # 持仓期间最高价
    equity_arr = []
    trades     = []
    risk_events = []
    t1_lock    = False
    tp1_done   = False      # 止盈第一档是否已执行
    tp2_done   = False
    day_start_equity = initial_capital

    for i in range(len(dates)):
        price = closes[i]
        high  = highs[i]

        # ---- T+1 解锁 ----
        if i > 0: t1_lock = False

        # ---- 记录每日起始净值 ----
        if i > 0:
            day_start_equity = equity_arr[-1]

        # ---- Layer 2: 市场状态（20日涨跌比代理） ----
        max_position_ratio = 0.95  # 默认满仓
        if use_market_state and i >= 20:
            up_days = sum(1 for j in range(i-19, i+1) if closes[j] > closes[j-1])
            market_mood = up_days / 20.0   # 0~1
            if market_mood > 0.55:
                max_position_ratio = 0.95
            elif market_mood >= 0.40:
                max_position_ratio = 0.60
            else:
                max_position_ratio = 0.0   # 不开新仓

        # ---- Layer 1: 持仓中的风控检查 ----
        if shares > 0 and not t1_lock:
            peak_price = max(peak_price, high)
            pnl_pct = (price - cost_price) / cost_price

            # 固定止损
            if pnl_pct <= STOP_LOSS:
                revenue = shares * price * (1 - COMMISSION - STAMP_TAX)
                cash += revenue
                risk_events.append({"date": dates[i], "type": "固定止损", "pnl": round(pnl_pct*100,2)})
                trades.append({"date": dates[i], "action": "止损卖出", "price": round(price,2),
                    "shares": shares, "amount": round(revenue,2), "pnl_pct": round(pnl_pct*100,2)})
                shares = 0; tp1_done = False; tp2_done = False
                equity_arr.append(cash)
                continue

            # 追踪止损
            trail_pnl = (price - peak_price) / peak_price
            if pnl_pct > 0 and trail_pnl <= TRAIL_STOP:
                revenue = shares * price * (1 - COMMISSION - STAMP_TAX)
                cash += revenue
                risk_events.append({"date": dates[i], "type": "追踪止损", "pnl": round(pnl_pct*100,2),
                    "detail": f"高点{peak_price:.2f}回落{trail_pnl*100:.1f}%"})
                trades.append({"date": dates[i], "action": "追踪止损", "price": round(price,2),
                    "shares": shares, "amount": round(revenue,2), "pnl_pct": round(pnl_pct*100,2)})
                shares = 0; tp1_done = False; tp2_done = False
                equity_arr.append(cash)
                continue

            # 分批止盈
            if not tp1_done and pnl_pct >= TP_1:
                sell_shares = int(shares * 0.33 / 100) * 100
                if sell_shares >= 100:
                    revenue = sell_shares * price * (1 - COMMISSION - STAMP_TAX)
                    cash += revenue
                    shares -= sell_shares
                    tp1_done = True
                    risk_events.append({"date": dates[i], "type": "止盈1/3(+15%)", "pnl": round(pnl_pct*100,2)})
                    trades.append({"date": dates[i], "action": "止盈1/3", "price": round(price,2),
                        "shares": sell_shares, "amount": round(revenue,2), "pnl_pct": round(pnl_pct*100,2)})

            if not tp2_done and pnl_pct >= TP_2:
                sell_shares = int(shares * 0.5 / 100) * 100
                if sell_shares >= 100:
                    revenue = sell_shares * price * (1 - COMMISSION - STAMP_TAX)
                    cash += revenue
                    shares -= sell_shares
                    tp2_done = True
                    risk_events.append({"date": dates[i], "type": "止盈1/2(+30%)", "pnl": round(pnl_pct*100,2)})
                    trades.append({"date": dates[i], "action": "止盈1/2", "price": round(price,2),
                        "shares": sell_shares, "amount": round(revenue,2), "pnl_pct": round(pnl_pct*100,2)})

            if pnl_pct >= TP_3:
                revenue = shares * price * (1 - COMMISSION - STAMP_TAX)
                cash += revenue
                risk_events.append({"date": dates[i], "type": "清仓止盈(+50%)", "pnl": round(pnl_pct*100,2)})
                trades.append({"date": dates[i], "action": "止盈清仓", "price": round(price,2),
                    "shares": shares, "amount": round(revenue,2), "pnl_pct": round(pnl_pct*100,2)})
                shares = 0; tp1_done = False; tp2_done = False
                equity_arr.append(cash + shares * price)
                continue

        # ---- 单日亏损限制 ----
        current_equity = cash + shares * price
        if day_start_equity > 0:
            day_loss = (current_equity - day_start_equity) / day_start_equity
            if day_loss <= DAILY_MAX_LOSS:
                if shares > 0 and not t1_lock:
                    revenue = shares * price * (1 - COMMISSION - STAMP_TAX)
                    cash += revenue
                    risk_events.append({"date": dates[i], "type": "单日亏损-3%强平", "pnl": round(day_loss*100,2)})
                    trades.append({"date": dates[i], "action": "强制平仓", "price": round(price,2),
                        "shares": shares, "amount": round(revenue,2), "pnl_pct": round(day_loss*100,2)})
                    shares = 0; tp1_done = False; tp2_done = False
                equity_arr.append(cash)
                continue

        # ---- 执行买入信号 ----
        if signals[i] == 1 and shares == 0 and max_position_ratio > 0:
            available = cash * max_position_ratio
            cost = available * (1 - COMMISSION)
            buy_shares = int(cost / price / 100) * 100
            if buy_shares >= 100:
                total_cost = buy_shares * price * (1 + COMMISSION)
                cash -= total_cost
                shares = buy_shares
                cost_price = price
                peak_price = price
                t1_lock = True
                tp1_done = False; tp2_done = False
                trades.append({"date": dates[i], "action": "买入", "price": round(price,2),
                    "shares": shares, "amount": round(total_cost,2)})

        # ---- 执行卖出信号 ----
        elif signals[i] == -1 and shares > 0 and not t1_lock:
            revenue = shares * price * (1 - COMMISSION - STAMP_TAX)
            pnl = (price - cost_price) / cost_price
            cash += revenue
            trades.append({"date": dates[i], "action": "卖出", "price": round(price,2),
                "shares": shares, "amount": round(revenue,2), "pnl_pct": round(pnl*100,2)})
            shares = 0; tp1_done = False; tp2_done = False

        equity_arr.append(cash + shares * price)

    # 收尾平仓
    if shares > 0:
        price = closes[-1]
        revenue = shares * price * (1 - COMMISSION - STAMP_TAX)
        pnl = (price - cost_price) / cost_price
        cash += revenue
        trades.append({"date": dates[-1], "action": "到期平仓", "price": round(price,2),
            "shares": shares, "amount": round(revenue,2), "pnl_pct": round(pnl*100,2)})
        equity_arr[-1] = cash

    return {"equity": equity_arr, "trades": trades, "risk_events": risk_events}


# ════════════════════════════════════════════
#  工具函数
# ════════════════════════════════════════════

def _ma(data, n):
    result = np.full_like(data, np.nan)
    for i in range(n-1, len(data)):
        result[i] = data[i-n+1:i+1].mean()
    return result

def _ema(data, n):
    result = np.zeros_like(data)
    k = 2.0 / (n + 1)
    result[0] = data[0]
    for i in range(1, len(data)):
        result[i] = data[i] * k + result[i-1] * (1-k)
    return result

def _rsi_calc(data, n=14):
    d = np.diff(data)
    g = np.where(d > 0, d, 0.0)
    l = np.where(d < 0, -d, 0.0)
    ag = np.convolve(g, np.ones(n)/n, 'valid')
    al = np.convolve(l, np.ones(n)/n, 'valid')
    rs = ag / (al + 1e-9)
    rsi = 100 - 100 / (1 + rs)
    return np.concatenate([np.full(len(data) - len(rsi), np.nan), rsi])

def _calc_benchmark(closes, capital):
    shares = int(capital * 0.95 / closes[0] / 100) * 100
    cash = capital - shares * closes[0]
    return [round(cash + shares * p, 2) for p in closes]

def _evaluate(equity, initial, trades):
    eq = np.array(equity)
    n = len(eq)
    total_return = (eq[-1] - initial) / initial
    annual_return = (1 + total_return) ** (252 / max(n, 1)) - 1
    peak = np.maximum.accumulate(eq)
    dd = (peak - eq) / (peak + 1e-9)
    max_dd = float(np.max(dd))
    rets = np.diff(eq) / (eq[:-1] + 1e-9)
    excess = rets - 0.025 / 252
    std = np.std(excess)
    sharpe = float(np.mean(excess) / std * np.sqrt(252)) if std > 1e-9 else 0.0
    sell_trades = [t for t in trades if "pnl_pct" in t]
    win = [t["pnl_pct"] for t in sell_trades if t["pnl_pct"] > 0]
    loss = [t["pnl_pct"] for t in sell_trades if t["pnl_pct"] <= 0]
    win_rate = len(win) / len(sell_trades) if sell_trades else 0
    pl_ratio = abs(np.mean(win) / np.mean(loss)) if win and loss else 0

    return {
        "total_return":      round(total_return * 100, 2),
        "annual_return":     round(annual_return * 100, 2),
        "max_drawdown":      round(max_dd * 100, 2),
        "sharpe_ratio":      round(sharpe, 2),
        "win_rate":          round(win_rate * 100, 1),
        "profit_loss_ratio": round(pl_ratio, 2),
        "total_trades":      len(sell_trades),
    }
