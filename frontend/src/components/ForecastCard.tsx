import { Forecast } from "../api/client";

interface Props {
  forecast: Forecast;
  color: string;
}

const DIR = {
  up: { label: "看涨", icon: "▲", cls: "up" },
  down: { label: "看跌", icon: "▼", cls: "down" },
  flat: { label: "震荡", icon: "◆", cls: "flat" },
};

export default function ForecastCard({ forecast, color }: Props) {
  const p = forecast.prediction;
  const acc = forecast.accuracy;
  if (!p) return null;
  const d = DIR[p.direction] ?? DIR.flat;

  return (
    <div className="forecast-card" style={{ borderColor: color }}>
      <div className="fc-head">
        <span>🔮 大师预测 · <span className="en">Master Forecast</span></span>
        <span className="fc-sub">{p.trade_date} · {p.subject} · 未来{p.horizon_days}个交易日</span>
      </div>

      <div className="fc-body">
        <div className={`fc-dir ${d.cls}`}>
          <span className="fc-icon">{d.icon}</span>
          <span className="fc-label">{d.label}</span>
          <span className="fc-target">{p.target_pct >= 0 ? "+" : ""}{p.target_pct.toFixed(1)}%</span>
        </div>

        <div className="fc-metrics">
          <div className="fc-prob">
            <span className="fc-m-label">主观概率</span>
            <div className="fc-prob-bar">
              <div className="fc-prob-fill" style={{ width: `${p.probability}%`, background: color }} />
            </div>
            <span className="fc-m-value">{p.probability.toFixed(0)}%</span>
          </div>
          {acc.rate !== null && (
            <div className="fc-acc">
              <span className="fc-m-label">历史命中率</span>
              <span className="fc-m-value">
                {acc.hits}/{acc.scored}（{(acc.rate * 100).toFixed(0)}%）
              </span>
            </div>
          )}
          {p.actual_pct !== null && p.actual_pct !== undefined && (
            <div className="fc-acc">
              <span className="fc-m-label">实际结果</span>
              <span className={`fc-m-value ${p.hit ? "pos" : "neg"}`}>
                {p.actual_pct >= 0 ? "+" : ""}{p.actual_pct.toFixed(1)}%（{p.hit ? "命中 ✓" : "未中 ✗"}）
              </span>
            </div>
          )}
        </div>
      </div>

      <p className="fc-reasoning">{p.reasoning}</p>
      <div className="fc-disclaimer">娱乐性预测，不构成投资建议</div>
    </div>
  );
}