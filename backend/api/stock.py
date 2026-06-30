"""
股票数据 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import Optional
import pandas as pd

from backend.core.database import get_db
from backend.services.data_feed.akshare_feed import AKShareFeed
from backend.services.analysis.fundamental import FundamentalAnalyzer
from backend.services.analysis.technical import TechnicalAnalyzer
from backend.services.analysis.sentiment import MarketSentimentAnalyzer

router = APIRouter()
feed = AKShareFeed()
fund_analyzer = FundamentalAnalyzer()
tech_analyzer = TechnicalAnalyzer()
sentiment_analyzer = MarketSentimentAnalyzer()


@router.get("/list")
def get_stock_list(db: Session = Depends(get_db)):
    """股票列表（含最新收盘价和涨跌幅）"""
    from backend.models.stock_basic import StockBasic
    from backend.models.stock_daily import StockDaily

    stocks = db.query(StockBasic).filter_by(status="L").order_by(StockBasic.ts_code).limit(5000).all()

    # 批量查最新日线
    latest_subq = (
        db.query(StockDaily.ts_code, func.max(StockDaily.trade_date).label("max_date"))
        .group_by(StockDaily.ts_code)
        .subquery()
    )
    latest_rows = (
        db.query(StockDaily)
        .join(latest_subq, (StockDaily.ts_code == latest_subq.c.ts_code) &
              (StockDaily.trade_date == latest_subq.c.max_date))
        .all()
    )
    latest_map = {r.ts_code: r for r in latest_rows}

    result = []
    for s in stocks:
        row = latest_map.get(s.ts_code)
        result.append({
            "ts_code": s.ts_code,
            "name": s.name,
            "industry": s.industry or "",
            "market": s.market or "",
            "close": row.close if row else None,
            "pct_chg": round(row.pct_chg, 2) if row and row.pct_chg else None,
            "amount": round(row.amount / 1e8, 2) if row and row.amount else None,
        })
    return result


@router.get("/market/stats")
def get_market_stats(db: Session = Depends(get_db)):
    """大盘统计：涨跌家数、最新日期、数据概览"""
    from backend.models.stock_daily import StockDaily
    from backend.models.stock_basic import StockBasic

    total_stocks = db.query(func.count(StockBasic.id)).filter_by(status="L").scalar()
    total_daily = db.query(func.count(StockDaily.id)).scalar()
    latest_date = db.query(func.max(StockDaily.trade_date)).scalar()

    if latest_date:
        latest_rows = db.query(StockDaily).filter_by(trade_date=latest_date).all()
        advance = sum(1 for r in latest_rows if r.pct_chg and r.pct_chg > 0)
        decline = sum(1 for r in latest_rows if r.pct_chg and r.pct_chg < 0)
        flat = len(latest_rows) - advance - decline
        top_gainers = sorted(
            [r for r in latest_rows if r.pct_chg],
            key=lambda x: x.pct_chg, reverse=True
        )[:5]
        top_losers = sorted(
            [r for r in latest_rows if r.pct_chg],
            key=lambda x: x.pct_chg
        )[:5]

        code_to_name = {s.ts_code: s.name for s in db.query(StockBasic).all()}
    else:
        advance = decline = flat = 0
        top_gainers = top_losers = []
        code_to_name = {}

    return {
        "total_stocks": total_stocks,
        "total_daily_rows": total_daily,
        "latest_date": str(latest_date) if latest_date else None,
        "advance": advance,
        "decline": decline,
        "flat": flat,
        "top_gainers": [
            {"ts_code": r.ts_code, "name": code_to_name.get(r.ts_code, ""), "pct_chg": round(r.pct_chg, 2), "close": r.close}
            for r in top_gainers
        ],
        "top_losers": [
            {"ts_code": r.ts_code, "name": code_to_name.get(r.ts_code, ""), "pct_chg": round(r.pct_chg, 2), "close": r.close}
            for r in top_losers
        ],
    }


@router.get("/{ts_code}/info")
def get_stock_info(ts_code: str, db: Session = Depends(get_db)):
    """股票基本信息 + 最新行情快照"""
    from backend.models.stock_basic import StockBasic
    from backend.models.stock_daily import StockDaily

    stock = db.query(StockBasic).filter_by(ts_code=ts_code).first()
    if not stock:
        raise HTTPException(404, f"未找到股票 {ts_code}")

    latest = db.query(StockDaily).filter_by(ts_code=ts_code)\
        .order_by(desc(StockDaily.trade_date)).first()

    # 计算5日、20日涨跌
    rows_20 = db.query(StockDaily).filter_by(ts_code=ts_code)\
        .order_by(desc(StockDaily.trade_date)).limit(21).all()
    chg5 = chg20 = None
    if len(rows_20) >= 6 and rows_20[0].close and rows_20[5].close:
        chg5 = round((rows_20[0].close / rows_20[5].close - 1) * 100, 2)
    if len(rows_20) >= 21 and rows_20[0].close and rows_20[20].close:
        chg20 = round((rows_20[0].close / rows_20[20].close - 1) * 100, 2)

    return {
        "ts_code": stock.ts_code,
        "name": stock.name,
        "industry": stock.industry or "",
        "market": stock.market or "",
        "latest_date": str(latest.trade_date) if latest else None,
        "close": latest.close if latest else None,
        "open": latest.open if latest else None,
        "high": latest.high if latest else None,
        "low": latest.low if latest else None,
        "pct_chg": round(latest.pct_chg, 2) if latest and latest.pct_chg else None,
        "vol": latest.vol if latest else None,
        "amount": round(latest.amount / 1e8, 2) if latest and latest.amount else None,
        "chg_5d": chg5,
        "chg_20d": chg20,
    }


@router.get("/{ts_code}/kline")
def get_kline(
    ts_code: str,
    limit: int = Query(120, le=500),
    db: Session = Depends(get_db),
):
    """K线数据（ECharts格式）"""
    from backend.models.stock_daily import StockDaily

    rows = db.query(StockDaily).filter_by(ts_code=ts_code)\
        .order_by(desc(StockDaily.trade_date)).limit(limit).all()
    rows = list(reversed(rows))

    if not rows:
        raise HTTPException(404, f"未找到 {ts_code} 的行情数据")

    dates = [str(r.trade_date) for r in rows]
    # ECharts candlestick: [open, close, low, high]
    candles = [[r.open, r.close, r.low, r.high] for r in rows]
    volumes = [r.vol or 0 for r in rows]
    closes = [r.close for r in rows]

    # 计算MA5/MA10/MA20
    def calc_ma(data, n):
        result = []
        for i in range(len(data)):
            if i < n - 1:
                result.append(None)
            else:
                result.append(round(sum(data[i-n+1:i+1]) / n, 3))
        return result

    return {
        "dates": dates,
        "candles": candles,
        "volumes": volumes,
        "ma5": calc_ma(closes, 5),
        "ma10": calc_ma(closes, 10),
        "ma20": calc_ma(closes, 20),
    }


@router.get("/{ts_code}/daily")
def get_daily_quotes(
    ts_code: str,
    start_date: Optional[str] = Query(None),
    limit: int = Query(120, le=500),
    db: Session = Depends(get_db),
):
    """日线行情列表"""
    from backend.models.stock_daily import StockDaily
    query = db.query(StockDaily).filter_by(ts_code=ts_code).order_by(desc(StockDaily.trade_date))
    if start_date:
        from datetime import datetime
        query = query.filter(StockDaily.trade_date >= datetime.strptime(start_date, "%Y%m%d").date())
    rows = query.limit(limit).all()
    if not rows:
        raise HTTPException(404, f"未找到 {ts_code} 的行情数据")
    return [
        {"trade_date": str(r.trade_date), "open": r.open, "high": r.high,
         "low": r.low, "close": r.close, "vol": r.vol, "amount": r.amount, "pct_chg": r.pct_chg}
        for r in reversed(rows)
    ]


@router.get("/{ts_code}/technical")
def get_technical(ts_code: str, db: Session = Depends(get_db)):
    """技术面信号分析"""
    from backend.models.stock_daily import StockDaily
    rows = db.query(StockDaily).filter_by(ts_code=ts_code)\
        .order_by(StockDaily.trade_date.asc()).limit(120).all()
    if len(rows) < 60:
        raise HTTPException(404, f"{ts_code} 数据不足60条")
    df = pd.DataFrame([{
        "close": r.close, "open": r.open, "high": r.high,
        "low": r.low, "volume": r.vol or 0,
    } for r in rows])
    report = tech_analyzer.analyze(df)
    return report.to_dict()


@router.get("/{ts_code}/fundamental")
def get_fundamental(ts_code: str):
    """基本面体检（AKShare实时）"""
    try:
        data = feed.get_financial_indicator(symbol=ts_code.split(".")[0])
        if data is None or data.empty:
            raise HTTPException(404, f"未找到 {ts_code} 的财务数据")
        row = data.iloc[-1].to_dict()
        row["ts_code"] = ts_code
        return fund_analyzer.analyze(row).to_dict()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"获取基本面数据失败: {e}")


@router.get("/market/sentiment")
def get_market_sentiment():
    """今日市场情绪评分"""
    score = sentiment_analyzer.calculate_and_save_today()
    if score is None:
        raise HTTPException(503, "市场情绪数据获取失败")
    return score.to_dict()



@router.get("/{ts_code}/daily")
def get_daily_quotes(
    ts_code: str,
    start_date: Optional[str] = Query(None, description="起始日期 YYYYMMDD"),
    limit: int = Query(120, le=500),
    db: Session = Depends(get_db),
):
    """获取个股日线行情（优先读数据库）"""
    from backend.models.stock_daily import StockDaily
    query = db.query(StockDaily).filter_by(ts_code=ts_code).order_by(StockDaily.trade_date.desc())
    if start_date:
        from datetime import datetime
        query = query.filter(StockDaily.trade_date >= datetime.strptime(start_date, "%Y%m%d").date())
    rows = query.limit(limit).all()

    if not rows:
        raise HTTPException(404, f"未找到 {ts_code} 的行情数据，请先运行数据初始化")

    return [
        {
            "trade_date": str(r.trade_date),
            "open": r.open, "high": r.high, "low": r.low, "close": r.close,
            "vol": r.vol, "amount": r.amount, "pct_chg": r.pct_chg,
        }
        for r in reversed(rows)
    ]


@router.get("/{ts_code}/technical")
def get_technical(ts_code: str, db: Session = Depends(get_db)):
    """技术面信号分析（从数据库读取行情）"""
    from backend.models.stock_daily import StockDaily
    rows = db.query(StockDaily).filter_by(ts_code=ts_code)\
        .order_by(StockDaily.trade_date.asc()).limit(120).all()

    if len(rows) < 60:
        raise HTTPException(404, f"{ts_code} 历史数据不足60条，无法分析")

    df = pd.DataFrame([{
        "close": r.close, "open": r.open, "high": r.high,
        "low": r.low, "volume": r.vol or 0,
    } for r in rows])

    report = tech_analyzer.analyze(df)
    return report.to_dict()


@router.get("/{ts_code}/fundamental")
def get_fundamental(ts_code: str):
    """基本面体检报告（实时从AKShare拉取）"""
    try:
        data = feed.get_financial_indicator(symbol=ts_code.split(".")[0])
        if data is None or data.empty:
            raise HTTPException(404, f"未找到 {ts_code} 的财务数据")
        row = data.iloc[-1].to_dict()
        row["ts_code"] = ts_code
        report = fund_analyzer.analyze(row)
        return report.to_dict()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"获取基本面数据失败: {str(e)}")


@router.get("/market/sentiment")
def get_market_sentiment():
    """今日市场情绪评分"""
    score = sentiment_analyzer.calculate_and_save_today()
    if score is None:
        raise HTTPException(503, "市场情绪数据获取失败")
    return score.to_dict()


@router.get("/{ts_code}/news")
def get_stock_news(ts_code: str):
    """股票新闻（东方财富）"""
    import akshare as ak
    symbol = ts_code.split('.')[0]
    try:
        df = ak.stock_news_em(symbol=symbol)
        if df is None or df.empty:
            return []
        result = []
        for _, row in df.head(20).iterrows():
            result.append({
                "title": str(row.get("新闻标题", "")),
                "publish_time": str(row.get("发布时间", "")),
                "source": str(row.get("文章来源", "")),
                "url": str(row.get("新闻链接", "")),
            })
        return result
    except Exception:
        return []


@router.get("/{ts_code}/prediction")
def get_prediction(ts_code: str, db: Session = Depends(get_db)):
    """趋势预测（线性回归 + 95%置信区间）"""
    import numpy as np
    from datetime import date, timedelta
    from backend.models.stock_daily import StockDaily

    rows = (
        db.query(StockDaily)
        .filter_by(ts_code=ts_code)
        .order_by(desc(StockDaily.trade_date))
        .limit(60)
        .all()
    )
    rows = list(reversed(rows))

    if len(rows) < 30:
        raise HTTPException(404, f"{ts_code} 历史数据不足30条，无法预测")

    history_dates = [str(r.trade_date) for r in rows]
    history_closes = [round(r.close, 2) for r in rows]

    n = len(history_closes)
    x = np.arange(n)
    y = np.array(history_closes, dtype=float)

    # 线性回归
    coeffs = np.polyfit(x, y, 1)
    slope = float(coeffs[0])

    # R² 拟合度
    y_pred_hist = np.polyval(coeffs, x)
    ss_res = np.sum((y - y_pred_hist) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r_squared = round(float(1 - ss_res / ss_tot) if ss_tot != 0 else 0.0, 2)

    # 历史日收益率标准差（波动率）
    daily_returns = np.diff(y) / y[:-1]
    std = float(np.std(daily_returns)) if len(daily_returns) > 0 else 0.0

    # 生成未来15个交易日日期（跳过周末）
    last_date = rows[-1].trade_date
    pred_dates = []
    current = last_date
    while len(pred_dates) < 15:
        current = current + timedelta(days=1)
        if current.weekday() not in (5, 6):
            pred_dates.append(str(current))

    # 预测收盘价及95%置信区间
    pred_closes = []
    pred_upper = []
    pred_lower = []
    for i in range(len(pred_dates)):
        x_future = n + i
        pred_val = round(float(np.polyval(coeffs, x_future)), 2)
        margin = round(float(1.96 * std * pred_val), 2)
        pred_closes.append(pred_val)
        pred_upper.append(round(pred_val + margin, 2))
        pred_lower.append(round(pred_val - margin, 2))

    # 趋势判断
    last_price = y[-1]
    slope_pct = slope / last_price if last_price else 0.0
    if slope_pct > 0.0005:
        trend = "上行"
    elif slope_pct < -0.0005:
        trend = "下行"
    else:
        trend = "横盘"

    return {
        "history_dates": history_dates,
        "history_closes": history_closes,
        "pred_dates": pred_dates,
        "pred_closes": pred_closes,
        "pred_upper": pred_upper,
        "pred_lower": pred_lower,
        "slope": round(slope, 4),
        "r_squared": r_squared,
        "trend": trend,
    }


@router.get("/{ts_code}/report")
def get_research_report(ts_code: str, db: Session = Depends(get_db)):
    """
    综合研报：K线数据 + 买卖点标注 + 操作建议 + 趋势预测 + 最新新闻
    一个接口返回分析页所需全部数据
    """
    from backend.models.stock_daily import StockDaily
    from backend.models.stock_basic import StockBasic
    from backend.services.analysis.research import ResearchReportService
    import numpy as np
    import akshare as ak
    from datetime import date, timedelta

    # 基础信息
    stock = db.query(StockBasic).filter_by(ts_code=ts_code).first()
    if not stock:
        raise HTTPException(404, f"未找到股票 {ts_code}")

    # 日线数据（120根）
    rows = db.query(StockDaily).filter_by(ts_code=ts_code)\
        .order_by(StockDaily.trade_date.asc()).limit(120).all()
    if len(rows) < 30:
        raise HTTPException(404, f"{ts_code} 历史数据不足，无法生成研报")

    df = pd.DataFrame([{
        "trade_date": str(r.trade_date),
        "open": r.open, "high": r.high, "low": r.low,
        "close": r.close, "volume": r.vol or 0,
    } for r in rows])

    closes = df["close"].values
    latest = rows[-1]

    # K线格式
    dates = df["trade_date"].tolist()
    candles = [[r.open, r.close, r.low, r.high] for r in rows]
    volumes = [r.vol or 0 for r in rows]

    def calc_ma(data, n):
        result = []
        for i in range(len(data)):
            result.append(round(sum(data[max(0,i-n+1):i+1]) / min(i+1, n), 3))
        return result

    # 研报核心分析
    svc = ResearchReportService()
    report = svc.generate_report(ts_code, df)

    # 趋势预测（复用已有逻辑）
    pred_data = None
    try:
        n = len(closes)
        x = np.arange(n)
        slope, intercept = np.polyfit(x, closes, 1)
        y_pred_hist = slope * x + intercept
        ss_res = np.sum((closes - y_pred_hist) ** 2)
        ss_tot = np.sum((closes - np.mean(closes)) ** 2)
        r2 = round(1 - ss_res / ss_tot, 3) if ss_tot > 0 else 0
        daily_rets = np.diff(closes) / closes[:-1]
        std = float(np.std(daily_rets))
        last_price = float(closes[-1])
        last_date = date.fromisoformat(dates[-1])
        pred_dates, pred_closes, pred_upper, pred_lower = [], [], [], []
        d = last_date
        for i in range(1, 20):
            d += timedelta(days=1)
            while d.weekday() in (5, 6):
                d += timedelta(days=1)
            if len(pred_dates) >= 15:
                break
            pred_val = round(intercept + slope * (n + i), 2)
            ci = round(1.96 * std * pred_val, 2)
            pred_dates.append(str(d))
            pred_closes.append(pred_val)
            pred_upper.append(round(pred_val + ci, 2))
            pred_lower.append(round(pred_val - ci, 2))
        pred_data = {
            "pred_dates": pred_dates, "pred_closes": pred_closes,
            "pred_upper": pred_upper, "pred_lower": pred_lower,
            "trend": "上行" if slope / last_price > 0.0005 else "下行" if slope / last_price < -0.0005 else "横盘",
            "r_squared": r2,
        }
    except Exception:
        pass

    # 最新新闻
    news = []
    try:
        symbol = ts_code.split(".")[0]
        news_df = ak.stock_news_em(symbol=symbol)
        col_map = {"新闻标题": "title", "发布时间": "publish_time", "文章来源": "source", "新闻链接": "url"}
        news_df = news_df.rename(columns=col_map)
        for _, row in news_df.head(10).iterrows():
            news.append({
                "title": str(row.get("title", "")),
                "publish_time": str(row.get("publish_time", "")),
                "source": str(row.get("source", "")),
                "url": str(row.get("url", "")),
            })
    except Exception:
        pass

    return {
        "stock": {
            "ts_code": stock.ts_code, "name": stock.name,
            "industry": stock.industry or "", "market": stock.market or "",
            "close": latest.close, "open": latest.open, "high": latest.high, "low": latest.low,
            "pct_chg": round(latest.pct_chg, 2) if latest.pct_chg else None,
            "vol": latest.vol,
            "amount": round(latest.amount / 1e8, 2) if latest.amount else None,
            "latest_date": str(latest.trade_date),
        },
        "kline": {
            "dates": dates, "candles": candles, "volumes": volumes,
            "ma5": calc_ma(list(closes), 5),
            "ma10": calc_ma(list(closes), 10),
            "ma20": calc_ma(list(closes), 20),
        },
        "analysis": report,
        "prediction": pred_data,
        "news": news,
    }
