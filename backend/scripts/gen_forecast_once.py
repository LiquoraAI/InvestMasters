"""一次性生成四位大师当日预测（测试/补跑用）。"""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent))

import warnings
warnings.filterwarnings("ignore")
from datetime import date
from app import forecast
from app.data import akshare_client as akc
from app.engine.backtest import default_agents

for a in default_agents():
    code, name = forecast.SUBJECT[a.id]
    df = akc.fetch_daily(code, "20190101", "20260728", is_etf=True)
    close = df.set_index("date")["close"]
    pred = forecast.generate_prediction(a.id, a.name, name, close)
    if pred:
        forecast.save_prediction(a.id, date(2026, 7, 27), pred)
        print(a.id, pred["direction"], pred["target_pct"], int(pred["probability"]), "|", pred["reasoning"][:70])
        if pred.get("stats"):
            s = pred["stats"]
            print("   base rate: state", s["state"], "n=", s["samples"],
                  "mean %.1f%%" % (s["mean"] * 100), "win %.0f%%" % (s["win_rate"] * 100))
    else:
        print(a.id, "FAILED")
