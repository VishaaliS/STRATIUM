"""Independent sensitivity probe. Pass ChBhargavi26/trading-system prices.csv.
Development rows only. No orders or returns simulated. Python standard library.
"""
import csv
import sys
from math import sqrt
from statistics import median

def mean(xs):
    return sum(xs) / len(xs)

def deviation(xs):
    mu = mean(xs)
    return sqrt(mean([(x - mu)**2 for x in xs]))

def probe(rows):
    close = [float(r["Close"]) for r in rows]
    volume = [float(r["Volume"]) for r in rows]
    opens = [float(r["Open"]) for r in rows]
    returns = [0] + [close[t]/close[t-1]-1 for t in range(1,len(rows))]
    pressure = [0] + [close[t]/opens[t]-opens[t]/close[t-1] for t in range(1,len(rows))]
    vols = [deviation(returns[max(0,t-19):t+1]) for t in range(len(rows))]
    def sign(x):
        return (x > 0) - (x < 0)
    def score(i, j):
        # Neutralize both overnight and intraday returns, retain volume.
        # Rescale subsequent prices so all later daily returns are unchanged.
        scale = 1 if j > i else 1 + returns[j]
        prices = [close[t] if t < j else close[t]/scale for t in range(i-199,i+1)]
        window = vols[i-99:i+1]
        for t in range(j,i+1):
            window[t-i+99] = deviation([0 if d == j else returns[d] for d in range(t-19,t+1)])
        return sum([
            1 if mean(prices[-50:]) > mean(prices) else -1,
            sign(prices[-1]-prices[-21]),
            sign(returns[i]) if i != j and volume[i] > mean(volume[i-19:i+1]) else 0,
            1 if window[-1] <= median(window) else -1,
            sign(sum(pressure[d] for d in range(i-9,i+1) if d != j)),
        ])
    for i in range(199,len(rows)):
        base = score(i,i+1)
        if base >= 2:
            flips = [rows[j]["Date"] for j in range(i-9,i+1) if score(i,j) < 2]
            yield rows[i]["Date"], base, flips

if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig") as f:
        data = [r for r in csv.DictReader(f) if "2020-01-01" <= r["Date"] < "2026-01-01"]
    assert all(a["Date"] < b["Date"] for a,b in zip(data,data[1:]))
    signals = list(probe(data))
    for threshold in [2,3]:
        group = [f for _,s,f in signals if s >= threshold]
        print("Score >=",threshold,"sensitive to losing BUY at +2:",sum(map(bool,group)),"of",len(group))

