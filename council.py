"""Twelve deterministic equity reviews. No broker or model access."""
from datetime import date
from statistics import mean, median
from math import isfinite
from engine import check, symbol

NAMES = ('Value investor','Growth investor','Forensic accountant','Macroeconomist',
         'Technical analyst','Institutional analyst','Market manipulation investigator',
         'Options strategist','Government & corporate intelligence','Market historian',
         "Devil’s advocate",'Chief risk officer')
SCHEMA = 'available,symbol,metric,value,source'
LIMITS = {'repo_change_bp': (45, -2000, 2000), 'institution_change_pp': (120, -100, 100)}
VERSION = '1.1'

def context(rows, end, universe):
    latest, seen = {}, set()
    for r in rows:
        d = date.fromisoformat(r['available'])
        if d > end:
            continue
        k, s = r['metric'], r['symbol']
        check(k in LIMITS, 'Unknown context metric')
        check(s == 'INDIA' if k == 'repo_change_bp' else symbol(s) in universe, 'Context scope mismatch')
        age, lo, hi = LIMITS[k]
        v = float(r['value'])
        check(isfinite(v) and lo <= v <= hi and r['source'].strip(), 'Invalid context evidence')
        key = (s,k)
        check((key,d) not in seen, 'Duplicate context metric')
        seen.add((key,d))
        if (end-d).days <= age and (key not in latest or d > latest[key][0]):
            latest[key] = (d,v,r['source'])
    return latest

def analogues(p):
    # Disjoint ten-session outcomes. Only observations complete by this close.
    def bucket(i):
        return (p[i] >= mean(p[i-49:i+1]), p[i] >= p[i-20])
    current = bucket(len(p)-1)
    returns = [100*(p[i+10]/p[i]-1) for i in range(len(p)-11,48,-10) if bucket(i)==current]
    if len(returns)<10:
        return 'ABSTAIN', f'{len(returns)} comparable periods. Need 10.'
    m = median(returns)
    return ('SUPPORT' if m>1 else 'CAUTION' if m< -1 else 'MIXED',
            f'{len(returns)} similar trend periods. Ten-session median {m:+.2f}%, worst {min(returns):+.2f}%.')

def evaluate(a,s,ctx,h):
    p = a['prices'][s]
    day = a['asof']
    flag = a['guard']['flags'][s]
    f = a['facts'].get(s)
    views = []
    def add(stance='ABSTAIN', reason='Annual accounts missing or stale.', source=''):
        views.append(dict(name=NAMES[len(views)],stance=stance,reason=reason,source=source))
    if f and not f['stale']:
        src = f"{f['date']} · {f['source']}"
        pe, peer, growth = f['pe'], f['peer'], f['growth']
        if f.get('financial') and pe and peer:
            add('CAUTION' if pe>1.2*peer else 'MIXED',
                f'P/E {pe:.1f} vs sector median {peer:.1f}. Compare capital quality before interpreting discounts.',src)
        elif pe and peer:
            add('SUPPORT' if pe<=.8*peer and f['fcf']>0 else 'CAUTION' if pe>1.2*peer else 'MIXED',
                f'P/E {pe:.1f} vs sector median {peer:.1f}. Free cash flow ₹{f["fcf"]:.1f} cr.',src)
        else:
            add(reason='Need profitable issuer and two profitable sector peers.',source=src)
        if growth is None:
            add(reason='Prior annual sales missing.',source=src)
        else:
            add('SUPPORT' if growth>=10 else 'CAUTION' if growth<0 else 'MIXED',f'Annual sales growth {growth:+.1f}%.',src)
        if f.get('financial'):
            add(*f['sector_review'],source=src)
        else:
            weak = f['profit']>0 and f['cfo']<=0
            add('VETO' if weak or f['de'] is None else 'CAUTION' if f['de']>2 or f['fcf']<0 else 'MIXED',
                f"Profit ₹{f['profit']:.1f} cr vs operating cash ₹{f['cfo']:.1f} cr. Debt/equity "+
                (f"{f['de']:.2f}." if f['de'] is not None else 'unavailable due to nonpositive equity.')+
                (' Reconcile earnings with cash receipts.' if weak else ''),src)
    else:
        for _ in range(3):
            add()
    def external(scope,k,unit,direction):
        item = ctx.get((scope,k))
        if not item:
            add(reason=f'Missing current {k} in context.csv.')
            return
        d,v,src = item
        add('SUPPORT' if direction*v>0 else 'CAUTION' if direction*v<0 else 'MIXED',
            f'{unit} {v:+.2f}.',f'{d} · {src}')
    external('INDIA','repo_change_bp','Latest repo rate change in bp',-1)
    fast,slow = mean(p[-10:]),mean(p[-50:])
    add('SUPPORT' if p[-1]>fast>slow else 'CAUTION' if p[-1]<fast else 'MIXED',
        f'Close ₹{p[-1]:.2f}. 10-day mean ₹{fast:.2f}, 50-day mean ₹{slow:.2f}.','bars.csv')
    external(s,'institution_change_pp','Quarterly institutional ownership change in percentage points',1)
    sources = [' · '.join(e) for e in flag['events']]
    add('VETO' if flag['reasons'] else 'CAUTION' if sources or flag['thin'] else 'MIXED',
        f"20-day move {flag['change']}%, volume {flag['spike']}×, mean turnover ₹{flag['turnover']} cr. "+
        (' / '.join(flag['reasons']) or 'No hard flag. Disclosure coverage may be incomplete.'),
        'bars.csv · '+' / '.join(sources))
    opt = next((o for o in a['options'] if o['symbol']==s and o['date']==day and o['expiry']>day),None)
    if opt:
        risk = opt['spread_pct']>2 or (opt['skew_pp'] or 0)>5 or (opt['rank'] or 0)>80
        add('CAUTION' if risk else 'MIXED',f"ATM IV {opt['iv_pct']}%, rank {opt['rank']}, skew (pp) {opt['skew_pp']}, spread {opt['spread_pct']}%.".replace('None','unavailable'),
            'options.csv · '+opt['expiry'])
    else:
        add(reason='No current same-symbol options pair.')
    cases = [c for c in a['cases'] if s in c['symbol'].split(', ')]
    if cases:
        add('CAUTION' if any(c['status']!='DOCUMENTS MATCH' for c in cases) else 'MIXED',
            ' / '.join(c['case']+' '+c['status'] for c in cases)+'. No assumed revenue.','contracts.csv')
    else:
        add(reason='No matching tender or award evidence.')
    add(*analogues(p),source='bars.csv')
    challenges = [v['name'] for v in views if v['stance'] in ('VETO','CAUTION')]
    missing = [v['name'] for v in views if v['stance']=='ABSTAIN']
    plan = (h or {}).get('plan') or {}
    add('CAUTION' if challenges else 'MIXED',
        ('Resolve '+', '.join(challenges)+'. ' if challenges else 'Check whether recent gains are sustainable. ')+
        (f"Test the recorded exit condition: {plan['invalid']}" if plan.get('invalid') else
         f'A fall to the ten-day mean implies {100*(fast/p[-1]-1):+.1f}% from this close.' if p[-1]>fast else 'No cushion above the ten-day mean.'))
    stops = [v['name'] for v in views if v['stance']=='VETO']
    if a['blocked']:
        stops.append('Research paused')
    if flag['thin']:
        stops.append('Thin turnover')
    if views[8]['stance']=='CAUTION':
        stops.append('Unresolved contract')
    incomplete = any(views[i]['stance']=='ABSTAIN' for i in (0,1,2))
    if incomplete:
        stops.append('Incomplete core accounts or peer evidence')
    fresh_action = 'AVOID' if stops else 'WAIT' if challenges else 'RESEARCH'
    if h and h['status']!='MONITOR':
        stops.extend(h['reasons'])
    add('VETO' if stops else 'CAUTION' if challenges else 'MIXED',
        ' / '.join(stops) or 'No hard veto. Retain the original screen and position limits.')
    action = fresh_action
    if h:
        action = 'EXIT REVIEW' if h['status']=='EXIT REVIEW' else 'REVIEW' if stops or challenges else 'MONITOR'
    return dict(views=views,action=action,fresh_action=fresh_action,missing=missing,veto=bool(stops),held=bool(h),
                regime='above' if p[-1]>=slow else 'below',version=VERSION)

def attach(a,x):
    holdings = {h['symbol']:h for h in a['guard']['positions']}
    a['council'] = {}
    for row in a['watch']:
        s = row[0]
        c = evaluate(a,s,x['context'],holdings.get(s))
        a['council'][s] = c
        row[1],row[6] = x['screen'][s]
        if c['fresh_action']=='RESEARCH' and row[1]!='REVIEW':
            c['fresh_action']='WAIT'
        if c['action']=='RESEARCH' and row[1]!='REVIEW':
            c['action']='WAIT'
        if c['action']!='RESEARCH' and row[1]=='REVIEW':
            row[1]='HOLD BACK'
            row[6]='Committee · '+c['action']
    a['watch'].sort(key=lambda r:(r[1]!='REVIEW',-r[3]))


def track(a, previous=None):
    """Score frozen opinions against disjoint ten-session close returns."""
    from copy import deepcopy
    if a['demo'] or a['quality']:
        return
    state = deepcopy(previous) if previous and previous.get('version')==VERSION else dict(
        version=VERSION, groups={}, pending={}, skipped=0, misses=[])
    days = a['days']
    check(state.get('asof','') < a['asof'], 'Committee history must precede current session')
    for s, old in list(state['pending'].items()):
        p = a['prices'].get(s)
        if not p or old['date'] not in days or old['close']!=p[days.index(old['date'])]:
            state['skipped']+=1
        else:
            i = days.index(old['date'])+10
            if i>=len(days):
                continue
            move = p[i]/old['close']-1
            for name,stance in zip(NAMES,old['stances']):
                if stance not in ('SUPPORT','CAUTION','VETO'):
                    continue
                key = '|'.join((name,old['regime'],stance))
                g = state['groups'].setdefault(key,dict(n=0,up=0,errors=0,scored=0,brier_sum=0))
                # Rate estimated only on previously matured batches, never other names in this batch.
                past = (previous or {}).get('groups',{}).get(key,{}) if (previous or {}).get('version')==VERSION else {}
                if past.get('n',0)>=30:
                    prob = (past['up']+1)/(past['n']+2)
                    g['brier_sum']+=(float(move>0)-prob)**2
                    g['scored']+=1
                g['n']+=1
                g['up']+=int(move>0)
                if (stance=='SUPPORT') != (move>0):
                    g['errors']+=1
                    state['misses'].append([old['date'],days[i],s,name,stance,round(100*move,2)])
        del state['pending'][s]
    state['misses']=state['misses'][-100:]
    for s,c in a['council'].items():
        state['pending'].setdefault(s,dict(date=a['asof'],close=a['prices'][s][-1],
            regime=c['regime'],stances=[v['stance'] for v in c['views']]))
    state['asof']=a['asof']
    a['scorecard']=state
