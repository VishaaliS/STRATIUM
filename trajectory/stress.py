"""Run in trajectory/ with numpy. Reuses the original replay."""
import csv, random, json
from datetime import date
from pathlib import Path
from collections import defaultdict
import numpy as np
import study as e
from historical import D, folder, fixed, names, hist, removals, base, orig_exit, start, T
def exit_price(s,t,start,price):
    if s in drops.get(t,()): return e.B[s][t][0],'open'
    return orig_exit(s,t,start,price)
e.exit_price=exit_price
def returns(s):
    return [np.nan]+[b[2]/a[2]-1 if a and b else np.nan for a,b in zip(e.B[s],e.B[s][1:])]
X=np.array([returns(s) for s in names]).T- np.array(returns('INDEX'))[:,None]
pairs=np.where(np.isfinite(X[1:]).any(axis=1)&np.isfinite(X[:-1]).any(axis=1))[0]+1
ref=list(csv.DictReader(open('leadlag/daily.csv')))
records=[]; null=[]; paths={}; daily=[]
def replay(model,fee=10,seed=None):
    total=[]; entries=0
    for y in (2019,2021,2023):
        rows,_,n=e.replay(y,'change' if model=='change' else 'baseline',fee/10000)
        entries+=n
        total+=rows
        if seed is None:
            records.append([univ,model,fee,y,*e.metrics([r[1] for r in rows]),n])
    r=[row[1] for row in total]
    if seed is not None:
        null.append([univ,model,seed,*e.metrics(r)])
        return
    if univ=='fixed' and model in ('baseline','change',126):
        label='reverse' if model==126 else model
        assert r==[float(x['return']) for x in ref if x['model']==label and int(x['bps'])==fee],model
    records.append([univ,model,fee,'all',*e.metrics(r),entries])
    if fee==10:
        paths[univ,model]=np.array(r)
        daily.extend((univ,model,*row) for row in total)

def setup(members):
    global blocks,elig,cols,choices
    blocks=[]; elig=[]; cols=[]; choices=[]
    for t in range(start,T):
        if t==start or D[t].month!=D[t-1].month: month=t
        if t==month or members[t]!=members[t-1]: blocks.append([t,T,month,members[t]])
        if not np.isfinite(X[t]).any(): continue
        for j,s in enumerate(members[t]):
            if s not in base[t]: continue
            v=base[t][s]
            elig.append(t); cols.append(j)
            choices.append((s,tuple(v[:3]+(a,v[4]) for a in [-20,0,20]),s not in drops.get(t+1,())))
    for a,b in zip(blocks,blocks[1:]): a[1]=b[0]
    elig=np.array(elig); cols=np.array(cols)

def fit(n):
    plans=[]
    for a,b,month,group in blocks:
        ids=[names.index(s) for s in group]
        z=X[:,ids]
        p=pairs[pairs<month][-n:]
        assert len(p)==n
        lag=z[p-1]; now=z[p]
        def norm(x):
            x=x-x.mean(0)
            return x/np.sqrt((x*x).sum(0))
        c=norm(lag).T@norm(now)
        diff=c-c.T
        ranked=np.where((c>0)&(diff>0),diff,-np.inf)
        peers=np.argsort(-ranked,axis=1,kind='stable')[:,:3]
        valid=(ranked>0).sum(1)>=3
        plans.append((a,b,z[a:b],peers,valid))
    return plans

def apply(plans,seed=None):
    rng=np.random.default_rng(seed)
    flags=np.zeros((T,50),dtype=np.int8)
    for a,b,z,peers,valid in plans:
        if seed is not None:
            key=rng.random((50,50))
            np.fill_diagonal(key,2)
            peers=key.argpartition(2,axis=1)[:,:3]
        assert (peers!=np.arange(50)[:,None]).all()
        gap=z[:,peers].mean(2)-z
        flags[a:b]=np.where(np.isfinite(gap)&valid,np.sign(gap),0)
    signals=[[] for _ in D]; votes=[{} for _ in D]
    for t,(s,options,ok),k in zip(times,choices,(flags[elig,cols]+1).tolist()):
        v=options[k]
        votes[t][s]=v
        if ok and sum(v)>=60: signals[t].append(s)
    e.votes,e.signals=votes,signals

def save(file,header,rows):
    with (folder/(file+'.csv')).open('w',newline='') as f:
        w=csv.writer(f); w.writerow(header.split()); w.writerows(rows)
for univ,members,drops in [('fixed',[sorted(fixed)]*T,{}),('historical',hist,removals)]:
    setup(members); times=elig.tolist()
    e.votes=base
    e.signals=[[s for s in members[t] if s not in drops.get(t+1,()) and sum(base[t].get(s,()))>=60] for t in range(T)]
    for m in ['baseline','change']:
        for fee in (10,20): replay(m,fee)
    by_mask={}
    for n in [63,189,252,126]:
        plans=fit(n)
        apply(plans)
        for fee in (10,20): replay(n,fee)
        mask=tuple(plan[-1].tobytes() for plan in plans)
        if mask in by_mask:
            null.extend([[univ,n,*row[2:]] for row in by_mask[mask]])
        else:
            for seed in range(199):
                apply(plans,seed)
                replay(n,seed=seed)
            by_mask[mask]=null[-199:]
    save('results','universe model bp window return sharpe drawdown entries',records)
    save('random_all','universe lookback seed return sharpe drawdown',null)
    save('random','universe seed return sharpe drawdown',[[u,*row] for u,k,*row in null if k==126])
save('daily','universe model date return equity exposure halted',daily)
