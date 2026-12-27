"""Run from trajectory/ with Python 3.10+. No external dependencies."""
import csv, json, math, random, hashlib
from datetime import datetime, timedelta, timezone
from collections import defaultdict, Counter
from functools import cache
from pathlib import Path
from statistics import mean, pstdev

sector={r['Symbol']:r['Industry'] for r in csv.DictReader(open('members.csv'))}
def read(s,folder="cache"):
    raw=Path(folder,s+'.json').read_bytes()
    r=json.loads(raw)['chart']['result'][0]
    assert r['meta']['currency']=='INR'
    q=r['indicators']['quote'][0]
    bars={}
    for i,(ts,a) in enumerate(zip(r['timestamp'],r['indicators']['adjclose'][0]['adjclose'])):
        if not a: continue
        date=datetime.fromtimestamp(ts,timezone(timedelta(hours=5.5))).date()
        assert date.year<=2024 and date not in bars
        k=a/q['close'][i]
        bars[date]=(q['open'][i]*k,q['low'][i]*k,a,q['volume'][i])
    hashes[s]=hashlib.sha256(raw).hexdigest()
    return bars

hashes={}
raw={s:read(s) for s in [*sector,'INDEX']}
dates=sorted(set.union(*(set(b) for b in raw.values())))
B={s:[bars.get(d) for d in dates] for s,bars in raw.items()}
Path('hashes.json').write_text(json.dumps(hashes,indent=2))
print(len(dates),'sessions, missing index:',[str(d) for d in dates if d not in raw['INDEX']])
def sign(x): return (x>0)-(x<0)

# Each vote is an integer in [-20,20]. No rounding at the BUY boundary.
F={}
idx=[]
for i,b in enumerate(B['INDEX']):
    if b: idx.append(b[2])
    if b and len(idx)>=100:
        F[i]=(idx[-1]/idx[-21],20*sign(idx[-1]*100-sum(idx[-100:])))
votes=defaultdict(dict)
signals=defaultdict(list)
paths={}
archive=defaultdict(list)
def add_stock(s):
    c=[]; v=[]
    for t,b in enumerate(B[s]):
        if not b: continue
        o,l,a,vol=b
        c.append(a); v.append(vol)
        if len(c)<200 or t not in F: continue
        rel,regime=F[t]
        f=(20*sign(4*sum(c[-50:])-sum(c[-200:])),
           sum(sign(c[j]-c[j-1]) for j in range(-20,0)),
           20*sign(a-o) if vol*20>sum(v[-21:-1]) else 0,
           20*sign(a/c[-21]-rel),regime)
        votes[t][s]=f
        if sum(f)<60 or dates[t].year<2017: continue
        signals[t].append(s)
        if all(s in votes[j] for j in range(t-4,t)):
            p=tuple(votes[j][s] for j in range(t-4,t))
            paths[t,s]=(sum(p,()),tuple(map(sum,zip(*p))))
            archive[f].append((t,s))
for s in sorted(sector): add_stock(s)
for rows in archive.values(): rows.sort()

def exit_price(s,t,start,entry):
    o,l,*_=B[s][t]
    stop=.95*entry
    if t>start and (t-start>=5 or sum(votes[t-1].get(s,(1,)))<=0 or o<=stop):
        return o,'open'
    if l<=stop: return stop,'stop'
    return None,None

@cache
def outcome(t,s):
    entry=B[s][t+1][0]
    for j in range(t+1,t+7):
        price,_=exit_price(s,j,t+1,entry)
        if price: return j,price/entry

@cache
def nearest(t,s,mode):
    k=int(mode=='average')
    query=paths[t,s][k]
    pool=[]
    for j,x in archive[votes[t][s]]:
        if j+6>=t-4: break  # conservative full embargo even after early stops
        dist=sum((a-b)**2 for a,b in zip(query,paths[j,x][k]))
        pool.append((dist,j,x))
    used=set(); chosen=[]
    for dist,j,x in sorted(pool):
        end,gross=outcome(j,x)
        interval=range(j-4,end+1)
        if used.isdisjoint(interval):
            chosen.append((j,x,gross,dist))
            used.update(interval)
            if len(chosen)==20: return chosen
    return []

def select(t,held,mode,fee,log):
    counts=Counter(sector[x] for x in held)
    accepted=[]
    candidates=sorted((s for s in signals[t] if s not in held),
                      key=lambda s:(-sum(votes[t][s]),s))
    for s in candidates:
        if len(held)+len(accepted)>=6: break
        if counts[sector[s]]<3:
            accepted.append(s); counts[sector[s]]+=1
    original=accepted.copy()
    if mode=='baseline' or not accepted or len(held)+len(accepted)<6: return accepted
    f=votes[t][accepted[-1]]
    group=[s for s in candidates if votes[t][s]==f]
    incumbents=[s for s in original if s in group]
    if len(group)==len(incumbents): return accepted
    scores={}
    for s in group:
        if (t,s) not in paths: break
        if mode=='change': scores[s]=sum(f)-sum(votes[t-1][s])
        else:
            matches=nearest(t,s,mode)
            if not matches: break
            scores[s]=mean(m[2] for m in matches)*(1-fee)/(1+fee)-1
    if len(scores)==len(group):
        for s in incumbents: counts[sector[s]]-=1
        winners=[]
        for s in sorted(group,key=lambda x:(-scores[x],x)):
            if counts[sector[s]]<3:
                counts[sector[s]]+=1; winners.append(s)
                if len(winners)==len(incumbents): break
        if len(winners)==len(incumbents):
            accepted=[s for s in accepted if s not in group]+winners
    log.append((dates[t],','.join(original),','.join(accepted),int(set(original)!=set(accepted)),
                int(len(scores)==len(group)),json.dumps(scores)))
    return accepted

def replay(year,mode,fee,switch=None):
    cash=equity=peak=week=1e6
    held={}; paused=halted=False; log=[]; daily=[]; trades=0
    last=[i for i,d in enumerate(dates) if d.year==year+1][-1]
    for i,d in enumerate(dates):
        if not year<=d.year<=year+1: continue
        if d.isocalendar()[:2]!=dates[i-1].isocalendar()[:2]: week=equity
        # Reserve slots at signal close. No same-open recycling of exiting slots.
        orders=[]
        if not halted and not paused and i+5<=last and dates[i-1].year>=year:
            orders=select(i-1,held,mode,fee,log)
            if switch is not None:
                pair=switch(i,held,orders,fee)
                if pair:
                    old,new=pair
                    qty,_,_=held.pop(old)
                    cash+=qty*B[old][i][0]*(1-fee)
                    orders.append(new)
        for s,(qty,start,entry) in list(held.items()):
            price,reason=exit_price(s,i,start,entry)
            if halted or price:
                cash+=qty*(B[s][i][0] if halted else price)*(1-fee)
                del held[s]
        for s in orders:
            price=B[s][i][0]
            size=.045 if equity<=.94*peak else .09
            qty=math.floor(min(size*equity,cash)/(price*(1+fee)))
            if qty<=0: continue
            cash-=qty*price*(1+fee); trades+=1
            stop,_=exit_price(s,i,i,price)
            if stop: cash+=qty*stop*(1-fee)
            else: held[s]=(qty,i,price)
        assert cash>=-1e-6 and len(held)<=6
        invested=sum(q*B[s][i][2] for s,(q,_,_) in held.items())
        prev=equity; equity=cash+invested; peak=max(peak,equity)
        paused=equity<=.98*prev or equity<=.96*week
        halted |= equity<=.90*peak
        daily.append((d,equity/prev-1,equity,invested/equity,int(halted)))
    assert not held
    return daily,log,trades

def sharpe(r):
    return math.sqrt(252)*sum(r)/len(r)/pstdev(r) if pstdev(r) else 0
def metrics(r):
    nav=high=1; dd=0
    for x in r:
        nav*=1+x; high=max(nav,high); dd=max(dd,1-nav/high)
    return [round(nav-1,6),round(sharpe(r),4),round(dd,6)]
def writer(name,header):
    f=csv.writer(open(name+'.csv','w',newline=''))
    f.writerow(header.split())
    return f
def run():
    daily=writer('daily','bps window model date return equity exposure halted')
    ties=writer('ties','bps window model date baseline chosen changed supported estimates')
    summary=writer('summary','bps window model return sharpe drawdown exposure trades ties supported changed halted_days')
    models=['baseline','change','average','ordered']
    for bp in [10,20]:
        pooled={}
        for mode in models:
            total=[]; logs=[]; n=0
            for year in [2019,2021,2023,'all']:
                if year!='all':
                    rows,log,trades=replay(year,mode,bp/10000)
                    total+=rows; logs+=log; n+=trades
                    daily.writerows([bp,year,mode,*r] for r in rows)
                    ties.writerows([bp,year,mode,*r] for r in log)
                else: rows,log,trades=total,logs,n
                r=[x[1] for x in rows]
                summary.writerow([bp,year,mode,*metrics(r),round(mean(x[3] for x in rows),5),
                                  trades,len(log),sum(x[4] for x in log),sum(x[3] for x in log),sum(x[4] for x in rows)])
            pooled[mode]=r
        if bp==10:
            bootstrap(pooled)
def bootstrap(pooled):
    rng=random.Random(123)
    out=writer('bootstrap','control delta_sharpe low high')
    def fast(r):
        m=sum(r)/len(r)
        return math.sqrt(252)*m/math.sqrt(sum(x*x for x in r)/len(r)-m*m)
    n=len(pooled['ordered'])
    diffs=defaultdict(list)
    for _ in range(2000):
        starts=[rng.randrange(n-19) for _ in range(math.ceil(n/20))]
        sim={k:fast([x for i in starts for x in r[i:i+20]][:n]) for k,r in pooled.items()}
        for k in pooled:
            if k!='ordered': diffs[k].append(sim['ordered']-sim[k])
    for k,values in diffs.items():
        v=sorted(values)
        out.writerow([k,sharpe(pooled['ordered'])-sharpe(pooled[k]),v[49],v[1949]])
if __name__=='__main__': run()
