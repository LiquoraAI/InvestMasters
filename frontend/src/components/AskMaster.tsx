import { useEffect, useRef, useState } from "react";
import { AgentInfo, streamAsk } from "../api/client";
import Portrait from "./Portrait";
import { BUFFETT_AGENT_ID, BUFFETT_AGENT_LABEL } from "./BuffettIdentity";

interface Msg {
  role: "user" | "assistant";
  content: string;
}

const SUGGESTIONS: Record<string, string[]> = {
  dalio: ["你现在为什么高配债券？", "怎么看当前的债务周期？", "回撤 4% 是怎么做到的？"],
  buffett: ["你亏了近 20%，慌吗？", "为什么敢重仓白酒？", "什么时候会卖出？"],
  soros: ["现在的市场是反身性拐点吗？", "你什么时候会认错？", "防御到什么时候？"],
  wood: ["你最看好哪个颠覆平台？", "回撤 30% 你还拿得住吗？", "为什么不配债券？"],
};

export default function AskMaster({ agent }: { agent: AgentInfo }) {
  const isBuffett = agent.id === BUFFETT_AGENT_ID;
  const speaker = isBuffett ? BUFFETT_AGENT_LABEL : agent.name;
  const storageKey = `ask_${agent.id}`;
  const [messages, setMessages] = useState<Msg[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(storageKey) || "[]");
    } catch {
      return [];
    }
  });
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading, streaming]);

  useEffect(() => {
    sessionStorage.setItem(storageKey, JSON.stringify(messages.slice(-30)));
  }, [messages, storageKey]);

  const send = async (q?: string) => {
    const question = (q ?? input).trim();
    if (!question || loading) return;
    const history = messages.slice(-8);
    setMessages((m) => [...m, { role: "user", content: question }]);
    setInput("");
    setLoading(true);
    setStreaming("");
    let acc = "";
    const flush = () => {
      if (acc) setMessages((m) => [...m, { role: "assistant", content: acc }]);
    };
    try {
      await streamAsk(agent.id, question, history, {
        onDelta: (_id, delta) => {
          acc += delta;
          setStreaming(acc);
        },
        onError: (msg) => {
          acc += `（${msg}）`;
          setStreaming(acc);
        },
      });
    } catch {
      acc += "（网络开小差了，稍后再问）";
      setStreaming(acc);
    }
    flush();
    setStreaming(null);
    setLoading(false);
  };

  return (
    <div className="ask-panel" style={{ borderColor: agent.color }}>
      <div className="ask-head">
        <span>💬 问大师 · <span className="en">Ask The Master</span></span>
        {isBuffett ? <span className="buffett-agent-badge">{speaker}</span>
          : <span className="ask-sub">基于真实持仓与投资哲学作答</span>}
      </div>

      <div className="chat-box">
        {messages.length === 0 && (
          <div className="chat-empty">
            {isBuffett ? "向巴菲特 AI 化身提问。回答由 AI 根据巴菲特的投资理念和站内模拟持仓生成。"
              : `向 ${speaker} 提问——${agent.id === "wood" ? "她" : "他"}会以${agent.id === "wood" ? "她" : "他"}自己的投资哲学和当前真实持仓回答你。`}
          </div>
        )}
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="chat-row user">
              <div className="bubble user-bubble">{m.content}</div>
            </div>
          ) : (
            <div key={i} className="chat-row master">
              <div className="chat-avatar"><Portrait agentId={agent.id} className="avatar-img" /></div>
              <div className="bubble master-bubble" style={{ borderColor: agent.color }}>{m.content}</div>
            </div>
          )
        )}
        {loading && (
          <div className="chat-row master">
            <div className="chat-avatar"><Portrait agentId={agent.id} className="avatar-img" /></div>
            {streaming ? (
              <div className="bubble master-bubble" style={{ borderColor: agent.color }}>
                {streaming}<span className="debate-cursor" />
              </div>
            ) : (
              <div className="bubble master-bubble thinking">
                <span className="dot" /><span className="dot" /><span className="dot" /> {isBuffett ? "AI 化身正在作答…" : "大师思考中…"}
              </div>
            )}
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {messages.length === 0 && (
        <div className="suggestions">
          {(SUGGESTIONS[agent.id] ?? []).map((s) => (
            <button key={s} className="chip" onClick={() => send(s)}>{s}</button>
          ))}
        </div>
      )}

      <div className="chat-input-row">
        <input
          className="chat-input"
          placeholder={`问 ${speaker} 任何投资问题…`}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          maxLength={500}
        />
        <button className="chat-send" style={{ background: agent.color }} onClick={() => send()} disabled={loading || !input.trim()}>
          发送
        </button>
      </div>
    </div>
  );
}
