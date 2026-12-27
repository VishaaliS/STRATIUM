"""Historical NIFTY 50 switch study. Run from trajectory/."""
import csv
from collections import defaultdict, Counter
from statistics import mean
from pathlib import Path
import numpy as np
import study as e
from historical import hist, removals, D, T, base
out=Path('switching')
e.signals=[[s for s in group if sum(base[t].get(s,()))>=60 and s not in removals.get(t+1,())]
           for t,group in enumerate(hist)]
def score(t,s): return sum(base[t][s])
def opening(t,s): return e.B[s][t][0]
def save(name,header,rows):
    with (out/(name+'.csv')).open('w',newline='') as f:
        w=csv.writer(f); w.writerow(header.split()); w.writerows(rows)

# Shadow trades have no portfolio gate. Store labels by maturity, never by entry.
mature=defaultdict(list)
for i in range(1,T-5):
    if D[i-1].year<2019: continue
    for s in e.signals[i-1]:
        end,g=e.outcome(i-1,s)
        for j in range(i,min(i+5,end+1)):
            if s not in base[j-1] or score(j-1,s)<=0 or s in removals.get(j,()): continue
            mature[end].append(((j-i,score(j-1,s)//20),g*opening(i,s)/opening(j,s)-1))
estimates={}
sums=Counter(); counts=Counter()
for t in range(T):
    for key,r in mature[t-1]:
        sums[key]+=r; counts[key]+=1
    estimates[t]={key:(sums[key]/n,n) for key,n in counts.items() if n>=20}

def choose(i,held,orders,fee):
    t=i-1
    if not held or len(held)+len(orders)!=6: return
    if any(i-start>=5 or s in removals.get(i,()) or s not in base[t] or score(t,s)<=0
           for s,(_,start,_) in held.items()): return
    old=min(held,key=lambda s:(score(t,s),s))
    used=Counter(e.sector[s] for s in [*held,*orders] if s!=old)
    possible=[s for s in e.signals[t] if s not in held and s not in orders and used[e.sector[s]]<3]
    if not possible: return
    new=min(possible,key=lambda s:(-score(t,s),s))
    _,start,entry=held[old]
    a,b=score(t,old),score(t,new)
    hold=estimates[t].get((i-start,a//20))
    buy=estimates[t].get((0,b//20))
    # Selling incumbent immediately and buying challenger costs two extra sides.
    ratio=(1-fee)/(1+fee)
    forecast=((1+buy[0])*ratio-(1+hold[0]))*(1-fee) if buy and hold else None
    selected=(forecast is not None and forecast>0) if policy in ('switch','combined') else b-a>=int(policy)
    gap=any(opening(i,s)<=.95*p for s,(_,_,p) in held.items())
    taken=selected and not gap
    audit.append((bp,policy,D[t],D[i],old,new,a,b,i-start,hold and hold[1],buy and buy[1],
                  forecast,int(gap),int(taken),start,entry,i))
    if taken: return old,new

# This diagnostic runs after all portfolio decisions.
def shadow(row):
    *fields,start,entry,i=row
    bp,policy,_,_,old,new=fields[:6]
    fee=bp/10000
    for j in range(i,start+6):
        price,_=e.exit_price(old,j,start,entry)
        if price: break
    assert price
    h=price/opening(i,old)
    end,g=e.outcome(i-1,new)
    net=(g*(1-fee)/(1+fee)-h)*(1-fee)
    return [*fields,D[j],D[end],g-h,net]

ref=list(csv.DictReader(open('stress/results.csv')))
daily=[]; results=[]; audit=[]; paths={}
for bp in [10,20,0]:
    for policy in ['baseline','change','switch','combined','1','10','20','30','40','50','60','80']:
        mode='change' if policy in ('change','combined') else 'baseline'
        callback=None if policy in ('baseline','change') else choose
        allrows=[]; total=0; switches=0
        for y in [2019,2021,2023,'all']:
            if y=='all':
                rows,n,count=allrows,total,switches
            else:
                before=len(audit)
                rows,_,n=e.replay(y,mode,bp/10000,callback)
                count=sum(r[13] for r in audit[before:])
                switches+=count; total+=n; allrows+=rows
                daily.extend((bp,policy,*r) for r in rows)
            r=[row[1] for row in rows]
            metrics=e.metrics(r)
            if bp and not callback:
                prev=next(q for q in ref if q['universe']=='historical' and q['model']==policy and q['bp']==str(bp) and q['window']==str(y))
                assert metrics==[float(prev[k]) for k in ('return','sharpe','drawdown')]
            results.append([bp,policy,y,*metrics,n,count,mean(row[3] for row in rows),sum(row[4] for row in rows)])
        if bp==10: paths[policy]=np.array(r)
for m in ('baseline','change'):
    assert paths[m].tolist()==[float(q['return']) for q in csv.DictReader(open('stress/daily.csv')) if q['universe']=='historical' and q['model']==m]
save('results','bp policy window return sharpe drawdown entries switches exposure halted_days',results)
save('daily','bp policy date return equity exposure halted',daily)
save('pairs','bp policy decision execution old new old_score new_score age hold_examples buy_examples forecast gap_cancel taken hold_exit buy_exit gross_delta net_delta',
     (shadow(row) for row in audit if row[1] in ('switch','combined')))
def sr(r): return np.sqrt(252)*r.mean(axis=-1)/r.std(axis=-1)
n=len(paths['switch'])
indices=(np.random.default_rng(123).integers(n-19,size=(2000,(n+19)//20,1))+np.arange(20)).reshape(2000,-1)[:,:n]
boot={k:sr(v[indices]) for k,v in paths.items()}
save('intervals','model control delta_sharpe low high',((k,m,sr(paths[k])-sr(paths[m]),*np.quantile(boot[k]-boot[m],[.025,.975])) for k in ['switch','combined'] for m in paths if k!=m))

def attribution():
    for m in ('switch','combined'):
        for fee in (0,10,20):
            rows=[shadow(r) for r in audit if r[0]==fee and r[1]==m and r[13]]
            assert all(r[9]>=20 and r[10]>=20 and r[11]>0 and not r[12] and
                       r[2]<r[3]<=min(r[14],r[15]) for r in rows)
            assert len(rows)==next(r[7] for r in results if r[:3]==[fee,m,'all'])
            yield [m,fee,len(rows),sum(r[-1]>0 for r in rows),
                   *[round(mean(r[j] for r in rows)*10000,4) for j in (11,-2,-1)]]
save('attribution','model bp switches wins expected_net_bp realized_gross_bp realized_net_bp',attribution())
