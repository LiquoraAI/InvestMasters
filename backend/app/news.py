"""Tavily 实时新闻检索：让大师"keep updated"。

配置（环境变量）：
  INVEST_TAVILY_KEY   Tavily API key（https://tavily.com 免费档 1000 次/月）
未配置时优雅跳过（返回空列表，不影响主流程）。
"""
from __future__ import annotations

import logging
import os
from typing import Dict, List

import requests

log = logging.getLogger("invesmaster.news")

ENDPOINT = "https://api.tavily.com/search"


def is_configured() -> bool:
    return bool(os.environ.get("INVEST_TAVILY_KEY"))


def search_news(query: str, max_results: int = 4) -> List[Dict]:
    """搜索最新资讯，返回 [{title, content, url, published_date}]。失败/未配置返回 []。"""
    key = os.environ.get("INVEST_TAVILY_KEY")
    if not key:
        return []
    try:
        r = requests.post(
            ENDPOINT,
            json={
                "api_key": key,
                "query": query,
                "topic": "news",
                "max_results": max_results,
                "search_depth": "basic",
                "include_answer": False,
            },
            timeout=20,
        )
        r.raise_for_status()
        out = []
        for item in r.json().get("results", [])[:max_results]:
            out.append({
                "title": item.get("title", ""),
                "content": (item.get("content") or "")[:300],
                "url": item.get("url", ""),
                "published_date": item.get("published_date", ""),
            })
        return out
    except Exception as e:  # noqa
        log.warning("Tavily 检索失败: %s", e)
        return []


def format_news_block(news: List[Dict]) -> str:
    """格式化为注入 prompt 的文本块。"""
    if not news:
        return ""
    lines = ["【最新市场资讯（实时搜索，优先以此为准回答时效性问题）】"]
    for i, n in enumerate(news, 1):
        date = f"（{n['published_date']}）" if n.get("published_date") else ""
        lines.append(f"{i}. {n['title']}{date}：{n['content']}")
    return "\n".join(lines)