# 진단용(읽기 전용): 관찰 종목 전체의 매수 조건 도달 현황을 CSV로 출력
import sys, csv, yaml, pandas as pd, yfinance as yf
sys.path.insert(0, "stock_auto")
from stockauto.signals import sma, rsi, smart_ratio
cfg = yaml.safe_load(open("stock_auto/config.yaml", encoding="utf-8"))
rows = []
for w in cfg["watchlist"]:
    n, y, c = w["name"], w["yahoo"], w.get("code")
    try:
        h = yf.Ticker(y).history(start="2025-10-01", end="2026-12-05", auto_adjust=False)
        px = pd.DataFrame({"close": h["Close"], "volume": h["Volume"]}).dropna()
        px.index = px.index.tz_localize(None).normalize()
    except Exception as e:
        print("ERR", n, e); continue
    if len(px) < 70:
        print("SHORT", n, len(px)); continue
    f = None
    if c:
        try: f = pd.read_csv(f"docs/flows/{c}.csv", parse_dates=["date"]).set_index("date")
        except FileNotFoundError: pass
    cl = px["close"]; s20, s60 = sma(cl, 20), sma(cl, 60); r = rsi(cl, 14)
    sr = smart_ratio(px, f, 20).dropna()
    # 가격이 지금 그대로/10% 상승 유지 시 20일선이 60일선 위로 가는 데 걸리는 거래일
    def days(g):
        s = list(cl); p = s[-1] * (1 + g)
        if pd.Series(s).iloc[-20:].mean() > pd.Series(s).iloc[-60:].mean(): return 0
        for d in range(1, 121):
            s.append(p); a = pd.Series(s)
            if a.iloc[-20:].mean() > a.iloc[-60:].mean(): return d
        return ">120"
    rows.append(dict(name=n, group=w.get("group"), date=cl.index[-1].date(), close=round(cl.iloc[-1]),
        sma20=round(s20.iloc[-1]), sma60=round(s60.iloc[-1]), rsi=round(r.iloc[-1], 1),
        smart20=round(sr.iloc[-1], 4) if len(sr) else "", smart_date=sr.index[-1].date() if len(sr) else "",
        days_flat=days(0), days_up10=days(0.10)))
with open("diag.csv", "w", newline="", encoding="utf-8") as fh:
    wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
print("ROWS", len(rows))
for x in rows: print("CSV|" + "|".join(str(v) for v in x.values()))
