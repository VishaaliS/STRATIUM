import csv,numpy as np
def read(file): return list(csv.DictReader(open(file+'.csv')))
daily=read('daily')
null=read('random')
def sharpe(r):
    return np.sqrt(252)*r.mean(axis=-1)/r.std(axis=-1)
for u in ['fixed','historical']:
    def series(m):return np.array([float(r['return']) for r in daily if r['universe']==u and r['model']==m])
    a=series('126')
    n=len(a)
    rng=np.random.default_rng(123)
    idx=(rng.integers(n-19,size=(2000,(n+19)//20,1))+np.arange(20)).reshape(2000,-1)[:,:n]
    print(u)
    for metric,v in [('sharpe',sharpe(a)),('return',np.prod(1+a)-1)]:
        vals=np.array([float(r[metric]) for r in null if r['universe']==u])
        count=sum(vals>=v)
        print(metric,'actual',round(v,5),'median and 95th percentile',np.quantile(vals,[.5,.95]),'at least as good',count,'of',len(vals),'plus-one tail',(count+1)/(len(vals)+1))
    for model in ('baseline','change'):
        b=series(model)
        print(model,'Sharpe difference',round(sharpe(a)-sharpe(b),5),'95% interval',np.quantile(sharpe(a[idx])-sharpe(b[idx]),[.025,.975]))
extended=read('random_all')
for u in ('fixed','historical'):
    for k in ('63','126','189','252'):
        v=sharpe(np.array([float(r['return']) for r in daily if r['universe']==u and r['model']==k]))
        a=[float(r['sharpe']) for r in extended if r['universe']==u and r['lookback']==k]
        assert len(a)==199
        tail=(1+sum(x>=v for x in a))/200
        print(u,k,'raw',tail,'Bonferroni over four',min(1,4*tail))
