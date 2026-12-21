"""Pure EOD experiments. No trading interface."""
from math import log, sqrt, exp, isfinite
from statistics import NormalDist, mean, median
from datetime import date, datetime, timezone, timedelta
from typing import NamedTuple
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

_IST = timezone(timedelta(hours=5, minutes=30))


class _Quote(NamedTuple):
    spot: float
    lot: int
    rate: float
    bid: float
    ask: float
    quoted: datetime | None
    observed: datetime | None
    bid_size: int | None
    ask_size: int | None


def _quantity(value):
    check(re.fullmatch(r'[0-9]+', str(value)) and int(value) > 0, 'Use positive whole lot and quote sizes')
    return int(value)


def _quote(x, day, cutoff):
    spot, bid, ask = (num(x[k]) for k in ('spot', 'bid', 'ask'))
    lot, rate = _quantity(x['lot']), float(x['rate'])
    check(0 <= rate <= .3 and ask >= bid, 'Invalid contract')
    fields = ('quoted_at', 'observed_at', 'bid_size', 'ask_size')
    timing = [x.get(k) not in (None, '') for k in fields]
    if not any(timing):
        return _Quote(spot, lot, rate, bid, ask, None, None, None, None)
    check(all(timing), 'Supply both quote timestamps and both sizes')
    quoted, observed = (datetime.fromisoformat(x[k]) for k in fields[:2])
    check(all(t.tzinfo and t.astimezone(_IST).date() == day for t in (quoted, observed)),
          'Offset timestamps must match the option date in IST')
    check(cutoff is None or (cutoff.tzinfo and observed <= cutoff), 'Option snapshot after cutoff')
    check(0 <= (observed - quoted).total_seconds() <= 60, 'Stale or future option quote')
    return _Quote(spot, lot, rate, bid, ask, quoted, observed,
                  _quantity(x['bid_size']), _quantity(x['ask_size']))


def _parity(quotes, strikes, t):
    """Find a forward consistent with every paired bid and ask before fitting IV."""
    first = next(iter(quotes.values()))
    if first.observed is None:
        return dict(timed=False, model='Date only · unverified timing and parity · zero dividends',
                    observed_at=None, age_seconds=None, forward=None, forward_low=None, forward_high=None)
    timestamps = [q.quoted for q in quotes.values()]
    check((max(timestamps) - min(timestamps)).total_seconds() <= 2, 'Unsynchronized option quotes')
    check(len(strikes) >= 2 and len(quotes) == len(strikes) * 2,
          'Parity requires at least two strikes with calls and puts at every strike')
    carry = exp(first.rate * t)
    intervals = []
    for k in strikes:
        call, put = quotes[k, 'CE'], quotes[k, 'PE']
        intervals.append((k + carry * (call.bid - put.ask), k + carry * (call.ask - put.bid)))
    lo = max(low for low, _ in intervals)
    hi = min(high for _, high in intervals)
    check(isfinite(lo) and isfinite(hi) and lo > 0 and lo <= hi + 1e-10, 'Put–call parity failed')
    if lo > hi:  # Floating-point noise for zero-spread model quotes.
        lo = hi = (lo + hi) / 2
    estimate = median((low + high) / 2 for low, high in intervals)
    return dict(timed=True, model='Synchronized · parity forward',
                observed_at=first.observed.isoformat(),
                age_seconds=(first.observed - min(timestamps)).total_seconds(),
                forward=min(max(estimate, lo), hi), forward_low=lo, forward_high=hi)


def chain(rows, asof, *, check_atm=True, cutoff=None):
    groups = defaultdict(dict)
    for x in rows:
        d, e = map(date.fromisoformat, (x['date'], x['expiry']))
        s, k, side = symbol(x['symbol']), num(x['strike']), x['side']
        check(d <= asof and e > d, 'Invalid contract date')
        g = groups[s, d, e]
        check(side in ('CE', 'PE') and (k, side) not in g, 'Duplicate or invalid side')
        q = _quote(x, d, cutoff)
        if g:
            first = next(iter(g.values()))
            check((first.spot, first.lot, first.rate, first.observed) ==
                  (q.spot, q.lot, q.rate, q.observed), 'Inconsistent snapshot')
        g[k, side] = q

    series = defaultdict(list)
    for (s, d, e), g in sorted(groups.items()):
        first = next(iter(g.values()))
        spot, lot, r = first.spot, first.lot, first.rate
        t = (e - d).days / 365
        strikes = sorted(k for k, side in g if side == 'CE' and (k, 'PE') in g)
        check(strikes, 'Missing paired strikes')
        model = _parity(g, strikes, t)
        atm = model['forward'] if model['timed'] else spot
        k = min(strikes, key=lambda strike: abs(strike - atm))
        check(not check_atm or abs(k - atm) <= .02 * atm, 'No near ATM pair')

        # Black on the inferred forward via its discounted spot equivalent.
        # Convert Greeks back to quoted spot units at constant proportional carry.
        effective = atm * exp(-r * t) if model['timed'] else spot
        ratio = effective / spot
        fits = {}
        for (strike, side), q in sorted(g.items()):
            iv, (delta, gamma, vega) = implied(effective, strike, t, r, (q.bid + q.ask) / 2, side)
            fits[strike, side] = (iv, delta * ratio, gamma * ratio ** 2, vega)
        legs = [fits[k, side] for side in ('CE', 'PE')]
        iv = mean(leg[0] for leg in legs)
        hist = series[s, (e - d).days, model['timed']]
        prior = [x[0] for x in hist[-252:]]
        rank = pct = None
        if len(prior) == 252 and max(prior) > min(prior):
            rank = round(100 * (iv - min(prior)) / (max(prior) - min(prior)), 2)
            pct = round(100 * sum(x < iv for x in prior) / len(prior), 2)
        wings = []
        for side, target in [('PE', -.25), ('CE', .25)]:
            leg = min((v for (_, a), v in fits.items() if a == side), key=lambda v: abs(v[1] - target))
            if abs(leg[1] - target) <= .05:
                wings.append(leg[0])
        skew = round(100 * (wings[0] - wings[1]), 3) if len(wings) == 2 else None
        delta, gamma, vega = [round(sum(y) * lot, 5) for y in zip(*(leg[1:] for leg in legs))]
        call, put = g[k, 'CE'], g[k, 'PE']
        call_mid, put_mid = (call.bid + call.ask) / 2, (put.bid + put.ask) / 2
        debit = (call.ask + put.ask) * lot
        spread = (call.ask - call.bid + put.ask - put.bid) * lot
        hist.append((iv, dict(
            symbol=s, date=str(d), expiry=str(e), strike=k, spot=spot, lot=lot, rate=r,
            call=call.ask, put=put.ask, iv_pct=round(iv * 100, 3), rank=rank, percentile=pct,
            skew_pp=skew, delta=delta, gamma=gamma, vega=vega, debit=round(debit, 2),
            call_mid=call_mid, put_mid=put_mid, premium_mid=call_mid + put_mid,
            spread_pct=round(100 * spread / debit, 2), pair_count=len(strikes),
            bid_size=min(call.bid_size, put.bid_size) if model['timed'] else None,
            ask_size=min(call.ask_size, put.ask_size) if model['timed'] else None, **model)))
    return [a for h in series.values() for _, a in h]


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
        lot = int(a['CE']['lot'])
        timed = bool(a['CE'].get('observed_at'))
        if len(b) == 2 and lot == int(b['CE']['lot']) and timed == bool(b['CE'].get('observed_at')):
            if not timed or all(min(int(a[x]['ask_size']), int(b[x]['bid_size'])) >= lot for x in a):
                pnl = round(sum(float(b[x]['bid']) - float(a[x]['ask']) for x in a) * lot, 2)
        result.append(dict(symbol=s,start=d,end=nd,expiry=e,strike=k,pnl_before_fees=pnl,timed=timed))
    return result
