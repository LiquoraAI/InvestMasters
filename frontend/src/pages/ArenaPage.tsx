import { useMemo } from "react";
import { DashboardSummary } from "../api/client";
import DebateSection from "../components/DebateSection";
import NavChart from "../components/NavChart";
import PortraitCard from "../components/PortraitCard";
import RangeSelector, { RangeKey, RANGES, cutoffDate } from "../components/RangeSelector";

interface Props {
  data: DashboardSummary;
  range: RangeKey;
  onRangeChange: (r: RangeKey) => void;
  onSelectAgent: (id: string) => void;
}

export default function ArenaPage({ data, range, onRangeChange, onSelectAgent }: Props) {
  const days = RANGES.find((r) => r.key === range)!.days;
  const cutoff = cutoffDate(data.latest_date, days);

  const filteredNav = useMemo(
    () => data.nav.filter((row) => row[0] >= cutoff),
    [data.nav, cutoff]
  );

  // 区间收益：每 agent 取区间内首末非空值
  const periodReturns = useMemo(() => {
    const out: Record<string, number | null> = {};
    data.agents.forEach((a, i) => {
      let first: number | null = null;
      let last: number | null = null;
      for (const row of filteredNav) {
        const v = row[i + 1] as number | null;
        if (v != null) {
          if (first === null) first = v;
          last = v;
        }
      }
      out[a.id] = first !== null && last !== null && first > 0 ? last / first - 1 : null;
    });
    return out;
  }, [filteredNav, data.agents]);

  const ranked = useMemo(
    () =>
      [...data.agents].sort(
        (x, y) => (periodReturns[y.id] ?? -Infinity) - (periodReturns[x.id] ?? -Infinity)
      ),
    [data.agents, periodReturns]
  );

  return (
    <div className="arena">
      <header className="hero">
        <h1>INVEST<span className="hero-accent">MASTERS</span></h1>
        <p className="hero-sub">四位投资大师 · 中国A股实盘模拟 · 各以 1 亿起步的策略对决</p>
        <div className="hero-meta">
          <span>最新交易日 <b>{data.latest_date}</b></span>
          <RangeSelector value={range} onChange={onRangeChange} />
        </div>
      </header>

      <div className="portrait-grid">
        {ranked.map((a, i) => (
          <PortraitCard
            key={a.id}
            agent={a}
            rank={i + 1}
            periodReturn={periodReturns[a.id]}
            totalValue={data.total_values[a.id]}
            onClick={() => onSelectAgent(a.id)}
          />
        ))}
      </div>

      <DebateSection agents={data.agents} />

      <section className="chart-section dark">
        <NavChart nav={filteredNav} agents={data.agents} />
      </section>
    </div>
  );
}