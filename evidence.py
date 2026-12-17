"""Session alignment, secondary-source checks and dated procurement evidence."""
from datetime import date, datetime, timedelta, time
from decimal import Decimal
from urllib.parse import urlsplit
from collections import defaultdict
from inputs import IST
from engine import check, symbol, num

HOLIDAYS={
    2025:set('0226 0314 0331 0410 0414 0418 0501 0815 0827 1002 1022 1105 1225'.split()),
    2026:set('0115 0126 0303 0326 0331 0403 0414 0501 0528 0626 0914 1002 1020 1110 1124 1225'.split())}
EXTRA={'2025-02-01','2026-02-01','2026-11-08'}

def sessions(first,last):
    check(first<=last and first.year in HOLIDAYS and last.year in HOLIDAYS,'No built-in calendar for this range')
    days=[]
    while first<=last:
        if str(first) in EXTRA or (first.weekday()<5 and first.strftime('%m%d') not in HOLIDAYS[first.year]):
            days.append(first)
        first+=timedelta(days=1)
    return days

def assess(days,book,reference,custom=None):
    notes=[]
    if custom is not None:
        expected=[date.fromisoformat(x['date']) for x in custom]
        check(expected and sorted(set(expected))==expected,'Invalid custom sessions')
        expected=[d for d in expected if days[0]<=d<=days[-1]]
    elif days[0].year in HOLIDAYS and days[-1].year in HOLIDAYS:
        expected=sessions(days[0],days[-1])
    else:
        expected=None
        notes.append('Calendar unavailable for full range')
    if expected is not None:
        missing=sorted(set(expected)-set(days))
        extra=sorted(set(days)-set(expected))
        if missing: notes.append(f'{len(missing)} missing sessions from {missing[0]}')
        if extra: notes.append(f'{len(extra)} unexpected dates from {extra[0]}')
    seen=set()
    positions={d:i for i,d in enumerate(days)}
    for r in reference:
        d=date.fromisoformat(r['date'])
        s=symbol(r['symbol'])
        check((s,d) not in seen and d in positions and s in book,'Unexpected or duplicate reference')
        seen.add((s,d))
        actual=book[s][positions[d]]
        for i,k in enumerate(('open','close','volume')):
            if abs(actual[i]-num(r[k]))>(0.05000001 if i<2 else 0):
                notes.append(f'{s} {d} {k} mismatch')
    if not seen: notes.append('Single price source')
    elif len(seen)!=len(days)*len(book): notes.append('Reference coverage incomplete')
    for s,b in book.items():
        for i in range(1,len(days)):
            if abs(b[i][0]/b[i-1][1]-1)>=.2:
                notes.append(f'{s} {days[i]} gap of 20% or more, check adjustment')
    return notes

def cases(rows,cutoff):
    groups=defaultdict(list)
    for x in rows:
        t=datetime.fromisoformat(x['available_at'])
        check(t.tzinfo is not None,'Missing publication offset')
        t=t.astimezone(IST)
        if t>cutoff:continue
        key=x['case_id'].strip()
        check(key and x['stage'] in ('NOTICE','AWARD','FILING','CANCELLED','AMENDMENT'),'Invalid case')
        u=urlsplit(x['url'])
        check(u.scheme=='https' and u.hostname,'Document URL required')
        amount=Decimal(x['crore']) if x['crore'] else None
        check(amount is None or (amount.is_finite() and amount>0),'Invalid award value')
        groups[key].append((t,symbol(x['symbol']),x['stage'],amount,x['url']))
    out=[]
    for key,records in sorted(groups.items()):
        records=sorted(set(records),key=lambda v:v[0])
        names={x[1] for x in records}
        stages={x[2] for x in records}
        claims=[x for x in records if x[2] in ('AWARD','FILING')]
        amounts={x[3] for x in claims}
        ok=False
        if 'CANCELLED' in stages: status='CANCELLED'
        elif 'AMENDMENT' in stages:status='REVIEW AMENDMENT'
        elif len(names)!=1 or len(amounts)>1:status='CONFLICT'
        elif not {'AWARD','FILING'}<=stages:status='UNCONFIRMED'
        elif None in amounts or not any(a[4]!=f[4] for a in claims for f in claims if a[2]=='AWARD' and f[2]=='FILING'):
            status='CHECK DOCUMENTS'
        else:status='DOCUMENTS MATCH';ok=True
        out.append(dict(case=key,symbol=', '.join(sorted(names)),status=status,
            crore=str(next(iter(amounts))) if ok else None,latest=records[-1][0].isoformat(),
            documents=[dict(available_at=t.isoformat(),stage=stage,url=url,symbol=s,crore=str(v) if v else None)
                       for t,s,stage,v,url in records]))
    return out

def reaction(case,bars):
    check(case['status']=='DOCUMENTS MATCH','Unresolved contract')
    t=datetime.fromisoformat(case['latest']).astimezone(IST)
    by_day={}
    for row in bars:
        if row['symbol']!=case['symbol']:continue
        d=date.fromisoformat(row['date'])
        check(d not in by_day,'Duplicate event bar')
        by_day[d]=num(row['open']),num(row['close'])
    check(by_day,'No prices')
    days=sessions(min(by_day),max(by_day))
    check(days==sorted(by_day),'Incomplete event window')
    later=[i for i,d in enumerate(days) if d>t.date()]
    check(later and later[0]>0 and days[later[0]-1]<=t.date(),'Missing event baseline or next open')
    j=later[0]
    prior=by_day[days[j-1]][1]
    op,cl=by_day[days[j]]
    return dict(session=str(days[j]),prior_close=prior,opening=op,close=cl,
                gap_pct=round(100*(op/prior-1),3),intraday_pct=round(100*(cl/op-1),3))
