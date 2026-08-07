"""大师量化预测：真实信号 + 历史条件统计 + LLM 风格化输出 + 到期验证。

流程（每日收盘后）：
1. 对预测标的（沪深300/创业板指）计算量化特征：动量/趋势/RSI/波动/均线乖离
2. 在历史中找"同类信号"的日子，统计其后 20 日收益分布（base rate）
3. 特征 + 统计喂给 LLM，严格人设输出 JSON：方向/目标幅度/概率/理由
4. 入库；已到期预测用实际涨跌判胜负，累计命中率
"""
from __future__ import annotations

import json
import logging
import os
from datetime import date as date_t
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from app.agents.indicators import ma, ret_ndays, rsi, trend_score, vol_annual
from app.db import get_session
from app.models import Prediction

log = logging.getLogger("invesmaster.forecast")

HORIZON = 20                      # 预测期限：未来 20 个交易日
SUBJECT = {                         # 每位大师的预测标的
    "dalio": ("510300", "沪深300"),
    "buffett": ("510300", "沪深300"),
    "soros": ("510300", "沪深300"),
    "wood": ("159915", "创业板指"),
}


# -------------------------------------------------------------------- #
# 1) 量化特征
# -------------------------------------------------------------------- #
def compute_features(close: pd.Series) -> Optional[Dict]:
    if len(close) < 130:
        return None
    m20, m60, m120 = ma(close, 20), ma(close, 60), ma(close, 120)
    last = float(close.iloc[-1])
    return {
        "momentum_20d": ret_ndays(close, 20),
        "momentum_60d": ret_ndays(close, 60),
        "trend_score": trend_score(close),
        "rsi14": rsi(close, 14),
        "vol_ann": vol_annual(close, 60),
        "bias_ma20": (last / m20 - 1) if m20 else None,
        "bias_ma60": (last / m60 - 1) if m60 else None,
        "bias_ma120": (last / m120 - 1) if m120 else None,
    }


def _state_key(f: Dict) -> str:
    """把连续特征离散成"信号状态"，用于在历史中找同类。"""
    ts = f["trend_score"] or 0
    r = f["rsi14"] or 50
    trend_bin = "up" if ts > 0.2 else ("down" if ts < -0.2 else "flat")
    rsi_bin = "hot" if r > 70 else ("cold" if r < 35 else "mid")
    return f"{trend_bin}_{rsi_bin}"


# -------------------------------------------------------------------- #
# 2) 历史条件统计（base rate）
# -------------------------------------------------------------------- #
def conditional_stats(close: pd.Series, horizon: int = HORIZON) -> Optional[Dict]:
    """对当前信号状态，统计历史上同类状态后 horizon 日的收益分布。"""
    if len(close) < 260:
        return None
    cur = compute_features(close)
    if cur is None:
        return None
    cur_key = _state_key(cur)

    fwd: List[float] = []
    n = len(close)
    for i in range(130, n - horizon):
        window = close.iloc[: i + 1]
        f = compute_features(window)
        if f is None:
            continue
        if _state_key(f) == cur_key:
            fwd.append(float(close.iloc[i + horizon] / close.iloc[i] - 1))
    if len(fwd) < 8:
        return None
    arr = np.array(fwd)
    return {
        "state": cur_key,
        "samples": len(arr),
        "mean": float(arr.mean()),
        "median": float(np.median(arr)),
        "win_rate": float((arr > 0).mean()),
        "p25": float(np.percentile(arr, 25)),
        "p75": float(np.percentile(arr, 75)),
    }


# -------------------------------------------------------------------- #
# 3) LLM 预测生成
# -------------------------------------------------------------------- #
PRED_SYSTEM = """{persona}
现在是收盘后的策略会。基于下面的【量化信号】与【历史统计】，对 {subject_name} 未来 {horizon} 个交易日做出预测。

要求：
1. 严格只输出一个 JSON 对象，不要任何其他文字：
{{"direction": "up|down|flat", "target_pct": <未来{horizon}日目标涨跌幅，数字，如 5.0 或 -3.5>, "probability": <你对该方向的主观概率，0-100 的整数>, "reasoning": "<50-90字，以你的口吻解释判断，必须引用信号或统计中的具体数字>"}}
2. direction 定义：up=预期上涨、down=预期下跌、flat=预期震荡（|涨跌幅|<2%）
3. 预测要与你的投资哲学一致——但【必须给出具体数字】，不许说"无法预测"（这是娱乐预测，大胆给）
4. 历史统计是同类信号状态下的真实 base rate，可作为概率锚点，但你可以根据自己的哲学上调或下调
"""

FORECAST_STYLE = {
    "dalio": "你可以不给点预测，但必须给情景分布：基准/乐观/悲观三种情景的概率与幅度（target_pct 填基准情景，reasoning 里写全三情景）。",
    "buffett": "你公开声称不预测市场，但今天破例玩一次：用'称重机'逻辑给方向，probability 给保守一些，reasoning 里可自嘲。",
    "soros": "给最锋利的方向性判断：如果信号指向趋势成立，probability 可以给到 65-80；并说明什么信号出现就证明你错了。",
    "wood": "给最激进的目标：只要成长信号不差，direction 默认 up，target_pct 要体现指数级思维，probability 60-75。",
}


def generate_prediction(agent_id: str, agent_name: str, subject_name: str,
                        close: pd.Series) -> Optional[Dict]:
    from app import llm as llm_mod
    if not llm_mod.is_configured():
        return None
    feats = compute_features(close)
    stats = conditional_stats(close)
    if feats is None:
        return None

    sig_lines = [
        "【量化信号（当前值）】",
        f"20日动量 {feats['momentum_20d'] * 100:+.1f}%｜60日动量 {feats['momentum_60d'] * 100:+.1f}%"
        if feats["momentum_20d"] is not None else "",
        f"趋势强度 {feats['trend_score']:+.2f}（-1~1）｜RSI14 {feats['rsi14']:.0f}｜"
        f"年化波动 {feats['vol_ann'] * 100:.0f}%" if feats.get("trend_score") is not None else "",
        f"乖离率 MA20 {feats['bias_ma20'] * 100:+.1f}%｜MA60 {feats['bias_ma60'] * 100:+.1f}%"
        if feats.get("bias_ma20") is not None else "",
    ]
    if stats:
        sig_lines += [
            f"【历史统计】当前信号状态「{stats['state']}」在历史上出现 {stats['samples']} 次，"
            f"其后 {HORIZON} 日：平均 {stats['mean'] * 100:+.1f}%、中位数 {stats['median'] * 100:+.1f}%、"
            f"胜率 {stats['win_rate'] * 100:.0f}%、四分位 [{stats['p25'] * 100:+.1f}%, {stats['p75'] * 100:+.1f}%]",
        ]
    else:
        sig_lines.append("【历史统计】样本不足，无同类信号统计。")

    system = PRED_SYSTEM.format(
        persona=llm_mod._persona_block(agent_id, agent_name),
        subject_name=subject_name,
        horizon=HORIZON,
    ) + "\n" + FORECAST_STYLE.get(agent_id, "")

    try:
        obj = None
        for attempt in range(2):
            text = llm_mod._chat(system, "\n".join(sig_lines), max_tokens=320)
            text = text.replace("｛", "{").replace("｝", "}")  # 全角花括号
            i, j = text.find("{"), text.rfind("}")
            if i >= 0 and j > i:
                try:
                    obj = json.loads(text[i: j + 1])
                    break
                except json.JSONDecodeError:
                    pass
            sig_lines.append("上次输出不是合法JSON。请重新输出：只要一个英文半角花括号的JSON对象，不要任何其他文字。")
        if obj is None:
            raise ValueError("LLM 未返回合法JSON")
        direction = str(obj.get("direction", "flat")).lower()
        if direction not in ("up", "down", "flat"):
            direction = "flat"
        return {
            "direction": direction,
            "target_pct": float(obj.get("target_pct", 0.0)),
            "probability": float(min(max(obj.get("probability", 50), 0), 100)),
            "reasoning": str(obj.get("reasoning", ""))[:500],
            "features": feats,
            "stats": stats,
        }
    except Exception as e:  # noqa
        log.warning("预测生成失败 %s: %s", agent_id, e)
        return None


# -------------------------------------------------------------------- #
# 4) 落库 / 到期验证 / 命中率
# -------------------------------------------------------------------- #
def save_prediction(agent_id: str, day: date_t, pred: Dict) -> None:
    code, name = SUBJECT[agent_id]
    with get_session() as db:
        row = (db.query(Prediction)
               .filter(Prediction.agent_id == agent_id, Prediction.trade_date == day).first())
        if row is None:
            row = Prediction(agent_id=agent_id, trade_date=day, subject=name,
                             horizon_days=HORIZON, direction=pred["direction"],
                             target_pct=pred["target_pct"], probability=pred["probability"],
                             reasoning=pred["reasoning"])
            db.add(row)
        else:
            row.direction = pred["direction"]
            row.target_pct = pred["target_pct"]
            row.probability = pred["probability"]
            row.reasoning = pred["reasoning"]
        db.commit()


def score_matured(subject_close: pd.Series) -> int:
    """验证已到期的预测。返回新判定数量。"""
    last_date = subject_close.index[-1].date() if hasattr(subject_close.index[-1], "date") else subject_close.index[-1]
    scored = 0
    with get_session() as db:
        rows = db.query(Prediction).filter(Prediction.hit.is_(None)).all()
        for r in rows:
            idx = pd.Timestamp(r.trade_date)
            pos = subject_close.index.searchsorted(idx)
            if pos >= len(subject_close):
                continue
            end_pos = pos + r.horizon_days
            if end_pos >= len(subject_close):
                continue  # 未到期
            start_p = float(subject_close.iloc[pos])
            end_p = float(subject_close.iloc[end_pos])
            actual = (end_p / start_p - 1) * 100
            r.actual_pct = actual
            if r.direction == "up":
                r.hit = 1 if actual > 0.5 else 0
            elif r.direction == "down":
                r.hit = 1 if actual < -0.5 else 0
            else:
                r.hit = 1 if abs(actual) < 2.0 else 0
            scored += 1
        db.commit()
    return scored


def accuracy(agent_id: str) -> Dict:
    with get_session() as db:
        rows = db.query(Prediction).filter(Prediction.agent_id == agent_id,
                                           Prediction.hit.isnot(None)).all()
        if not rows:
            return {"scored": 0, "hits": 0, "rate": None}
        hits = sum(r.hit for r in rows)
        return {"scored": len(rows), "hits": hits, "rate": hits / len(rows)}


def latest_prediction(agent_id: str) -> Optional[Prediction]:
    with get_session() as db:
        return (db.query(Prediction).filter(Prediction.agent_id == agent_id)
                .order_by(Prediction.trade_date.desc()).first())
