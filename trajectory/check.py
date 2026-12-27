"""Same-state shadow trades, exposure matching and invariants."""
from study import *
from itertools import combinations
bydate={str(d):i for i,d in enumerate(dates)}
deltas=[]
audit=writer('switches','date added displaced difference')
for row in csv.DictReader(open('ties.csv')):
    if row['bps']!='10' or row['model']!='ordered' or row['changed']!='1': continue
    t=bydate[row['date']]
    before,after=[set(row[k].split(',')) for k in ('baseline','chosen')]
    assert len(before)==len(after)
    added,removed=after-before,before-after
    assert len({votes[t][s] for s in added|removed})==1
    for s in added|removed:
        examples=nearest(t,s,'ordered')
        assert len(examples)==20
        used=set()
        for j,x,gross,dist in examples:
            end=outcome(j,x)[0]
            interval=set(range(j-4,end+1))
            assert used.isdisjoint(interval) and end<t-4 and votes[j][x]==votes[t][s]
            used.update(interval)
    def ret(names): return mean(outcome(t,s)[1] for s in names)*.999/1.001-1
    diff=ret(added)-ret(removed)
    audit.writerow([dates[t],','.join(sorted(added)),','.join(sorted(removed)),diff])
    deltas.append(diff)
print('Same-date switches, mean net difference, wins',len(deltas),mean(deltas),sum(x>0 for x in deltas))
series=defaultdict(list)
for r in csv.DictReader(open('daily.csv')):
    if r['bps']=='10': series[r['model']].append(r)
ex={k:mean(float(x['exposure']) for x in v) for k,v in series.items()}
for k,v in series.items():
    assert [x['date'] for x in v]==[x['date'] for x in series['ordered']]
    print(k,'matched',metrics([float(x['return'])*min(ex.values())/ex[k] for x in v]),'first halt',next((x['date'] for x in v if int(x['halted'])),None))
