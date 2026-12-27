"""Shared historical membership and removal handling for trajectory studies."""
import csv, random, json
from datetime import date
from pathlib import Path
from collections import defaultdict

import study as e
D=e.dates
folder=Path('stress')
fixed=set(e.sector)
for proxy,extra in [('SBIN','HDFC YESBANK IBULHSGFIN'),('RELIANCE','HINDPETRO GAIL IOC'),('TATASTEEL','VEDL'),('INFY','LTIM'),('ULTRACEMCO','SHREECEM'),('SUNPHARMA','DIVISLAB'),('BHARTIARTL','INFRATEL'),('','ZEEL UPL')]:
    for s in extra.split():
        e.sector[s]=e.sector[proxy] if proxy else ('Media' if s=='ZEEL' else 'Chemicals')
        if s=='HDFC':
            bars={date.fromisoformat(d):tuple(map(float,vals)) for d,*vals in list(csv.reader(open(folder/'HDFC.csv')))[1:]}
            bars[date(2019,10,27)]=(2114.95,2096.8,2105.35,280920)
            bars[date(2020,11,14)]=(2320.,2304.,2311.25,374286)
        else: bars=e.read(s,folder/'cache')
        e.B[s]=[bars.get(d) for d in D]
        e.add_stock(s)
names=sorted(e.sector)
events={date.fromisoformat(d):(set(a.split()),set(b.split())) for d,a,b,_ in list(csv.reader(open(folder/'events.csv')))[1:]}
events={next(d for d in D if d>=effective):v for effective,v in events.items()}
active=set(next(r[1] for r in csv.reader(open(folder/'list.csv')) if r[0]=='12/31/2018').split(','))
hist=[]; removals={}
for t,d in enumerate(D):
    if d in events:
        gone,new=events[d]
        assert gone<=active and not new&active
        active=(active-gone)|new
        for s in gone: removals.setdefault(t-int(s=='HDFC'),set()).add(s)
    hist.append(sorted(active))
    if d.year>=2019:
        assert len(active)==50
        assert all(e.B[s][t] for s in active),d

assert active==fixed and set(events)<=set(D)
base=e.votes
orig_exit=e.exit_price
def exit_price(s,t,start,price):
    if s in drops.get(t,()): return e.B[s][t][0],'open'
    return orig_exit(s,t,start,price)
drops=removals
e.exit_price=exit_price
start=D.index(next(d for d in D if d.year==2019))-5
T=len(D)
