import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AgentInfo } from "../api/client";
import { BUFFETT_AGENT_ID, BUFFETT_AGENT_LABEL } from "./BuffettIdentity";

interface Props {
  nav: [string, ...(number | null)[]][];
  agents: AgentInfo[];
}

export default function NavChart({ nav, agents }: Props) {
  const data = nav.map((row) => {
    const obj: Record<string, string | number | null> = { date: row[0] };
    agents.forEach((a, i) => {
      obj[a.id] = row[i + 1] as number | null;
    });
    return obj;
  });

  return (
    <div className="chart-box">
      <h3>净值曲线对比（总资产，元）</h3>
      <ResponsiveContainer width="100%" height={420}>
        <LineChart data={data} margin={{ top: 10, right: 30, left: 10, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2a2f3a" />
          <XAxis dataKey="date" minTickGap={60} tick={{ fontSize: 11, fill: "#8891a3" }} stroke="#2a2f3a" />
          <YAxis
            tick={{ fontSize: 11, fill: "#8891a3" }}
            stroke="#2a2f3a"
            domain={["auto", "auto"]}
            tickFormatter={(v: number) => `${(v / 1_000_000).toFixed(1)}M`}
          />
          <Tooltip
            contentStyle={{ background: "#161b26", border: "1px solid #2a2f3a", color: "#e8eaf0" }}
            formatter={(v: any, name: any) =>
              v == null ? ["-", name] : [`¥${Number(v).toLocaleString()}`, name]
            }
          />
          <Legend wrapperStyle={{ color: "#c9cfdb" }} />
          {agents.map((a) => (
            <Line
              key={a.id}
              type="monotone"
              dataKey={a.id}
              name={a.id === BUFFETT_AGENT_ID ? BUFFETT_AGENT_LABEL : a.cn_name ? `${a.cn_name} ${a.name}` : a.name}
              stroke={a.color}
              dot={false}
              strokeWidth={2}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
