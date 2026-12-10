import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AgentDetail, fetchAgentDetail } from "../api/client";
import AskMaster from "../components/AskMaster";
import { BUFFETT_AGENT_ID, BUFFETT_AGENT_LABEL, BuffettIdentity } from "../components/BuffettIdentity";
import Portrait, { PortraitTribute } from "../components/Portrait";
import RangeSelector, { RangeKey, RANGES, cutoffDate } from "../components/RangeSelector";

interface Props {
  agentId: string;
  range: RangeKey;
  onRangeChange: (r: RangeKey) => void;
  onBack: () => void;
}

function pct(v: number | null | undefined, digits = 1) {
  if (v === null || v === undefined) return "-";
  const s = `${(v * 100).toFixed(digits)}%`;
  return v >= 0 ? `+${s}` : s;
}

export default function MasterPage({ agentId, range, onRangeChange, onBack }: Props) {
  const [detail, setDetail] = useState<AgentDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    setDetail(null);
    fetchAgentDetail(agentId).then(setDetail).catch((e) => setErr(String(e)));
  }, [agentId]);

  const filteredNav = useMemo(() => {
    if (!detail) return [];
    const days = RANGES.find((r) => r.key === range)!.days;
    const cutoff = cutoffDate(detail.latest_date, days);
    return detail.nav.filter((row) => row[0] >= cutoff);
  }, [detail, range]);

  const periodReturn = useMemo(() => {
    if (filteredNav.length < 2) return null;
    const first = filteredNav[0][1];
    const last = filteredNav[filteredNav.length - 1][1];
    return first > 0 ? last / first - 1 : null;
  }, [filteredNav]);

  if (err) return <div className="page center">加载失败：{err}</div>;
  if (!detail) return <div className="page center">加载中…</div>;

  const { agent, stats, holdings, decisions, orders, names } = detail;
  const isBuffett = agent.id === BUFFETT_AGENT_ID;
  const chartData = filteredNav.map(([d, tv]) => ({ date: d, value: tv }));

  const statItems = [
    { label: "总资产", value: `¥${(stats.total_value / 1e6).toFixed(2)}M` },
    { label: "区间收益", value: pct(periodReturn), cls: (periodReturn ?? 0) >= 0 ? "pos" : "neg" },
    { label: "累计收益", value: pct(stats.total_return), cls: stats.total_return >= 0 ? "pos" : "neg" },
    { label: "年化收益", value: pct(stats.ann_return), cls: stats.ann_return >= 0 ? "pos" : "neg" },
    { label: "年化波动", value: pct(stats.ann_vol) },
    { label: "夏普比率", value: stats.sharpe.toFixed(2), cls: stats.sharpe >= 0 ? "pos" : "neg" },
    { label: "最大回撤", value: pct(stats.max_drawdown), cls: "neg" },
    { label: "日胜率", value: pct(stats.win_rate, 0) },
    { label: "现金比例", value: pct(stats.cash_ratio, 0) },
    { label: "日均换手", value: pct(stats.avg_turnover, 2) },
  ];

  return (
    <div className="master">
      <button className="back-btn" onClick={onBack}>← 返回竞技场</button>

      <div className="master-banner" style={{ borderColor: agent.color }}>
        <div className="master-portrait">
          <Portrait agentId={agent.id} className="portrait-img" />
          <PortraitTribute agentId={agent.id} />
        </div>
        <div className="master-info">
          <div className="m-title">
            <h2>{agent.name}</h2>
            <span className="m-cn-name">{agent.cn_name}</span>
            <BuffettIdentity agentId={agent.id} />
            <span className="m-style" style={{ background: agent.color }}>{agent.style}</span>
          </div>
          {isBuffett && (
            <p className="buffett-remembrance">
              致敬「奥马哈先知」<span lang="en">（Oracle of Omaha）</span>。愿他的投资智慧与远见长存。
            </p>
          )}
          <p className="m-philosophy">“{agent.philosophy}”</p>
          <RangeSelector value={range} onChange={onRangeChange} />
        </div>
      </div>

      {decisions[0]?.llm_text && (
        <div className="llm-callout" style={{ borderColor: agent.color }}>
          <div className="llm-head">
            <span>✍️ 今日大师点评 · <span className="en">Daily Reflection</span></span>
            <span className="llm-date">{decisions[0].trade_date}</span>
          </div>
          <p className="llm-text">{decisions[0].llm_text}</p>
          <div className="llm-name">—— {isBuffett ? BUFFETT_AGENT_LABEL : agent.name}</div>
        </div>
      )}

      <AskMaster agent={agent} />

      <div className="stats-grid">
        {statItems.map((s) => (
          <div key={s.label} className="stat-card">
            <div className="stat-label">{s.label}</div>
            <div className={`stat-value ${s.cls ?? ""}`}>{s.value}</div>
          </div>
        ))}
      </div>

      <div className="chart-section dark">
        <h3>净值走势（{RANGES.find((r) => r.key === range)!.label}）</h3>
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={chartData} margin={{ top: 10, right: 20, left: 10, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#2a2f3a" />
            <XAxis dataKey="date" minTickGap={50} tick={{ fontSize: 11, fill: "#8891a3" }} stroke="#2a2f3a" />
            <YAxis
              tick={{ fontSize: 11, fill: "#8891a3" }}
              stroke="#2a2f3a"
              domain={["auto", "auto"]}
              tickFormatter={(v: number) => `${(v / 1e6).toFixed(1)}M`}
            />
            <Tooltip
              contentStyle={{ background: "#161b26", border: "1px solid #2a2f3a", color: "#e8eaf0" }}
              formatter={(v: any) => [`¥${Number(v).toLocaleString()}`, "总资产"]}
            />
            <Line type="monotone" dataKey="value" stroke={agent.color} strokeWidth={2.5} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="master-columns">
        <div className="panel dark">
          <h3>当前持仓 · <span className="en">Holdings</span>（{holdings.length}）</h3>
          <table className="dark-table">
            <thead>
              <tr><th>代码</th><th>名称</th><th className="num">市值(万)</th><th className="num">权重</th></tr>
            </thead>
            <tbody>
              {holdings.map((h) => (
                <tr key={h.code}>
                  <td>{h.code}</td>
                  <td>{names[h.code] ?? "-"}</td>
                  <td className="num">{(h.value / 1e4).toFixed(1)}</td>
                  <td className="num">{(h.weight * 100).toFixed(1)}%</td>
                </tr>
              ))}
              {!holdings.length && <tr><td colSpan={4} className="empty">空仓</td></tr>}
            </tbody>
          </table>
        </div>

        <div className="panel dark">
          <h3>调仓记录 · <span className="en">Trade Blotter</span></h3>
          <table className="dark-table">
            <thead>
              <tr><th>日期</th><th>方向</th><th>名称</th><th className="num">数量</th><th className="num">价格</th></tr>
            </thead>
            <tbody>
              {orders.map((o, i) => (
                <tr key={i}>
                  <td>{o.trade_date}</td>
                  <td className={o.side === "buy" ? "pos" : "neg"}>{o.side === "buy" ? "买入" : "卖出"}</td>
                  <td>{names[o.code] ?? o.code}</td>
                  <td className="num">{o.shares.toLocaleString()}</td>
                  <td className="num">{o.price.toFixed(2)}</td>
                </tr>
              ))}
              {!orders.length && <tr><td colSpan={5} className="empty">近期无交易</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel dark">
        <h3>决策日志</h3>
        <div className="decision-feed">
          {decisions.map((d) => (
            <div key={String(d.trade_date)} className="decision-item">
              <div className="d-date">
                <b>{d.trade_date}</b>
                <span>买 {d.n_buys} / 卖 {d.n_sells} · 现金 {(d.cash_ratio * 100).toFixed(0)}%</span>
              </div>
              {d.llm_text ? (
                <>
                  <p className="d-llm">{d.llm_text}</p>
                  <p className="d-rule">{d.summary}</p>
                </>
              ) : (
                <p>{d.summary}</p>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
