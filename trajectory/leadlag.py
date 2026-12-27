"""Run in trajectory/. Keep previous study outputs separate."""
import csv, math, random
from statistics import mean
from collections import defaultdict
from pathlib import Path
import study as e

out=Path('leadlag')
dates,B=e.dates,e.B
base,signals=e.votes,e.signals
original=e.select
names=sorted(e.sector)
def write(name,header,rows):
    with (out/(name+'.csv')).open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(header.split())
        w.writerows(rows)

def ret(s,t):
    return B[s][t][2]/B[s][t-1][2]-1

x=defaultdict(dict)
for t in range(1,len(dates)):
    if B['INDEX'][t] and B['INDEX'][t-1]:
        index=ret('INDEX',t)
        x[t]={s:ret(s,t)-index for s in names if B[s][t] and B[s][t-1]}

def unit(a):
    m=sum(a)/len(a)
    norm=math.sqrt(sum((v-m)**2 for v in a))
    return [(v-m)/norm for v in a] if norm else [0]*len(a)

def fit(t):
    pairs=[j for j in range(2,t) if x[j] and x[j-1]][-126:]
    assert len(pairs)==126 and max(pairs)<t
    valid=[s for s in names if all(s in x[j] and s in x[j-1] for j in pairs)]
    lag={s:unit([x[j-1][s] for j in pairs]) for s in valid}
    now={s:unit([x[j][s] for j in pairs]) for s in valid}
    corr={(a,b):sum(map(float.__mul__,lag[a],now[b])) for a in valid for b in valid if a!=b}
    links={}
    for i in valid:
        for mode in ['network','reverse']:
            ranked=[]
            for j in valid:
                if i==j: continue
                f,r=corr[j,i],corr[i,j]
                if mode=='reverse': f,r=r,f
                if f>0 and f>r: ranked.append((r-f,j,f,r))
            best=sorted(ranked)[:3]
            if len(best)==3:
                links[mode,i]=[j for _,j,_,_ in best]
                for neg,j,f,r in best:
                    edges.append((dates[t],dates[pairs[-1]],mode,i,j,f,r,-neg))
    return links

variants=['network','reverse','broad']
edges=[]; contributions=[]
books={k:(defaultdict(dict),defaultdict(list)) for k in variants}
for t,date in enumerate(dates):
    if date.year<2017: continue
    if date.month!=dates[t-1].month: links=fit(t)
    if not x[t]: continue
    for i,v in base[t].items():
        if i not in x[t]: continue
        for mode in variants:
            peers=([s for s in x[t] if s!=i] if mode=='broad' else links.get((mode,i),[]))
            if any(j not in x[t] for j in peers): continue
            gap=sum(x[t][j] for j in peers)/len(peers)-x[t][i] if peers else 0
            new=v[:3]+(20*e.sign(gap),v[4])
            assert new[:3]+new[4:]==v[:3]+v[4:]
            votes,buy=books[mode]
            votes[t][i]=new
            if sum(new)>=60: buy[t].append(i)
            if mode=='network' and date.year>=2019 and max(sum(v),sum(new))>=60:
                contributions.append((date,i,' '.join(peers),gap,v[3],new[3],sum(v),sum(new)))
write('links','month last_observation model stock peer forward backward difference',edges)
write('votes','date stock leaders gap old_F4 new_F4 old_score new_score',contributions)

def compare(t,held,mode,fee,log):
    orders=original(t,held,mode,fee,log)
    if e.votes is not base:
        active=e.votes,e.signals
        e.votes,e.signals=base,signals
        control=original(t,held,'baseline',fee,[])
        e.votes,e.signals=active
        if set(orders)!=set(control):
            log.append((dates[t],','.join(control),','.join(orders)))
    return orders

e.select=compare
models=['baseline','change']+variants
prior={(int(r['bps']),r['window'],r['model']):r for r in csv.DictReader(open('summary.csv'))}
daily=[]; summary=[]; changed=[]; series={}; exposure={}
for bp in [10,20]:
    for model in models:
        e.votes,e.signals=books.get(model,(base,signals))
        total=[]; n=count=0
        for year in [2019,2021,2023,'all']:
            if year!='all':
                rows,log,trades=e.replay(year,'change' if model=='change' else 'baseline',bp/10000)
                daily.extend((bp,model,*r) for r in rows)
                differences=len(log) if model in variants else 0
                if model in variants: changed.extend((bp,model,*r) for r in log)
                total+=rows; n+=trades; count+=differences
            else: rows,trades,differences=total,n,count
            returns=[r[1] for r in rows]
            stats=e.metrics(returns)
            if model not in variants:
                ref=prior[bp,str(year),model]
                assert stats==[float(ref[k]) for k in ['return','sharpe','drawdown']]
            exp=mean(r[3] for r in rows)
            summary.append((bp,year,model,*stats,round(exp,5),trades,differences if model in variants else '',sum(r[4] for r in rows)))
            if year=='all' and bp==10:
                series[model]=returns; exposure[model]=exp
write('daily','bps model date return equity exposure halted',daily)
write('changes','bps model date baseline chosen',changed)
write('summary','bps window model return sharpe drawdown exposure entries changed_dates halted_days',summary)
write('matched','model exposure return sharpe drawdown',[(m,min(exposure.values()),*e.metrics([a*min(exposure.values())/exposure[m] for a in r])) for m,r in series.items()])

paired=[]
for t,d in enumerate(dates[:-1]):
    if d.year<2019 or not x[t] or dates[t+1].year!=d.year and d.year%2==0: continue
    a,b=set(books['network'][1][t]),set(signals[t])
    if not a-b or not b-a: continue
    def move(group,k):
        return mean((B[s][t+1][0]/B[s][t][2] if k==0 else B[s][t+1][2]/B[s][t+1][0])-1 for s in sorted(group))
    paired.append((d,*(move(a-b,k)-move(b-a,k) for k in (0,1))))
write('timing','date overnight intraday',paired)
print('timing',len(paired),mean(r[1] for r in paired),mean(r[2] for r in paired))
rng=random.Random(123)
diffs=defaultdict(list)
reverse_diffs=defaultdict(list)
n=len(series['network'])
for _ in range(2000):
    starts=[rng.randrange(n-19) for _ in range(math.ceil(n/20))]
    sim={}
    for m,r in series.items():
        sample=[v for j in starts for v in r[j:j+20]][:n]
        mu=sum(sample)/n
        sim[m]=math.sqrt(252)*mu/math.sqrt(sum(v*v for v in sample)/n-mu*mu)
    for m in models:
        if m in ('baseline','change'): reverse_diffs[m].append(sim['reverse']-sim[m])
        if m!='network': diffs[m].append(sim['network']-sim[m])
write('bootstrap','control delta_sharpe low high',[(m,e.sharpe(series['network'])-e.sharpe(series[m]),sorted(v)[49],sorted(v)[1949]) for m,v in diffs.items()])
write('reverse_bootstrap','control delta_sharpe low high',[(m,e.sharpe(series['reverse'])-e.sharpe(series[m]),sorted(v)[49],sorted(v)[1949]) for m,v in reverse_diffs.items()])
def benchmark(path):
    return [(r['bps'],r['model'],r['date'],r['return'],r['equity'],r['halted']) for r in csv.DictReader(open(path)) if r['model'] in ('baseline','change')]
assert benchmark('daily.csv')==benchmark(out/'daily.csv')
assert all(last<month and i!=j and f>0 and diff>0 for month,last,mode,i,j,f,r,diff in edges)
