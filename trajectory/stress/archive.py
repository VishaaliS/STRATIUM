from concurrent.futures import ThreadPoolExecutor
import subprocess
from pathlib import Path
def fetch(m):
    p=Path('/tmp/stratstress',m+'.parquet')
    if not p.exists():
        subprocess.run(['curl','--retry','3','-fsSL','https://raw.githubusercontent.com/floyds1995/Auto-Index-Constituents-Tracker/main/NSE/RawDataOHLCV/parquet/'+m+'.parquet','-o',str(p)],check=True)
with ThreadPoolExecutor(6) as pool:
    list(pool.map(fetch,[f'{y}-{m:02}' for y in range(2017,2024) for m in range(1,13) if (y,m)<=(2023,7)]))
import duckdb
duckdb.sql("""copy (select date::date as date,open,low,close,volume from '/tmp/stratstress/*.parquet'
where symbol='HDFC' and series='EQ' order by date) to 'HDFC.csv' (header)""")
