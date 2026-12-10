import { useEffect, useRef, useState } from "react";
import { AgentInfo, fetchDebateTopics, streamDebate } from "../api/client";
import Portrait from "../components/Portrait";
import { BUFFETT_AGENT_ID, BUFFETT_AGENT_LABEL, BuffettIdentity } from "./BuffettIdentity";

const FALLBACK_TOPICS = [
  "长鑫科技上市首日暴涨 465%，A 股新股王还能追吗？",
  "宇树科技 8/10 打新，人形机器人第一股贵不贵？",
  "存储芯片超级周期 + 国产替代，现在能上车吗？",
  "美联储降息对 A 股有什么影响？",
];

const normalizeTopics = (t: string[]): string[] => {
  const base = t.filter((s) => s && s.trim()).slice(0, 4);
  for (const f of FALLBACK_TOPICS) {
    if (base.length >= 4) break;
    if (!base.includes(f)) base.push(f);
  }
  return base;
};

export default function DebateSection({ agents }: { agents: AgentInfo[] }) {
  const [question, setQuestion] = useState("");
  const [topics, setTopics] = useState<string[]>(FALLBACK_TOPICS);
  const [loading, setLoading] = useState(false);
  const [started, setStarted] = useState(false);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [visibleIds, setVisibleIds] = useState<Set<string>>(() => new Set());
  const [doneIds, setDoneIds] = useState<Set<string>>(() => new Set());
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const loungeImgRef = useRef<HTMLImageElement>(null);
  const smokeCanvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  // 雪茄烟雾粒子系统：高密度小粒子连成丝带，底部细直、顶部散开卷曲（袅袅炊烟感）
  useEffect(() => {
    const canvas = smokeCanvasRef.current;
    const image = loungeImgRef.current;
    if (!canvas || !image) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const EMITTER_X = 0.70;
    const EMITTER_Y = 0.84;

    interface Particle {
      baseX: number; x: number; y: number; size: number; life: number; maxLife: number;
      vy: number; swaySpeed: number; swayOff: number; driftX: number; alpha: number; maxAlpha: number;
    }

    let particles: Particle[] = [];
    let raf = 0;

    const makeParticle = (x: number, y: number, w: number, h: number): Particle => {
      const maxLife = 340 + Math.random() * 160;
      return {
        baseX: x, x, y,
        size: w * 0.0018 + Math.random() * w * 0.002,
        life: 0,
        maxLife,
        vy: -(h * 0.66) / maxLife,
        swaySpeed: 0.008 + Math.random() * 0.012,
        swayOff: Math.random() * Math.PI * 2,
        driftX: (Math.random() - 0.5) * w * 0.05,
        alpha: 0,
        maxAlpha: 0.05 + Math.random() * 0.045,
      };
    };

    const resize = () => {
      canvas.width = image.clientWidth;
      canvas.height = image.clientHeight;
    };

    const animate = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const ex = canvas.width * EMITTER_X;
      const ey = canvas.height * EMITTER_Y;
      if (Math.random() < 0.5 && canvas.width > 0) {
        particles.push(makeParticle(ex + (Math.random() - 0.5) * 3, ey + (Math.random() - 0.5) * 2, canvas.width, canvas.height));
      }
      for (let i = particles.length - 1; i >= 0; i--) {
        const p = particles[i];
        p.life++;
        const prog = p.life / p.maxLife;
        const swayAmp = canvas.width * 0.03 * prog * prog;
        p.x = p.baseX + Math.sin(p.life * p.swaySpeed + p.swayOff) * swayAmp + p.driftX * prog * prog;
        p.y += p.vy;
        p.size += canvas.width * 0.00007;
        if (prog < 0.15) p.alpha = (prog / 0.15) * p.maxAlpha;
        else if (prog > 0.45) p.alpha = (1 - (prog - 0.45) / 0.55) * p.maxAlpha;
        else p.alpha = p.maxAlpha;
        if (p.alpha > 0) {
          const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.size);
          g.addColorStop(0, `rgba(215,200,180,${p.alpha})`);
          g.addColorStop(0.5, `rgba(215,200,180,${p.alpha * 0.55})`);
          g.addColorStop(1, "rgba(215,200,180,0)");
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
          ctx.fill();
        }
        if (p.life >= p.maxLife || p.alpha <= 0) particles.splice(i, 1);
      }
      raf = requestAnimationFrame(animate);
    };

    const init = () => {
      resize();
      particles = [];
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(animate);
    };

    if (image.complete && image.naturalWidth > 0) init();
    else image.addEventListener("load", init);
    let t = 0;
    const onResize = () => { window.clearTimeout(t); t = window.setTimeout(init, 150); };
    window.addEventListener("resize", onResize);
    return () => {
      cancelAnimationFrame(raf);
      window.clearTimeout(t);
      window.removeEventListener("resize", onResize);
      image.removeEventListener("load", init);
    };
  }, []);

  // 自动拉取近期 A 股热点命题（后端 Tavily 检索 + LLM 提炼，失败回退内置列表）
  useEffect(() => {
    fetchDebateTopics()
      .then((t) => t.length && setTopics(normalizeTopics(t)))
      .catch(() => {});
  }, []);

  const start = async (q?: string) => {
    const text = (q ?? question).trim();
    if (!text || loading) return;
    abortRef.current?.abort();
    abortRef.current = new AbortController();
    setQuestion(text);
    setAnswers({});
    setVisibleIds(new Set());
    setDoneIds(new Set());
    setError(null);
    setStarted(true);
    setLoading(true);
    try {
      await streamDebate(
        text,
        {
          onActive: (id) => setVisibleIds((s) => new Set(s).add(id)),
          onDelta: (id, delta) => setAnswers((a) => ({ ...a, [id]: (a[id] ?? "") + delta })),
          onDone: (id) => setDoneIds((s) => new Set(s).add(id)),
          onError: (msg, id) => {
            if (id) {
              setVisibleIds((s) => new Set(s).add(id));
              setDoneIds((s) => new Set(s).add(id));
              setAnswers((a) => (a[id] ? a : { ...a, [id]: "（发言中断）" }));
            } else {
              setError(msg);
            }
          },
        },
        abortRef.current.signal
      );
    } catch (e) {
      setError(String(e));
    }
    setLoading(false);
  };

  const streaming = (id: string) => loading && visibleIds.has(id) && !doneIds.has(id);

  return (
    <section className="panel debate-section">
      <div className="debate-lounge">
        <img ref={loungeImgRef} className="debate-lounge-img" src="/bg-cigarroom.jpg" alt="大师雪茄廊" />
        <canvas ref={smokeCanvasRef} className="debate-smoke-canvas" aria-hidden="true" />
        <div className="debate-lounge-overlay">
          <h2 className="debate-sec-title">大师雪茄廊<span className="en"> · Master Cigar Lounge</span></h2>
          <p className="debate-sec-sub">大师雅集 · 围炉论道 · 各抒己见</p>
        </div>
        <div className="debate-lounge-cta">
          <div className="topic-ticker" aria-label="热点命题">
            <div className="topic-ticker-track">
              {[...topics, ...topics.slice(0, 2)].map((s, i) => (
                <button key={i} className="chip topic-ticker-chip" onClick={() => start(s)} disabled={loading}>
                  {s}
                </button>
              ))}
            </div>
          </div>
          <div className="debate-input-row">
            <input
              className="chat-input"
              placeholder="抛出一个市场命题，比如：美联储降息对 A 股有什么影响？"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && start()}
              maxLength={500}
            />
            <button
              className="chat-send debate-send"
              onClick={() => start()}
              disabled={loading || !question.trim()}
            >
              {loading ? "论道中…" : "开坛论道"}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="error-box">
          <p>⚠ {error}</p>
        </div>
      )}

      {started && visibleIds.size === 0 && !error && (
        <div className="debate-arriving">
          <span className="dot" /><span className="dot" /><span className="dot" /> 大师们正在入场…
        </div>
      )}

      {started && visibleIds.size > 0 && (
        <div className="debate-thread">
          {agents.filter((a) => visibleIds.has(a.id)).map((a) => {
            const i = agents.findIndex((x) => x.id === a.id);
            const speaker = a.id === BUFFETT_AGENT_ID ? BUFFETT_AGENT_LABEL : a.name;
            return (
            <div key={a.id} className={`debate-card ${i % 2 ? "right" : "left"}`} style={{ borderColor: a.color }}>
              <div className="debate-portrait">
                <Portrait agentId={a.id} className="debate-portrait-img" />
                <div className="debate-name-plate">
                  <span className="debate-name">{a.emoji} {a.name}</span>
                  <BuffettIdentity agentId={a.id} />
                  <span className="debate-style">{a.style}</span>
                </div>
              </div>
              <div className="debate-bubble">
                {answers[a.id] ? (
                  <span className="debate-text">
                    {answers[a.id]}
                    {streaming(a.id) && <span className="debate-cursor" />}
                  </span>
                ) : streaming(a.id) ? (
                  <span className="debate-wait">
                    <span className="dot" /><span className="dot" /><span className="dot" /> {speaker} 正在组织语言…
                  </span>
                ) : (
                  <span className="debate-missing">（{speaker}缺席了这场辩论）</span>
                )}
              </div>
            </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
