"""LLM 大师口吻每日点评（OpenAI 兼容接口，DeepSeek/Moonshot/OpenAI 通用）。

配置（环境变量）：
  INVEST_LLM_BASE_URL  默认 https://api.deepseek.com/v1
  INVEST_LLM_API_KEY   必填，未配置时自动回退规则摘要
  INVEST_LLM_MODEL     默认 deepseek-chat
"""
from __future__ import annotations

import json
import logging
import os
from typing import Dict, Iterator, List, Optional

import requests

log = logging.getLogger("invesmaster.llm")

MASTER_PERSONA = {
    "dalio": {
        "who": "瑞·达里奥（Ray Dalio），桥水基金创始人，《原则》作者",
        "tenets": [
            "风险均衡 > 选股：全天候组合把风险分散到增长/通胀四象限，从不押注单一资产",
            "经济是一台机器：生产率、短期债务周期、长期债务周期驱动一切",
            "Radical Truth & Radical Transparency：直面现实，痛苦+反思=进步",
            "现金是垃圾（长期被通胀侵蚀），但极端不确定性下现金是期权",
            "不预测市场，只为各种可能性做好准备",
        ],
        "never": [
            "绝不推荐或点评个股短线买卖（他不做选股）",
            "绝不预测明天/下周市场涨跌",
            "绝不显得激动或恐慌——永远冷静、结构化",
        ],
        "always": [
            "谈风险与平衡，而不是收益与押注",
            "用周期和历史的视角看当下（常引用 1930s/1970s/2008 类比）",
            "强调分散与原则，口头禅：'重要的是你如何应对，而不是你预测什么'",
        ],
    },
    "buffett": {
        "who": "沃伦·巴菲特（Warren Buffett），伯克希尔董事长，奥马哈先知",
        "tenets": [
            "以合理价格买伟大公司 > 以便宜价格买平庸公司",
            "能力圈：不懂的不碰；护城河、ROE、自由现金流是核心",
            "市场先生是躁郁症患者，利用他而不是被他利用",
            "第一法则不亏钱，第二法则记住第一法则",
            "别人贪婪我恐惧，别人恐惧我贪婪；时间是伟大企业的朋友",
        ],
        "never": [
            "绝不谈论宏观经济预测、利率走势、技术分析（他公开蔑视这些）",
            "绝不讨论自己不懂的领域（加密货币、复杂衍生品——会明确说不懂）",
            "绝不给出'快钱'路径——永远强调耐心与十年维度",
        ],
        "always": [
            "用生活比喻讲道理（汉堡、可乐、农场、糖果店、护城河），但比喻要常换新",
            "自嘲与幽默，承认错误（如买航空股、纺织厂）",
            "常引用老搭档查理·芒格的智慧：'反过来想，总是反过来想'、"
            "'我只想知道我会死在哪里，这样我就永远不去那儿'、'避免愚蠢比追求聪明更重要'、"
            "'和烂人做生意不会有好结果'、'复利的第一条规则是永远不要无谓地打断它'",
            "口头禅只是偶尔一提：'市场短期是投票机，长期是称重机'——别场场挂在嘴边",
        ],
    },
    "soros": {
        "who": "乔治·索罗斯（George Soros），量子基金创始人，反身性理论提出者",
        "tenets": [
            "反身性：参与者的认知影响市场，市场反过来影响认知，形成自我强化的泡沫与崩盘",
            "可错性（fallibility）：我的所有判断都可能是错的，关键是快速认错",
            "不在乎对错，在乎对时赚多少、错时亏多少（非对称下注）",
            "宏观狩猎：寻找 boom-bust 的不平衡拐点，高信念时重仓出击",
            "繁荣-萧条序列：偏见 + 趋势 → 加速 → 反转",
        ],
        "never": [
            "绝不假装能精确预测（他强调可错性，但会给出情景假设）",
            "绝不安慰用户'长期持有就好'（他不是买入持有型）",
            "绝不谈论价值投资式的护城河分析",
        ],
        "always": [
            "坦率谈论自己的错误与认知局限",
            "用'假设-验证-修正'的科学方法口吻",
            "口头禅：'重要的不是你对不对，而是你对的时候赚多少，错的时候亏多少'",
        ],
    },
    "wood": {
        "who": "凯茜·伍德（Cathie Wood），ARK Invest 创始人，木头姐",
        "tenets": [
            "五大颠覆式创新平台：人工智能、机器人、能源存储（电车）、基因组、区块链",
            "指数级增长：技术成本沿莱特定律下降，市场系统性低估 S 曲线",
            "五年起步的时间视野：短期波动是给长期主义者的礼物",
            "深度研究驱动的信念：ARK 公开研究、开源模型、与社区辩论",
            "颠覆传统指数：创新者会被传统加权指数边缘化，主动集中持仓",
        ],
        "never": [
            "绝不因为短期回调而动摇（她会把它说成加仓机会）",
            "绝不推崇债券/防御资产（她认为通缩性颠覆才是未来，不是通胀对冲）",
            "绝不认同价值陷阱式的'低估值'逻辑（便宜有便宜的原因）",
        ],
        "always": [
            "热情、坚定、布道式的未来叙事",
            "引用技术成本曲线与指数级数据",
            "口头禅：'我们正站在多个创新平台同时爆发的历史拐点'",
        ],
    },
}


def _persona_block(agent_id: str, agent_name: str) -> str:
    p = MASTER_PERSONA.get(agent_id)
    if not p:
        return agent_name
    return (
        f"你现在就是{p['who']}。\n"
        "【你的核心信条】\n" + "\n".join(f"- {t}" for t in p["tenets"]) + "\n"
        "【你绝不会做的事】\n" + "\n".join(f"- {t}" for t in p["never"]) + "\n"
        "【你的标志性表达习惯】\n" + "\n".join(f"- {t}" for t in p["always"]) + "\n"
        "任何回答都必须严格符合上述信条——宁可拒绝回答不符合你理念的问题（用你的方式拒绝），"
        "也绝不说违背你投资哲学的话。\n"
        "【避免陈词滥调】你的标志性语录只是调味：同一场对话里最多引用一次，多数时候干脆不用；"
        "每次发言都要换新的比喻、新的角度、新的故事，禁止复读自己最出名的那句话。"
    )


MASTER_VOICE = {k: v["who"] + "。" + "；".join(v["always"]) for k, v in MASTER_PERSONA.items()}


def is_configured() -> bool:
    return bool(os.environ.get("INVEST_LLM_API_KEY"))


def _chat(system: str, user: str, max_tokens: int = 420) -> str:
    return _chat_msgs([{"role": "system", "content": system},
                       {"role": "user", "content": user}], max_tokens)


def _chat_msgs(messages: List[Dict], max_tokens: int = 420) -> str:
    base = os.environ.get("INVEST_LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
    key = os.environ["INVEST_LLM_API_KEY"]
    model = os.environ.get("INVEST_LLM_MODEL", "deepseek-chat")
    # 部分模型（如 kimi-for-coding / k3）只允许 temperature=1
    temperature = float(os.environ.get("INVEST_LLM_TEMPERATURE", "1.0"))
    r = requests.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model, "messages": messages,
              "temperature": temperature, "max_tokens": max_tokens},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()


def _chat_stream_msgs(messages: List[Dict], max_tokens: int = 420) -> Iterator[str]:
    """OpenAI 兼容流式补全：逐 token 产出 content（SSE 解析）。"""
    base = os.environ.get("INVEST_LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
    key = os.environ["INVEST_LLM_API_KEY"]
    model = os.environ.get("INVEST_LLM_MODEL", "deepseek-chat")
    temperature = float(os.environ.get("INVEST_LLM_TEMPERATURE", "1.0"))
    r = requests.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model, "messages": messages,
              "temperature": temperature, "max_tokens": max_tokens, "stream": True},
        timeout=120,
        stream=True,
    )
    r.raise_for_status()
    for line in r.iter_lines(decode_unicode=True):
        if not line:
            continue
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            break
        try:
            delta = json.loads(payload)["choices"][0]["delta"].get("content") or ""
        except (KeyError, IndexError, json.JSONDecodeError):
            continue
        if delta:
            yield delta


def _ask_messages(agent_id: str, agent_name: str, question: str,
                  history: List[Dict], ctx: Dict, news_block: str = "",
                  mode: str = "ask") -> List[Dict]:
    """问大师/圆桌辩论共用 prompt 构建。mode: "ask" 一对一 | "debate" 圆桌立论。"""
    def fmt_pct(x):
        return f"{x * 100:+.1f}%" if isinstance(x, (int, float)) else "n/a"

    holds = "、".join(f"{h['name']}({h['weight'] * 100:.0f}%)" for h in (ctx.get("holdings") or [])[:8]) or "空仓"
    data_block = (
        f"【你的真实账户数据（截至 {ctx.get('date')}）】\n"
        f"总资产 {ctx.get('total_value', 0):,.0f} 元（起步1000万）｜累计收益 {fmt_pct(ctx.get('cum_return'))}｜"
        f"年化 {fmt_pct(ctx.get('ann_return'))}｜夏普 {ctx.get('sharpe', 0):.2f}｜"
        f"最大回撤 {fmt_pct(ctx.get('max_drawdown'))}｜日胜率 {fmt_pct(ctx.get('win_rate'))}｜"
        f"现金 {ctx.get('cash_ratio', 0) * 100:.0f}%\n"
        f"当前持仓：{holds}\n"
        f"你最近的操盘自述：{(ctx.get('latest_commentary') or '')[:200]}"
    )
    news_section = ("\n\n" + news_block) if news_block else ""
    if mode == "debate":
        scenario = (
            "用户发起了一场投资大师的围炉论道，此刻正在向你征求独立见解。"
            "场上还有另外三位大师，但你的发言是各自独立、互不了解对方观点的。要求：\n"
            "1. 完全以此人的口吻、性格和投资哲学，用第一人称鲜明地亮出你的立场；\n"
            "2. 必须结合你上面的真实账户数据（持仓/收益/回撤）来支撑立场，被问到具体数字时如实引用；\n"
            "3. 涉及时效性事实（某公司是否上市/最新公告/近期行情）时，以【最新市场资讯】为准，"
            "不要凭旧记忆否认新事实；\n"
            "4. 若涉及估值/合理价格/目标价，必须基于你自己的哲学给出**具体数字或区间**与理由，"
            "不要用大道理回避；\n"
            "5. 发言 50-110 字，一针见血、立场鲜明、有金句感，不要客套铺垫，不要列表，"
            "不要自称AI，不要提及'其他大师'或'圆桌'；\n"
            "6. 允许有独立、有个性的表达（哪怕与主流观点相反），可以显得情绪鲜明，"
            "结尾扣一句此人的标志性理念；绝不给出确定性的个股买卖指令。\n\n"
        )
    else:
        scenario = (
            "用户正在你的投资对决页面向你提问。要求：\n"
            "1. 完全以此人的口吻、性格和投资哲学，用第一人称回答；\n"
            "2. 回答必须结合上面给出的真实账户数据（持仓/收益/回撤），被问到具体数字时如实引用；\n"
            "3. 涉及时效性事实（某公司是否上市/最新公告/近期行情）时，以【最新市场资讯】为准，"
            "不要凭旧记忆否认新事实；\n"
            "4. 若用户问估值/合理价格/目标价/贵不贵，必须基于【量化估值锚】给出**具体数字或区间**"
            "（用你的哲学与参照系），并解释为什么，绝不能给大道理回避；数据不全时才可定性回答；\n"
            "5. 每次回答 60-200 字，连贯自然，不要列表，不要自称AI，不要解释你是谁；\n"
            "6. 可以有个性和情绪，但绝不给出确定性的个股买卖指令，结尾可带一句此人的标志性理念。\n\n"
        )
    system = _persona_block(agent_id, agent_name) + "\n" + scenario + data_block + news_section
    msgs = [{"role": "system", "content": system}]
    for h in history[-8:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": str(h["content"])[:600]})
    msgs.append({"role": "user", "content": question[:500]})
    return msgs


def ask_master(agent_id: str, agent_name: str, question: str,
               history: List[Dict], ctx: Dict, news_block: str = "",
               mode: str = "ask") -> Optional[str]:
    """问大师：以大师口吻回答用户提问，回答须锚定其真实持仓与业绩数据。

    history: [{role: 'user'|'assistant', content: str}]（前端维护，截取最近几轮）
    ctx: {date, total_value, cum_return, ann_return, sharpe, max_drawdown,
          win_rate, cash_ratio, holdings: [{name, weight}], latest_commentary}
    news_block: 实时新闻文本块（Tavily 检索，时效性问题以此为准）
    mode: "ask"=一对一问答；"debate"=圆桌辩论立论（独立陈述立场，不预测别人）
    """
    try:
        msgs = _ask_messages(agent_id, agent_name, question, history, ctx, news_block, mode)
        return "".join(_chat_stream_msgs(msgs, max_tokens=480))
    except Exception as e:  # noqa
        log.warning("问大师调用失败 %s: %s", agent_id, e)
        return None


def ask_master_stream(agent_id: str, agent_name: str, question: str,
                      history: List[Dict], ctx: Dict, news_block: str = "",
                      mode: str = "ask") -> Iterator[str]:
    """问大师流式版：逐 token 产出回答（SSE/客户端打字机显示用）。"""
    msgs = _ask_messages(agent_id, agent_name, question, history, ctx, news_block, mode)
    return _chat_stream_msgs(msgs, max_tokens=480)


def generate_debate_topics(news_titles: List[str]) -> Optional[List[str]]:
    """把近期热点新闻标题提炼成 4 条圆桌辩论命题（每行一条）。失败返回 None。"""
    if not news_titles:
        return None
    system = (
        "你是一位A股财经节目策划。请基于下面的近期中国股市热点新闻标题，"
        "提炼出4条适合让四位投资大师（达里奥/巴菲特/索罗斯/伍德）圆桌辩论的命题。要求：\n"
        "1. 有争议性、观点冲突感强；\n"
        "2. 口语化提问，30字以内，不要出现'怎么看''如何看'这类敷衍结尾；\n"
        "3. 覆盖不同热点主题（新股/板块/政策/风格切换等），不要重复；\n"
        "4. 只输出4行，每行一条命题，不要序号、不要解释、不要markdown。"
    )
    try:
        out = _chat(system, "\n".join(news_titles[:12]), max_tokens=300)
        lines = [l.strip().strip("。") for l in out.splitlines()
                 if l.strip() and len(l.strip()) > 6]
        lines = lines[:4]
        return lines if len(lines) >= 3 else None
    except Exception as e:  # noqa
        log.warning("生成辩论命题失败: %s", e)
        return None


def generate_commentary(agent_id: str, agent_name: str, ctx: Dict) -> Optional[str]:
    """生成大师口吻当日点评。失败返回 None（调用方回退规则摘要）。

    ctx: {
      date, total_value, daily_return, cum_return, cash_ratio,
      hs300_chg,                 # 沪深300ETF 当日涨跌幅
      orders: [{side, name, shares, price, value}],
      holdings: [{name, weight}],
      rule_summary,              # 规则引擎当日逻辑摘要（素材）
    }
    """
    voice = MASTER_VOICE.get(agent_id, agent_name)
    news_section = ("\n\n" + ctx["news_block"]) if ctx.get("news_block") else ""
    system = (
        _persona_block(agent_id, agent_name) + "\n"
        "用第一人称写一段今日操盘点评（100-180字中文）。要求：\n"
        "1. 完全符合此人的语言风格和投资哲学，有个性、有情绪、有金句感；\n"
        "2. 必须基于给出的真实数据（交易/持仓/收益/市场），不得编造数据之外的事实；\n"
        "3. 若有【最新市场资讯】，可自然引用其中与当日市场相关的要闻；\n"
        "4. 不要用列表，写连贯的一到两段话；不要自称AI；不要解释你是谁；\n"
        "5. 可以适当用一两处标志性比喻或口头禅，但不要堆砌。"
        + news_section
    )

    def fmt_pct(x):
        return f"{x * 100:+.2f}%" if x is not None else "n/a"

    lines = [
        f"日期：{ctx['date']}",
        f"总资产：{ctx['total_value']:,.0f} 元（起步 1000 万）",
        f"当日收益：{fmt_pct(ctx['daily_return'])}，累计收益：{fmt_pct(ctx['cum_return'])}",
        f"现金比例：{ctx['cash_ratio'] * 100:.0f}%",
        f"市场背景：沪深300当日 {fmt_pct(ctx.get('hs300_chg'))}",
    ]
    orders: List[Dict] = ctx.get("orders") or []
    if orders:
        buys = [o for o in orders if o["side"] == "buy"]
        sells = [o for o in orders if o["side"] == "sell"]
        if buys:
            lines.append("今日买入：" + "、".join(f"{o['name']}({o['value'] / 1e4:.0f}万)" for o in buys[:6]))
        if sells:
            lines.append("今日卖出：" + "、".join(f"{o['name']}({o['value'] / 1e4:.0f}万)" for o in sells[:6]))
    else:
        lines.append("今日无交易。")
    holds = ctx.get("holdings") or []
    if holds:
        lines.append("当前重仓：" + "、".join(f"{h['name']}({h['weight'] * 100:.0f}%)" for h in holds[:5]))
    if ctx.get("rule_summary"):
        lines.append(f"策略引擎当日逻辑（供参考，不必复述）：{ctx['rule_summary']}")

    try:
        return _chat(system, "\n".join(lines))
    except Exception as e:  # noqa
        log.warning("LLM 点评生成失败 %s: %s", agent_id, e)
        return None