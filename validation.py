"""Reproduce the 12-equity study using local authorized copies. No network."""
import csv,json,hashlib,sys
from pathlib import Path
from datetime import date
from engine import market,replay,check,mean
from math import isfinite
from inputs import save
NAMES='RELIANCE TCS HINDUNILVR HDFCBANK HDFC INFY KOTAKBANK BHARTIARTL ITC ICICIBANK SBIN ASIANPAINT'.split()
SOURCE='https://github.com/Ratnesh-bhosale/NIFTY500_dataset/tree/c2fe39b872488f87f9ea855d6ee79ae372fb4e75/Dataset'

def measure(days,book,start,end,bps,window,capital):
    b=replay(days[:end],book,bps,capital,3,window,start)
    ratio=mean(v[end-1][1]/v[start][0] for v in book.values())
    # A fractional, equal-weight 4% buy-and-hold sleeve with the same fee per side.
    bench=4*(ratio*(1-bps/10000)/(1+bps/10000)-1)
    net=100*(b['nav']/capital-1)
    return dict(first=str(days[start]),last=str(days[end-1]),sessions=end-start,window=window,capital=capital,bps=bps,
      scaled=round(bench*b['mean_exposure']/4,4),net=round(net,4),passive=round(bench,4),spread=round(net-bench,4),**{k:b[k] for k in ('drawdown_pct','mean_exposure','cancelled','unaffordable','closed','win_pct','paused')})
def read_panel(folder):
    allrows=[];bad={};hashes={}
    for i,s in enumerate(NAMES):
        f=folder/f'{i:03}_{s}.csv'
        with f.open(encoding='utf-8-sig',newline='') as stream:
            bars=[];invalid=0
            for row in csv.DictReader(stream):
                d=date.fromisoformat(row['Date'])
                try:
                    values=[float(row[k]) for k in ('Open','Close','Volume')]
                    check(all(isfinite(x) and x>0 for x in values),'Invalid record')
                except ValueError:
                    if d.year>=2016:raise
                    invalid+=1
                    continue
                if 2016<=d.year<=2021:
                    bars.append(dict(date=str(d),symbol=s,open=values[0],close=values[1],volume=values[2]))
        bad[s]=invalid
        hashes[s]=hashlib.sha256(json.dumps(bars,sort_keys=True).encode()).hexdigest()
        allrows.extend(bars)
    days,book=market(allrows,date(2021,12,31))
    check(len(book)==12 and days[-1]==date(2021,12,31),'Incomplete panel')
    return days,book,hashes,bad,allrows

def study(folder):
    days,book,hashes,bad,allrows=read_panel(folder)
    cut=next(i for i,d in enumerate(days) if d.year==2020)
    result={}
    for name,a,b in [('Early',50,cut),('Later',cut,len(days)),('Full',50,len(days))]:
        result[name]=[measure(days,book,a,b,fee,20,100000) for fee in (20,40)]
    result['Sensitivity']=[measure(days,book,cut,len(days),20,w,100000) for w in (10,40)]
    return dict(source=SOURCE,hashes=hashes,invalid_pre2016=bad,days=len(days),rows=len(allrows),first=str(days[0]),tests=result)
if __name__=='__main__':
    a=study(Path(sys.argv[1]))
    save(Path('validation.json'),json.dumps(a,indent=2))
    for name,runs in a['tests'].items():
        for r in runs:print(name,r)
