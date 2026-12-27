import csv, subprocess, json, concurrent.futures, urllib.parse
from pathlib import Path
def fetch(s):
    path=Path('cache',s+'.json')
    if path.exists(): return
    ticker={'INFRATEL':'INDUSTOWER.NS','IBULHSGFIN':'SAMMAANCAP.NS','LTIM':'LTM.NS'}.get(s,s+'.NS')
    for host in ['query1','query2']:
        url=f'https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?period1=1451606400&period2=1735689600&interval=1d'
        data=subprocess.run(['curl','-fsSL','--max-time','20','-A','Mozilla',url],stdout=subprocess.PIPE).stdout
        if data and json.loads(data)['chart']['result']:
            path.write_bytes(data)
            return
    print('Missing',s)
Path('cache').mkdir(exist_ok=True)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    list(pool.map(fetch,'HINDPETRO IBULHSGFIN YESBANK VEDL INFRATEL ZEEL GAIL IOC SHREECEM HDFC UPL DIVISLAB LTIM'.split()))
