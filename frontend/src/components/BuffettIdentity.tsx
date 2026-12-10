export const BUFFETT_AGENT_ID = "buffett";
export const BUFFETT_AGENT_LABEL = "巴菲特 AI 化身";

export function BuffettIdentity({ agentId }: { agentId: string }) {
  if (agentId !== BUFFETT_AGENT_ID) return null;
  return <span className="buffett-agent-badge">{BUFFETT_AGENT_LABEL}</span>;
}
