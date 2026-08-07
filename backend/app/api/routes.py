"""Dashboard 数据接口。"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import func

from app.db import get_session
from app.engine.backtest import default_agents
from app.models import Decision, NavSnapshot, Order, PositionSnapshot
from app.schemas import AgentInfo, DashboardSummary, DecisionOut, NavOut, OrderOut, PositionOut

router = APIRouter(prefix="/api")

# ---- 简易内存缓存：数据一天只变一次（cron 每日更新），TTL 60s 足够 ----
_CACHE: Dict[str, tuple] = {}
CACHE_TTL = 60.0


def cached(key: str, fn):
    now = time.time()
    ent = _CACHE.get(key)
    if ent and now - ent[0] < CACHE_TTL:
        return ent[1]
    val = fn()
    _CACHE[key] = (now, val)
    return val


def _agent_meta() -> List[AgentInfo]:
    return [AgentInfo(**a.meta()) for a in default_agents()]


@router.get("/agents", response_model=List[AgentInfo])
def agents() -> List[AgentInfo]:
    return _agent_meta()


@router.get("/nav", response_model=List[NavOut])
def nav() -> List[NavOut]:
    with get_session() as db:
        rows = db.query(NavSnapshot).order_by(NavSnapshot.trade_date).all()
    return [NavOut(agent_id=r.agent_id, trade_date=r.trade_date, cash=r.cash,
                    holdings_value=r.holdings_value, total_value=r.total_value,
                    daily_return=r.daily_return or 0.0, cumulative_return=r.cumulative_return or 0.0,
                    turnover=r.turnover or 0.0) for r in rows]


@router.get("/positions/latest", response_model=Dict[str, List[PositionOut]])
def positions_latest() -> Dict[str, List[PositionOut]]:
    with get_session() as db:
        subq = (db.query(PositionSnapshot.agent_id, func.max(PositionSnapshot.trade_date).label("d"))
                 .group_by(PositionSnapshot.agent_id).subquery())
        rows = (db.query(PositionSnapshot)
                 .join(subq, (PositionSnapshot.agent_id == subq.c.agent_id) &
                        (PositionSnapshot.trade_date == subq.c.d))
                 .all())
    out: Dict[str, List[PositionOut]] = defaultdict(list)
    for r in rows:
        out[r.agent_id].append(PositionOut(agent_id=r.agent_id, trade_date=r.trade_date, code=r.code,
                                             shares=r.shares, price=r.price, value=r.value, weight=r.weight))
    for k in out:
        out[k] = sorted(out[k], key=lambda x: -x.value)
    return dict(out)


@router.get("/decisions/latest", response_model=Dict[str, DecisionOut])
def decisions_latest() -> Dict[str, DecisionOut]:
    with get_session() as db:
        subq = (db.query(Decision.agent_id, func.max(Decision.trade_date).label("d"))
                 .group_by(Decision.agent_id).subquery())
        rows = (db.query(Decision)
                 .join(subq, (Decision.agent_id == subq.c.agent_id) & (Decision.trade_date == subq.c.d))
                 .all())
    return {r.agent_id: DecisionOut(agent_id=r.agent_id, trade_date=r.trade_date, summary=r.summary, llm_text=r.llm_text,
                                     n_buys=r.n_buys, n_sells=r.n_sells, cash_ratio=r.cash_ratio)
            for r in rows}


@router.get("/orders/latest", response_model=Dict[str, List[OrderOut]])
def orders_latest(limit: int = 12) -> Dict[str, List[OrderOut]]:
    with get_session() as db:
        latest_by_agent = (db.query(Order.agent_id, func.max(Order.trade_date).label("d"))
                            .group_by(Order.agent_id).subquery())
        rows = (db.query(Order)
                 .join(latest_by_agent, (Order.agent_id == latest_by_agent.c.agent_id) &
                        (Order.trade_date == latest_by_agent.c.d))
                 .order_by(Order.agent_id, Order.trade_date.desc())
                 .all())
    out: Dict[str, List[OrderOut]] = defaultdict(list)
    for r in rows:
        out[r.agent_id].append(OrderOut(agent_id=r.agent_id, trade_date=r.trade_date, code=r.code,
                                          side=r.side, shares=r.shares, price=r.price, value=r.value,
                                          cost=r.cost, reason=r.reason))
    for k in out:
        out[k] = out[k][:limit]
    return dict(out)


@router.get("/agent/{agent_id}")
def agent_detail(agent_id: str, decisions: int = 30, orders: int = 30):
    """单个大师详情：净值序列 + 风险统计 + 持仓 + 决策/订单流。"""
    return cached(f"agent:{agent_id}:{decisions}:{orders}",
                  lambda: _agent_detail_impl(agent_id, decisions, orders))


def _agent_detail_impl(agent_id: str, decisions: int, orders: int):
    import math

    metas = {a.id: a for a in default_agents()}
    if agent_id not in metas:
        raise HTTPException(status_code=404, detail=f"unknown agent {agent_id}")

    with get_session() as db:
        nav_rows = (db.query(NavSnapshot).filter(NavSnapshot.agent_id == agent_id)
                    .order_by(NavSnapshot.trade_date).all())
        if not nav_rows:
            raise HTTPException(status_code=404, detail="尚无数据")
        latest_date = nav_rows[-1].trade_date

        pos_rows = (db.query(PositionSnapshot)
                    .filter(PositionSnapshot.agent_id == agent_id,
                            PositionSnapshot.trade_date == latest_date)
                    .order_by(PositionSnapshot.value.desc()).all())
        dec_rows = (db.query(Decision).filter(Decision.agent_id == agent_id)
                    .order_by(Decision.trade_date.desc()).limit(decisions).all())
        ord_rows = (db.query(Order).filter(Order.agent_id == agent_id)
                    .order_by(Order.trade_date.desc(), Order.id.desc()).limit(orders).all())
        from app.models import Asset
        asset_rows = db.query(Asset).all()

    rets = [r.daily_return or 0.0 for r in nav_rows]
    n = len(rets)
    total_ret = nav_rows[-1].total_value / (nav_rows[0].total_value / (1 + (nav_rows[0].daily_return or 0))) - 1
    ann_ret = (1 + total_ret) ** (252 / max(n, 1)) - 1
    mean = sum(rets) / n
    var = sum((r - mean) ** 2 for r in rets) / max(n - 1, 1)
    ann_vol = math.sqrt(var) * math.sqrt(252)
    sharpe = (ann_ret - 0.02) / ann_vol if ann_vol > 0 else 0.0
    # 最大回撤
    peak = -1e18
    maxdd = 0.0
    for r in nav_rows:
        peak = max(peak, r.total_value)
        maxdd = min(maxdd, r.total_value / peak - 1)
    win_rate = sum(1 for r in rets if r > 0) / n
    avg_turnover = sum(r.turnover or 0 for r in nav_rows) / n

    return {
        "agent": AgentInfo(**metas[agent_id].meta()),
        "latest_date": latest_date,
        "nav": [[str(r.trade_date), r.total_value, r.cumulative_return or 0.0] for r in nav_rows],
        "stats": {
            "total_value": nav_rows[-1].total_value,
            "total_return": total_ret,
            "ann_return": ann_ret,
            "ann_vol": ann_vol,
            "sharpe": sharpe,
            "max_drawdown": maxdd,
            "win_rate": win_rate,
            "avg_turnover": avg_turnover,
            "n_days": n,
            "cash": nav_rows[-1].cash,
            "cash_ratio": nav_rows[-1].cash / nav_rows[-1].total_value,
        },
        "holdings": [PositionOut(agent_id=r.agent_id, trade_date=r.trade_date, code=r.code,
                                 shares=r.shares, price=r.price, value=r.value, weight=r.weight)
                     for r in pos_rows],
        "decisions": [DecisionOut(agent_id=r.agent_id, trade_date=r.trade_date, summary=r.summary, llm_text=r.llm_text,
                                  n_buys=r.n_buys, n_sells=r.n_sells, cash_ratio=r.cash_ratio)
                      for r in dec_rows],
        "orders": [OrderOut(agent_id=r.agent_id, trade_date=r.trade_date, code=r.code,
                            side=r.side, shares=r.shares, price=r.price, value=r.value,
                            cost=r.cost, reason=r.reason)
                   for r in ord_rows],
        "names": {a.code: a.name for a in asset_rows},
        "forecast": _forecast_block(agent_id),
    }


def _forecast_block(agent_id: str):
    from app import forecast as fc
    p = fc.latest_prediction(agent_id)
    acc = fc.accuracy(agent_id)
    if p is None:
        return {"prediction": None, "accuracy": acc}
    return {
        "prediction": {
            "trade_date": str(p.trade_date),
            "subject": p.subject,
            "horizon_days": p.horizon_days,
            "direction": p.direction,
            "target_pct": p.target_pct,
            "probability": p.probability,
            "reasoning": p.reasoning,
            "actual_pct": p.actual_pct,
            "hit": p.hit,
        },
        "accuracy": acc,
    }


class AskRequest(BaseModel):
    question: str
    history: List[dict] = []


@router.post("/agent/{agent_id}/ask")
def ask(agent_id: str, req: AskRequest):
    """问大师：LLM 以大师口吻、锚定真实账户数据回答。"""
    from app import llm as llm_mod

    metas = {a.id: a for a in default_agents()}
    if agent_id not in metas:
        raise HTTPException(status_code=404, detail=f"unknown agent {agent_id}")
    q = (req.question or "").strip()
    if not q or len(q) > 500:
        raise HTTPException(status_code=400, detail="question 为空或过长")
    if not llm_mod.is_configured():
        raise HTTPException(status_code=503, detail="LLM 未配置")

    detail = _agent_detail_impl(agent_id, 1, 0)
    s = detail["stats"]
    ctx = {
        "date": str(detail["latest_date"]),
        "total_value": s["total_value"],
        "cum_return": s["total_return"],
        "ann_return": s["ann_return"],
        "sharpe": s["sharpe"],
        "max_drawdown": s["max_drawdown"],
        "win_rate": s["win_rate"],
        "cash_ratio": s["cash_ratio"],
        "holdings": [{"name": detail["names"].get(h.code, h.code), "weight": h.weight}
                     for h in detail["holdings"][:8]],
        "latest_commentary": (detail["decisions"][0].llm_text or detail["decisions"][0].summary)
        if detail["decisions"] else "",
    }
    answer = None
    news_block = ""
    try:
        from app import news as news_mod
        from app import stock_lookup as lookup

        # 1) 问题中若含具体股票（A股/港股/美股，无论是否持仓），查实时行情+新闻+量化估值锚
        blocks = []
        hit = lookup.find_stock_anywhere(q)
        if hit:
            market, code, name = hit
            in_port = any(h.get("name") == name or h.get("name") == code
                          for h in ctx.get("holdings", []))
            if market == "a":
                brief = lookup.get_stock_brief(code, name)
                blocks.append(lookup.format_brief_block(brief, in_port))
                anchor = lookup.compute_valuation_anchor_safe(code, name)
                if anchor:
                    blocks.append(anchor)
            else:
                brief = lookup.get_market_brief(code, name, market)
                blocks.append(lookup.format_market_brief_block(brief, in_port))
        # 2) Tavily 实时搜索兜底/补充
        news = news_mod.search_news(q, max_results=4)
        tavily_block = news_mod.format_news_block(news)
        if tavily_block:
            blocks.append(tavily_block)
        news_block = "\n\n".join(blocks)
    except Exception:
        news_block = ""
    answer = llm_mod.ask_master(agent_id, metas[agent_id].name, q, req.history or [], ctx,
                                news_block=news_block)
    if answer is None:
        raise HTTPException(status_code=503, detail="大师暂时失联，稍后再问")
    return {"answer": answer}


@router.get("/dashboard", response_model=DashboardSummary)
def dashboard() -> DashboardSummary:
    return cached("dashboard", _dashboard_impl)
def _dashboard_impl() -> DashboardSummary:
    with get_session() as db:
        nav_rows = db.query(NavSnapshot).order_by(NavSnapshot.trade_date).all()
        if not nav_rows:
            raise HTTPException(status_code=404, detail="尚无回测数据，请先运行 scripts/run_backtest.py")

        latest_date = max(r.trade_date for r in nav_rows)

        # 时间序列：date -> {agent_id: total_value}
        ts: Dict[str, Dict[str, float]] = defaultdict(dict)
        for r in nav_rows:
            ts[str(r.trade_date)][r.agent_id] = r.total_value

        # 最新每 agent 数值
        total_values: Dict[str, float] = {}
        cum_returns: Dict[str, float] = {}
        daily_returns: Dict[str, float] = {}
        for r in nav_rows:
            if r.trade_date == latest_date:
                total_values[r.agent_id] = r.total_value
                cum_returns[r.agent_id] = r.cumulative_return or 0.0
                daily_returns[r.agent_id] = r.daily_return or 0.0

        # 最新持仓
        pos_rows = (db.query(PositionSnapshot)
                      .filter(PositionSnapshot.trade_date == latest_date).all())
        from app.models import Asset
        asset_rows = db.query(Asset).all()
        holdings: Dict[str, List[PositionOut]] = defaultdict(list)
        for r in pos_rows:
            holdings[r.agent_id].append(PositionOut(agent_id=r.agent_id, trade_date=r.trade_date,
                                                      code=r.code, shares=r.shares, price=r.price,
                                                      value=r.value, weight=r.weight))
        for k in holdings:
            holdings[k] = sorted(holdings[k], key=lambda x: -x.value)

        # 最新决策
        dec_rows = (db.query(Decision).filter(Decision.trade_date == latest_date).all())
        decisions: Dict[str, DecisionOut] = {
            r.agent_id: DecisionOut(agent_id=r.agent_id, trade_date=r.trade_date, summary=r.summary, llm_text=r.llm_text,
                                     n_buys=r.n_buys, n_sells=r.n_sells, cash_ratio=r.cash_ratio)
            for r in dec_rows
        }

    # nav 曲线：按日期升序的列表，列顺序与 _agent_meta() 一致（前端按此映射）
    agent_ids = [a.id for a in _agent_meta()]
    nav_series: List[list] = []
    for d in sorted(ts.keys()):
        row = [d]
        for aid in agent_ids:
            row.append(ts[d].get(aid))
        nav_series.append(row)

    return DashboardSummary(
        agents=_agent_meta(),
        latest_date=latest_date,
        nav=nav_series,
        holdings=dict(holdings),
        decisions=decisions,
        total_values=total_values,
        cum_returns=cum_returns,
        daily_returns=daily_returns,
        names={a.code: a.name for a in asset_rows},
    )