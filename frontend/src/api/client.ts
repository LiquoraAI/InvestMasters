export interface AgentInfo {
  id: string;
  name: string;
  cn_name: string;
  style: string;
  philosophy: string;
  emoji: string;
  color: string;
}

export interface PositionOut {
  agent_id: string;
  trade_date: string;
  code: string;
  shares: number;
  price: number;
  value: number;
  weight: number;
}

export interface DecisionOut {
  agent_id: string;
  trade_date: string;
  summary: string;
  llm_text?: string;
  n_buys: number;
  n_sells: number;
  cash_ratio: number;
}

export interface OrderOut {
  agent_id: string;
  trade_date: string;
  code: string;
  side: "buy" | "sell";
  shares: number;
  price: number;
  value: number;
  cost: number;
  reason?: string;
}

export interface DashboardSummary {
  agents: AgentInfo[];
  latest_date: string;
  nav: [string, ...(number | null)[]][];
  holdings: Record<string, PositionOut[]>;
  decisions: Record<string, DecisionOut>;
  total_values: Record<string, number>;
  cum_returns: Record<string, number>;
  daily_returns: Record<string, number>;
  names: Record<string, string>;
}

export interface AgentStats {
  total_value: number;
  total_return: number;
  ann_return: number;
  ann_vol: number;
  sharpe: number;
  max_drawdown: number;
  win_rate: number;
  avg_turnover: number;
  n_days: number;
  cash: number;
  cash_ratio: number;
}

export interface ForecastPrediction {
  trade_date: string;
  subject: string;
  horizon_days: number;
  direction: "up" | "down" | "flat";
  target_pct: number;
  probability: number;
  reasoning: string;
  actual_pct?: number | null;
  hit?: number | null;
}

export interface Forecast {
  prediction: ForecastPrediction | null;
  accuracy: { scored: number; hits: number; rate: number | null };
}

export interface AgentDetail {
  agent: AgentInfo;
  latest_date: string;
  nav: [string, number, number][];
  stats: AgentStats;
  holdings: PositionOut[];
  decisions: DecisionOut[];
  orders: OrderOut[];
  names: Record<string, string>;
  forecast: Forecast;
}

export async function fetchDashboard(): Promise<DashboardSummary> {
  const r = await fetch("/api/dashboard");
  if (!r.ok) throw new Error(`dashboard ${r.status}: ${await r.text()}`);
  return r.json();
}

export async function fetchAgents(): Promise<AgentInfo[]> {
  const r = await fetch("/api/agents");
  return r.json();
}

export async function fetchAgentDetail(id: string): Promise<AgentDetail> {
  const r = await fetch(`/api/agent/${id}`);
  if (!r.ok) throw new Error(`agent ${id} ${r.status}`);
  return r.json();
}