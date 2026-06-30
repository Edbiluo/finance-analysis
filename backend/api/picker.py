"""
选股 API 路由
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from backend.core.database import get_db
from backend.services.stock_picker.screener import StockScreener
from backend.services.stock_picker.scorer import ComprehensiveScorer

router = APIRouter()
screener = StockScreener()
scorer = ComprehensiveScorer()


@router.get("/screen")
def screen_stocks(
    top_n: int = Query(20, le=100, description="返回Top N只股票"),
    db: Session = Depends(get_db),
):
    """
    多因子智能选股
    返回综合评分Top N的股票（基本面40分+技术面30分+情绪面30分）
    """
    from backend.models.stock_basic import StockBasic
    all_stocks = db.query(StockBasic).filter_by(status="L").all()
    stock_list = [{"ts_code": s.ts_code, "name": s.name, "list_date": str(s.list_date)} for s in all_stocks]

    # 初筛（去除ST/次新/停牌等）
    filtered = screener.filter(stock_list)

    # TODO: 拉取因子数据并计算评分（完整实现需对接数据库中的因子数据）
    return {
        "total": len(filtered),
        "top_n": top_n,
        "message": "选股功能需先完成数据初始化（运行 python -m backend.tasks.jobs --init）",
        "stocks": filtered[:top_n],
    }


@router.get("/score/{ts_code}")
def get_stock_score(ts_code: str, db: Session = Depends(get_db)):
    """获取单只股票的综合评分详情"""
    from backend.models.stock_score import StockScore
    score = db.query(StockScore).filter_by(ts_code=ts_code).order_by(
        StockScore.score_date.desc()
    ).first()
    if not score:
        return {"message": f"{ts_code} 暂无评分数据，请先运行选股任务"}
    return {
        "ts_code": score.ts_code,
        "score_date": str(score.score_date),
        "fundamental_score": score.fundamental_score,
        "technical_score": score.technical_score,
        "sentiment_score": score.sentiment_score,
        "total_score": score.total_score,
        "rank": score.rank,
        "rating": score.rating,
    }
