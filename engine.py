"""Pure EOD experiments. No trading interface."""
from math import log, sqrt, exp, isfinite
from statistics import NormalDist, mean
from datetime import date
from collections import defaultdict
import re

N=NormalDist()
def check(ok,why):
    if not ok: raise ValueError(why)

def num(x):
    v=float(x)
    check(isfinite(v) and v>0,'Expected finite positive value')
    return v

def symbol(s):
    check(re.fullmatch(r'[A-Z0-9][A-Z0-9&._-]{0,39}',s),'Invalid symbol')
    return s

def market(rows,asof):
    book=defaultdict(dict)
    for r in rows:
        d=date.fromisoformat(r['date'])
        s=symbol(r['symbol'])
        check(d<=asof and d not in book[s],'Future or duplicate bar')
        book[s][d]=tuple(num(r[k]) for k in ('open','close','volume'))
    check(book,'Empty market')
    days=sorted(next(iter(book.values())))
    check(len(days)>=65 and all(sorted(b)==days for b in book.values()),'Need 65+ aligned sessions')
    check(all((b-a).days<=7 for a,b in zip(days,days[1:])),'Data gap over 7 days')
    return days,{s:[b[d] for d in days] for s,b in sorted(book.items())}

def scan(b,i,window=20):
    c=b[i][1]
    avg=mean(x[1] for x in b[i-49:i+1])
    high=max(x[1] for x in b[i-window:i])
    turnover=mean(p*v for _,p,v in b[i-19:i+1])
    reasons=[]
    if c<=high: reasons.append(f'below or at prior {window}-close high')
    if c<=avg: reasons.append('weak 50-day trend')
    if turnover<5e7: reasons.append('thin turnover proxy')
    return reasons,turnover,c/avg-1

def replay(days,book,bps=20,capital=100000,limit=3,window=20,start=50):
    # Single cash pool, whole shares. Orders decided at t close, filled at t+1 open.
    fee=num(bps)/10000
    check(fee<0.1,'Excessive cost')
    cash=peak=num(capital)
    slot=cash*.01
    check(window in (10,20,40) and start>=50 and 0<limit<=5,"Invalid replay parameters")
    worst=0
    held={}
    trades=[]
    curve=[]
    paused=False
    exposure=[]
    cancelled=unaffordable=0
    check(start<len(days),"No sessions after warm-up")
    for j in range(start,len(days)):
        i=j-1
        for s,(qty,entry) in list(held.items()):
            b=book[s]
            if paused or b[i][1]<mean(x[1] for x in b[i-9:i+1]):
                p=b[j][0]
                cash+=qty*p*(1-fee)
                trades.append([str(days[j]),s,'EXIT',qty,p,round(qty*(p*(1-fee)-entry),2)])
                del held[s]
        if not paused:
            # Reserve slots at the prior close. Never replace a failed opening
            # fill with another ticker chosen after observing that open.
            eligible=[]
            for s,b in book.items():
                if s in held or len(held)>=4: continue
                objections,_,trend=scan(b,i,window)
                if objections: continue
                qty=int(slot/(b[i][1]*(1+fee)))
                if not qty:
                    unaffordable+=1
                    continue
                eligible.append((-trend,s,qty))
            for _,s,qty in sorted(eligible)[:4-len(held)]:
                p=book[s][j][0]
                if qty*p*(1+fee)>min(slot,cash):
                    cancelled+=1
                    continue
                held[s]=(qty,p*(1+fee))
                cash-=qty*p*(1+fee)
                trades.append([str(days[j]),s,'ENTER',qty,p,None])
        nav=cash+sum(q*book[s][j][1]*(1-fee) for s,(q,_) in held.items())
        exposure.append(100*(nav-cash)/nav)
        peak=max(nav,peak)
        worst=min(worst,nav/peak-1)
        paused |= worst<=-limit/100
        curve.append(round(nav,2))
    closed=[r[-1] for r in trades if r[2]=='EXIT']
    return dict(cancelled=cancelled,unaffordable=unaffordable,mean_exposure=round(mean(exposure),4),
                closed=len(closed),win_pct=round(100*sum(x>0 for x in closed)/len(closed),2) if closed else None,
                nav=curve[-1],drawdown_pct=round(worst*100,3),paused=paused,curve=curve,trades=trades,
                open_positions={s:q for s,(q,_) in held.items()})

def bs(s,k,t,r,v,side):
    a=1 if side=='CE' else -1
    d=(log(s/k)+(r+v*v/2)*t)/(v*sqrt(t))
    z=d-v*sqrt(t)
    price=a*(s*N.cdf(a*d)-k*exp(-r*t)*N.cdf(a*z))
    return price,a*N.cdf(a*d),N.pdf(d)/(s*v*sqrt(t)),s*N.pdf(d)*sqrt(t)/100

def implied(s,k,t,r,p,side):
    lo,hi=.0001,5.
    check(bs(s,k,t,r,lo,side)[0]<p<bs(s,k,t,r,hi,side)[0],'Premium outside IV range')
    for _ in range(55):
        mid=(lo+hi)/2
        if bs(s,k,t,r,mid,side)[0]<p: lo=mid
        else: hi=mid
    return mid,bs(s,k,t,r,mid,side)[1:]

def chain(rows,asof,*,check_atm=True):
    groups=defaultdict(dict)
    for x in rows:
        d,e=map(date.fromisoformat,(x['date'],x['expiry']))
        s=symbol(x['symbol'])
        k,spot,bid,ask=map(num,(x['strike'],x['spot'],x['bid'],x['ask']))
        lot=int(x['lot'])
        r=float(x['rate'])
        t=(e-d).days/365
        check(d<=asof and t>0 and lot>0 and 0<=r<=.3 and ask>=bid,'Invalid contract')
        side=x['side']
        g=groups[s,d,e]
        check(side in ('CE','PE') and (k,side) not in g,'Duplicate or invalid side')
        check(not g or next(iter(g.values()))[:3]==(spot,lot,r),'Inconsistent snapshot')
        iv,greeks=implied(spot,k,t,r,(bid+ask)/2,side)
        g[k,side]=(spot,lot,r,bid,ask,iv,greeks)
    series=defaultdict(list)
    for (s,d,e),g in sorted(groups.items()):
        spot,lot,r=next(iter(g.values()))[:3]
        strikes=sorted(k for k,a in g if a=='CE' and (k,'PE') in g)
        check(strikes,'Missing paired strikes')
        k=min(strikes,key=lambda k:abs(k-spot))
        check(not check_atm or abs(k/spot-1)<=.02,'No near ATM pair')
        legs=[g[k,a] for a in ('CE','PE')]
        iv=mean(x[5] for x in legs)
        hist=series[s,(e-d).days]
        prior=[x[0] for x in hist[-252:]]
        rank=pct=None
        if len(prior)==252 and max(prior)>min(prior):
            rank=round(100*(iv-min(prior))/(max(prior)-min(prior)),2)
            pct=round(100*sum(x<iv for x in prior)/len(prior),2)
        wings=[]
        for a,target in [('PE',-.25),('CE',.25)]:
            leg=min((v for (_,side),v in g.items() if side==a),key=lambda v:abs(v[6][0]-target))
            if abs(leg[6][0]-target)<=.05: wings.append(leg[5])
        skew=round(100*(wings[0]-wings[1]),3) if len(wings)==2 else None
        net=[round(sum(y)*lot,5) for y in zip(*(x[6] for x in legs))]
        debit=sum(x[4] for x in legs)*lot
        hist.append((iv,dict(symbol=s,date=str(d),expiry=str(e),strike=k,spot=spot,lot=lot,rate=r,call=g[k,"CE"][4],put=g[k,"PE"][4],iv_pct=round(iv*100,3),
            rank=rank,percentile=pct,skew_pp=skew,delta=net[0],gamma=net[1],vega=net[2],
            debit=round(debit,2),spread_pct=round(100*sum(x[4]-x[3] for x in legs)*lot/debit,2))))
    return [a for h in series.values() for _,a in h]

def straddles(rows,snapshots):
    """Paired quote changes, one observation ahead, no rolling strikes."""
    quotes=defaultdict(dict)
    dates=defaultdict(set)
    for x in rows:
        s=x['symbol']; d=x['date']
        dates[s].add(d)
        quotes[s,d,x['expiry'],float(x['strike'])][x['side']]=x
    following={}
    for s,ds in dates.items():
        ds=sorted(ds)
        following.update({(s,a):b for a,b in zip(ds,ds[1:])})
    result=[]
    for row in snapshots:
        s,d,e,k=(row[key] for key in ('symbol','date','expiry','strike'))
        nd=following.get((s,d))
        if not nd: continue
        a=quotes[s,d,e,k]; b=quotes[s,nd,e,k]
        pnl=None
        if len(b)==2 and a['CE']['lot']==b['CE']['lot']:
            pnl=round(sum(float(b[x]['bid'])-float(a[x]['ask']) for x in a)*int(a['CE']['lot']),2)
        result.append(dict(symbol=s,start=d,end=nd,expiry=e,strike=k,pnl_before_fees=pnl))
    return result
