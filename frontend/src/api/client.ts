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

export interface DebateResult {
  question: string;
  answers: Record<string, string | null>;
}

export async function fetchDebate(question: string, signal?: AbortSignal): Promise<DebateResult> {
  const r = await fetch("/api/debate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    signal,
  });
  const d = await r.json();
  if (!r.ok) throw new Error(d.detail ?? `debate ${r.status}`);
  return d;
}

export interface StreamHandlers {
  onActive?: (agentId: string) => void;
  onDelta?: (agentId: string, delta: string) => void;
  onDone?: (agentId: string) => void;
  onError: (message: string, agentId?: string) => void;
}

async function readSSE(body: ReadableStream<Uint8Array>, handlers: StreamHandlers): Promise<void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const lines = buf.split("\n");
    buf = lines.pop() ?? "";
    for (const line of lines) {
      const t = line.trim();
      if (!t.startsWith("data:")) continue;
      const payload = t.slice(5).trim();
      if (!payload) continue;
      let evt: any;
      try {
        evt = JSON.parse(payload);
      } catch {
        continue;
      }
      if (evt.error) handlers.onError(String(evt.error), evt.agentId);
      if (evt.agentId && evt.active) handlers.onActive?.(evt.agentId);
      if (evt.agentId && typeof evt.delta === "string") handlers.onDelta?.(evt.agentId, evt.delta);
      if (evt.agentId && evt.done) handlers.onDone?.(evt.agentId);
    }
  }
}

export async function streamAsk(
  agentId: string,
  question: string,
  history: { role: string; content: string }[],
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const r = await fetch(`/api/agent/${agentId}/ask/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history }),
    signal,
  });
  if (!r.ok || !r.body) {
    const d = await r.json().catch(() => ({}));
    handlers.onError(d.detail ?? `ask ${r.status}`);
    return;
  }
  await readSSE(r.body, handlers);
}

export async function streamDebate(
  question: string,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const r = await fetch("/api/debate/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    signal,
  });
  if (!r.ok || !r.body) {
    const d = await r.json().catch(() => ({}));
    handlers.onError(d.detail ?? `debate ${r.status}`);
    return;
  }
  await readSSE(r.body, handlers);
}

export async function fetchDebateTopics(): Promise<string[]> {
  const r = await fetch("/api/debate/topics");
  if (!r.ok) throw new Error(`topics ${r.status}`);
  const d = await r.json();
  return Array.isArray(d) ? d : [];
}