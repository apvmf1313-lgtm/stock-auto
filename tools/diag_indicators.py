# 진단용: 모의계좌 3개 규칙의 현재 지표값 출력 (읽기 전용)
import sys, pandas as pd, yfinance as yf
sys.path.insert(0, "stock_auto")
from stockauto.signals import sma, rsi, smart_ratio
T = {"삼성전자":("005930.KS","005930"),"SK하이닉스":("000660.KS","000660"),"DB하이텍":("000990.KS","000990"),
     "한미반도체":("042700.KS","042700"),"리노공업":("058470.KQ","058470"),"KODEX 200":("069500.KS","069500")}
for n,(y,c) in T.items():
    h = yf.Ticker(y).history(start="2025-12-01", end="2026-12-05", auto_adjust=False)
    px = pd.DataFrame({"close":h["Close"],"volume":h["Volume"]}); px.index = px.index.tz_localize(None).normalize()
    try:
        f = pd.read_csv(f"docs/flows/{c}.csv", parse_dates=["date"]).set_index("date")
    except FileNotFoundError: f=None
    cl=px["close"]; s5,s20,s60=sma(cl,5),sma(cl,20),sma(cl,60); r=rsi(cl,14); sr=smart_ratio(px,f,20)
    for i in [-3,-2,-1]:
        print(f"ROW|{n}|{cl.index[i].date()}|close={cl.iloc[i]:.0f}|sma5={s5.iloc[i]:.0f}|sma20={s20.iloc[i]:.0f}|sma60={s60.iloc[i]:.0f}|rsi={r.iloc[i]:.1f}|smart20={sr.iloc[i]:.4f}")
    # 20일선이 60일선을 따라잡으려면: 향후 가격이 일정(p)하다고 가정할 때 필요한 p 대략치 (다음 1거래일 교차 기준)
    c20=cl.iloc[-19:].sum(); c60=cl.iloc[-59:].sum()
    # (c20+p)/20 > (c60+p)/60  ->  p*(1/20-1/60) > c60/60 - c20/20
    p=(c60/60-c20/20)/(1/20-1/60)
    print(f"NEED|{n}|내일 종가가 {p:.0f} 넘으면 20>60 (현재 {cl.iloc[-1]:.0f})")
    print(f"MIN60|{n}|60일 최고 {cl.iloc[-60:].max():.0f} 최저 {cl.iloc[-60:].min():.0f} 20일전 {cl.iloc[-21]:.0f} 60일전 {cl.iloc[-61]:.0f}")
print("---SIM")
for n,(y,c) in T.items():
    cl = yf.Ticker(y).history(start="2025-12-01", end="2026-12-05", auto_adjust=False)["Close"].reset_index(drop=True)
    out=[]
    for g in [0.0, 0.10, 0.20]:
        s=list(cl); p=s[-1]*(1+g); k=None
        for d in range(1,121):
            s.append(p); a=pd.Series(s)
            if a.iloc[-20:].mean()>a.iloc[-60:].mean(): k=d; break
        out.append(f"{int(g*100)}%:{k}")
    print(f"SIM|{n}|" + " ".join(out))
