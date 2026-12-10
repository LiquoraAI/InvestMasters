import { AgentInfo } from "../api/client";
import Portrait, { PortraitTribute } from "./Portrait";
import { BuffettIdentity } from "./BuffettIdentity";

interface Props {
  agent: AgentInfo;
  rank: number;
  periodReturn: number | null;   // 区间收益
  totalValue?: number;
  onClick: () => void;
}

function fmtPct(v: number | null) {
  if (v === null || v === undefined) return "-";
  const s = `${(v * 100).toFixed(1)}%`;
  return v >= 0 ? `+${s}` : s;
}

const MEDALS = ["🥇", "🥈", "🥉", "4️⃣"];

export default function PortraitCard({ agent, rank, periodReturn, totalValue, onClick }: Props) {
  const retCls = (periodReturn ?? 0) >= 0 ? "pos" : "neg";
  return (
    <div className="portrait-card" onClick={onClick}>
      <Portrait agentId={agent.id} className="portrait-img" />
      <PortraitTribute agentId={agent.id} />
      <div className="portrait-rank">{MEDALS[rank - 1] ?? rank}</div>
      <div className="portrait-overlay">
        <div className="p-name">{agent.name}</div>
        <div className="p-cn-name">{agent.cn_name}</div>
        <BuffettIdentity agentId={agent.id} />
        <div className="p-style">{agent.style}</div>
        <div className={`p-ret ${retCls}`}>{fmtPct(periodReturn)}</div>
        <div className="p-tv">¥{totalValue ? (totalValue / 1_000_000).toFixed(2) : "-"}M</div>
        <div className="p-cta">点击查看详情 →</div>
      </div>
    </div>
  );
}
