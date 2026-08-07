import { useEffect, useState } from "react";
import { fetchDashboard, DashboardSummary } from "./api/client";
import { RangeKey } from "./components/RangeSelector";
import ArenaPage from "./pages/ArenaPage";
import MasterPage from "./pages/MasterPage";

export default function App() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [range, setRange] = useState<RangeKey>("6M");

  useEffect(() => {
    fetchDashboard()
      .then(setData)
      .catch((e) => setErr(String(e)));
  }, []);

  if (err)
    return (
      <div className="page center">
        <div className="error-box">
          <h2>⚠ 后端尚无数据</h2>
          <p>{err}</p>
          <p>请先运行回测：</p>
          <code>cd backend && .venv/bin/python scripts/run_backtest.py --fresh</code>
        </div>
      </div>
    );
  if (!data) return <div className="page center">加载中…</div>;

  return (
    <div className="page">
      {selected === null ? (
        <ArenaPage
          data={data}
          range={range}
          onRangeChange={setRange}
          onSelectAgent={setSelected}
        />
      ) : (
        <MasterPage
          agentId={selected}
          range={range}
          onRangeChange={setRange}
          onBack={() => setSelected(null)}
        />
      )}

      <footer className="footer">
        初始资金各 ¥100,000,000 · 收盘价撮合 · 佣金双边0.25‰ · 卖出印花税1‰ · 仅供研究娱乐，不构成投资建议
        <div className="credits">
          肖像为 AI 生成油画风插画（非真实照片）· 仅供研究娱乐，不构成投资建议
        </div>
      </footer>
    </div>
  );
}