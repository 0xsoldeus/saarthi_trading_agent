"""Long-equity position reviews and dated evidence. Never routes an order."""
from collections import defaultdict, deque
from datetime import date
from statistics import median,mean
import math
import thesis
from engine import check, symbol, num

HARD={'AUDITOR_EXIT','DEFAULT','THESIS_BROKEN','CONTRACT_LOSS'}
def dt(x):
    d=date.fromisoformat(x)
    check(str(d)==x,'Use ISO dates')
    return d

def ledger(doc,cutoff):
    """Return open lots, latest valid thesis per uninterrupted holding and realized exits."""
    check(doc.get('version')==1 and isinstance(doc.get('entries'),list),'Expected a Saarthi portfolio v1 file')
    lots=defaultdict(deque);plans={};sales=[];ids=set();last={}
    for e in doc['entries']:
        day=dt(e['date'])
        if day>cutoff:continue
        s=symbol(e['symbol']); key=e['id']
        check(isinstance(key,str) and key and key not in ids,'Missing or duplicate entry identifier')
        ids.add(key)
        check(day>=last.get(s,day),'Enter each company’s trades in chronological order')
        last[s]=day
        q=lots[s]
        kind=e['side']
        if kind=='MARK':
            check(q and num(e['price'])<1e10,'Record a purchase and a valid price first')
            continue
        if kind in ('BUY','SELL'):
            price=num(e['price']);qty=e['quantity'];fees=float(e['fees'])
            check(type(qty)==int and 0<qty<=1e9 and price<1e10 and 0<=fees<price*qty,'Check whole shares, price and fees')
            if kind=='BUY':
                q.append([qty,price+fees/qty,day])
            else:
                net=price-fees/qty
                while qty:
                    check(q,'Sale exceeds shares held')
                    count,cost,start=q[0]
                    used=min(qty,count)
                    sales.append([s,str(start),str(day),used,round((net-cost)*used,2)])
                    q[0][0]-=used;qty-=used
                    if not q[0][0]:q.popleft()
                if not q:plans.pop(s,None)
        else:check(kind=='PLAN' and q,'Update a thesis only for an open holding')
        if kind!='SELL':
            check(e['horizon'] in ('SWING','LONG') and e['thesis'].strip() and e['invalid'].strip(),'Describe the thesis and its failure condition')
            check(0<num(e['trail'])<=100 and num(e['budget'])>0 and dt(e['review'])>=day,'Check risk limits and review date')
            plans[s]={k:e[k] for k in ('date','horizon','thesis','invalid','trail','budget','review')}
    positions={}
    for s,q in lots.items():
        if q:
            n=sum(x[0] for x in q)
            positions[s]=dict(q=n,purchased=str(q[0][2]),cost=sum(x[0]*x[1] for x in q)/n,plan=plans[s])
    return positions,sales

def signals(bars):
    check(len(bars)>=22,'Need 22 sessions for risk checks')
    close=[x[1] for x in bars];vol=[x[2] for x in bars]
    change=100*(close[-1]/close[-21]-1)
    spike=vol[-1]/median(vol[-21:-1])
    reversal=close[-2]>max(close[-22:-2]) and close[-1]<max(close[-22:-2]) and close[-1]/close[-2]<=.97
    flow=mean(c*v for c,v in zip(close[-20:],vol[-20:]))/1e7
    return dict(change=round(change,2),spike=round(spike,2),turnover=round(flow,2),
                rapid=change>=30,heavy=spike>=3,thin=flow<5,reversal=reversal)

def accounts_warning(f):
    if not f:
        return False
    if f.get('financial'):
        return f['stale'] or f['sector_review'][0] in ('VETO', 'CAUTION', 'ABSTAIN')
    return f['stale'] or f['fcf']<0 or f['de'] is None or f['de']>2

def review(a,x,doc=None,events=None):
    end=dt(a['asof'])
    if events is None:
        events=x.get('risk_events', ())
    histories=thesis.history(x.get('disclosures', ()), events, end, x['book'])
    states={s:thesis.resolve(items) for s,items in histories.items()}
    by=defaultdict(list)
    for s,items in histories.items():
        for r in items:
            if r['origin']=='risk_events.csv' and r['kind'] not in thesis.STATES and not r['expired']:
                by[s].append([r['date'],r['kind'],r['source']])
        state=states[s]
        if state['status']=='BROKEN':
            by[s].append([state['date'],state['kind'],state['source']])
    if doc is not None:
        pos,sales=ledger(doc,end)
    else:
        pos={s:dict(q=h['q'],cost=h['cost']) for s,h in a['holdings'].items()}
        sales=[]
    flags={}; positions=[]
    for s,b in x['book'].items():
        m=signals(b)
        kinds={r[1] for r in by[s]}
        reasons=[]
        if m['rapid'] and m['heavy']:reasons.append('Rapid rise with unusual volume')
        if m['thin'] and (m['rapid'] or m['heavy']):reasons.append('Thin liquidity alongside unusual trading')
        if m['reversal']:reasons.append('Prior breakout reversed at least 3% below its breakout close')
        if 'PROMOTION' in kinds and (m['rapid'] or m['heavy'] or 'PROMOTER_SALE' in kinds):
            reasons.append('Promotion coincides with a trading or ownership warning')
        if kinds&{'ASM','GSM'}:reasons.append('Reported exchange surveillance measure')
        state=states.get(s) or thesis.resolve(())
        if state['status']=='BROKEN':
            detail=state['assumption'] or state['fact']
            reasons.append(f"Thesis broken · {detail} · {state['date']} · {state['source']}")
        if (kinds & HARD) - {'THESIS_BROKEN'}:
            reasons.append('Material event requires thesis review')
        if {'PLEDGE_RISE','PROMOTER_SALE'}<=kinds:reasons.append('Reported pledge increase and promoter selling')
        flags[s]=dict(**m,reasons=reasons,events=sorted(by[s]),thesis=state,urgent=bool(kinds&HARD))
    for s,h in pos.items():
        plan=h.get('plan')
        if s not in x['book']:
            reasons=['Add the holding to the price universe']
            for d,kind,source in sorted(by[s]):
                label='Urgent review' if kind in HARD else 'Review'
                reasons.append(f'{label} · {d} · {kind} · {source}')
            if plan and dt(plan['review'])<=end:reasons.append('Thesis review due')
            positions.append(dict(symbol=s,status='NO PRICE',reasons=reasons,**h))
            continue
        b=x['book'][s];p=b[-1][1];cost=h['cost']*h['q'];pnl=p*h['q']-cost
        reasons=list(flags[s]['reasons']);urgent=flags[s]['urgent']
        budget_used=peak=trail_line=None
        if plan:
            start=dt(plan['date'])
            peak=max(r[1] for d,r in zip(x['days'],b) if d>=start)
            trail_line=peak*(1-float(plan['trail'])/100)
            budget_used=max(0,-pnl)/float(plan['budget'])*100
            tolerance=4*math.ulp(max(cost,p*h['q']))
            if pnl<0 and -pnl+tolerance>=float(plan['budget']):urgent=True;reasons.append('Loss budget reached')
            elif pnl<0 and -pnl+tolerance>=.8*float(plan['budget']):reasons.append('At least 80% of loss budget used')
            if p<=trail_line+4*math.ulp(peak):
                reasons.append('Closing drawdown threshold reached')
                urgent |= plan['horizon']=='SWING'
            if plan['horizon']=='SWING' and p<mean(r[1] for r in b[-10:]):reasons.append('Close below 10-session mean')
            if dt(plan['review'])<=end:reasons.append('Thesis review due')
            if start<x['days'][0]:reasons.append('Peak history incomplete')
        else:reasons.append('Define a personal thesis and risk budget')
        f=a['facts'].get(s)
        if accounts_warning(f):
            reasons.append('Review financial sector evidence or filing age' if f.get('financial') else 'Review cash flow, leverage or filing age')
        if not f and plan and plan['horizon']=='LONG':reasons.append('Annual accounts missing')
        if any(c['status']!='DOCUMENTS MATCH' and s in c['symbol'].split(', ') for c in a['cases']):
            reasons.append('Unresolved contract evidence')
        if a['quality'] and not a['demo']:reasons.append('Price verification incomplete')
        if flags[s]['events'] and not reasons:reasons.append('Review recent evidence')
        positions.append(dict(symbol=s,price=p,pnl=round(pnl,2),value=round(p*h['q'],2),peak=peak,trail_line=trail_line,
                budget_used=budget_used,status='EXIT REVIEW' if urgent else 'REVIEW' if reasons else 'MONITOR',
                reasons=reasons,**h))
    return dict(asof=str(end),flags=flags,positions=positions,sales=sales,
                source='Personal ledger' if doc is not None else 'Imported positions')

def attach(a,x,doc=None,events=None):
    a['guard']=review(a,x,doc,events)
    for row in a['watch']:
        flags=a['guard']['flags'][row[0]]['reasons']
        if flags:
            if row[1]=='REVIEW':row[6]='Risk review'
            row[1]='HOLD BACK'
            row[6]+=' · '+' / '.join(flags)
    a['watch'].sort(key=lambda r:(r[1]!='REVIEW',-r[3]))

def prepare(doc,cutoff):
    check(len(doc.get('entries',[]))<=20000,'Too many entries')
    for e in doc['entries']:
        check(dt(e['date'])<=cutoff,'Future portfolio entry')
        check(all(isinstance(e.get(k),str) and len(e[k])<=1000 for k in ('id','symbol','date','side')),'Invalid record')
        if e['side'] in ('BUY','PLAN'):
            check(all(isinstance(e[k],str) and len(e[k])<=1000 for k in ('thesis','invalid','horizon','review')),'Invalid thesis')
    ledger(doc,cutoff)

def bind(a,x,doc):
    import hashlib,json
    a['guard']=review(a,x,doc)
    if 'context' in x:
        import council, memo, riskbook
        council.attach(a,x)
        x['purchases']={h['symbol']:h['purchased'] for h in a['guard']['positions']}
        a['memos']=memo.build(a,x)
        a['riskbook']=riskbook.build(a,x)
    a['id']=hashlib.sha256(json.dumps([a['id'],a['guard']],sort_keys=True).encode()).hexdigest()[:16]
