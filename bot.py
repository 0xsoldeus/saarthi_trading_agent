"""Run once after market close. Outputs are historical research only."""
import argparse, json, hashlib, sys
from pathlib import Path
from datetime import date,datetime
from statistics import mean
from html import escape
import inputs as src
import evidence
from engine import check,market,scan,replay,chain,straddles,symbol

def table(headers,rows):
    if not rows:return '<p>No observations supplied.</p>'
    def cell(x):return escape(str(x)) if x is not None else '—'
    return '<div><table><tr>'+''.join('<th>'+cell(h)+'</th>' for h in headers)+'</tr>'+''.join(
        '<tr>'+''.join('<td>'+cell(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</table></div>'

def page(a):
    sim=a['base']; stress=a['stress']
    curve=sim['curve']; low=min(curve); high=max(curve)
    coords=' '.join(f'{i*960/(len(curve)-1):.1f},{105-96*(y-low)/max(1,high-low):.1f}' for i,y in enumerate(curve))
    label='SYNTHETIC DEMO' if a['demo'] else 'HISTORICAL RESEARCH'
    keys=('symbol','date','expiry','strike','iv_pct','rank','percentile','skew_pp','delta','gamma','vega','debit','spread_pct','model','forward')
    latest=[[r[k] for k in keys] for r in a['options'] if r['date']==a['asof']]
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Saarthi · {label}</title><style>
body{{font:16px system-ui;background:#f5f4ef;color:#132f36;margin:auto;max-width:1100px;padding:4vw}}
header{{background:#10353a;color:white;padding:26px;border-radius:12px}}h1{{font:42px Georgia;margin:10px 0}}
strong{{color:#9ee1c4}}h2{{margin-top:36px;font:28px Georgia}}section{{display:flex;gap:12px;flex-wrap:wrap}}
article{{flex:1;min-width:165px;background:white;padding:15px;border-top:4px solid #107466}}
b{{display:block;font-size:24px}}div{{overflow:auto}}table{{background:white;width:100%;border-collapse:collapse}}
th,td{{padding:12px;text-align:left;border-bottom:1px solid #dee6e2;white-space:nowrap}}th{{color:#17645c}}
p{{line-height:1.55}}svg{{width:100%;background:white}}small{{color:#506469}} </style>
<header><strong>{label} &nbsp; / &nbsp; {a['asof']} &nbsp; / &nbsp; NO ORDERS</strong>
<h1>Saarthi &nbsp;·&nbsp; India market notebook</h1>{escape(a['status'])} · Generated {a['run_ist']} IST</header>
<h2>Data checks</h2><p>{escape(' · '.join(a['quality']) or 'Calendar and reference rows agree. Source independence not verified.')}</p>
<h2>Contract evidence</h2>{table(['Case','Issuer','Status','₹ crore','Latest evidence'],[[r[k] for k in ('case','symbol','status','crore','latest')] for r in a['cases']])}
<h2>Equity replay</h2><section><article>Starting cash<b>₹100,000</b></article>
<article>Net liquidation estimate<b>₹{sim['nav']:,.2f}</b></article><article>Worst drawdown<b>{sim['drawdown_pct']}%</b></article>
<article>Double-cost replay<b>₹{stress['nav']:,.2f}</b></article></section>
<p>Close-to-close NAV · {a['start']} through {a['asof']} · range ₹{low:,.2f} to ₹{high:,.2f}</p>
<svg viewBox="0 0 960 115"><polyline points="{coords}" fill="none" stroke="#107466" stroke-width="2.5"/></svg>
<small>20 vs 40 bps each side. Before tax. Low exposure, idle cash earns zero. Drawdown halt triggered · {sim['paused']}.</small>
<h2>Watchlist and objections</h2>{table(['Symbol','Review','20d turnover ₹ cr','vs 50d %','vs 200d %','PK list','Reasons'],a['watch'])}
<p>Review means inspect the underlying evidence. Event coverage is incomplete. A watchlist match never authorizes a trade.</p>
<h2>Evidence inbox</h2>{table(['Date','Tag','Stage','Headline','Source'],a['events'])}
<h2>Long straddles · same-date quotes</h2>{table(['Symbol','Date','Expiry','Strike','IV %','Rank','Percentile','Skew pp','Δ','Γ','Vega','Debit ₹','Spread %','Model','Forward'],latest)}
<p>One lot. No orders or allocation. Missing values indicate insufficient evidence. See JSON for quote history and fixed-contract marks.</p>
<h2>Latest simulated fills</h2>{table(['Session','Symbol','Side','Shares','Open ₹','Realized ₹'],sim['trades'][-10:][::-1])}
<p>Run ID · {a['id']} · See README for assumptions, gaps and data rights.</p></html>"""

def run(args,custom=None,extra=None):
    now=datetime.now(src.IST)
    manifest={}
    path=Path(args.data)
    pk=set()
    if args.demo:
        end,bars,opts,events=custom or src.demo()
    else:
        end=date.fromisoformat(args.asof) if args.asof else now.date()
        check(end<=now.date(),'Future analysis date')
        check(end!=now.date() or now.hour>=17,'Use a completed session after 17:00 IST')
        bars=src.history(args.openalgo,end) if args.openalgo else src.rows(path/'bars.csv',manifest)
        opts=src.rows(path/'options.csv',manifest)
        events=src.rows(path/'events.csv',manifest)
        for row in src.rows(path/'pkscreener.csv',manifest):
            check(row['date']==str(end),'PK list date mismatch')
            pk.add(symbol(row['Stock'].strip().upper()))
        if args.feeds:
            for config in json.loads(src.read(path/'feeds.json',manifest)):
                events.extend(src.feed(config,end,manifest))
    days,book=market(bars,end)
    check(days[-1]==end,'Latest bar must match requested session. No automatic fallback.')
    contracts=[]
    quality=['Synthetic example'] if args.demo else []
    if not args.demo:
        quality=evidence.assess(days,book,src.rows(path/'reference.csv',manifest),
            src.rows(path/'sessions.csv',manifest) if (path/'sessions.csv').exists() else None)
        cutoff=min(now,getattr(args,'cutoff',datetime.combine(end,datetime.max.time(),src.IST)))
        contracts=evidence.cases(src.rows(path/'contracts.csv',manifest),cutoff)
    inbox=[]
    for x in events:
        check(date.fromisoformat(x['date'])<=end and x['kind'] in ('NOTICE','AWARD','FILING','RESULT','CANCELLED','UNVERIFIED'),'Invalid event')
        check(x['title'].strip() and x['source'].strip(),'Missing evidence')
        inbox.append([x['date'],symbol(x['symbol']),x['kind'],x['title'],x['source']])
    inbox=sorted({tuple(x) for x in inbox},reverse=True)
    if extra is not None:extra.update(days=days,book=book)
    base=replay(days,book)
    stress=replay(days,book,40)
    snapshots=chain(opts,end,cutoff=None if args.demo else cutoff)
    halted=base['paused'] or stress['paused'] or Path('HALT').exists()
    watch=[]
    for s,b in book.items():
        reasons,turn,trend=scan(b,len(b)-1)
        if quality and not args.demo: reasons.append('data review required')
        for contract in contracts:
            if s in contract['symbol'].split(', ') and (contract['status']!='DOCUMENTS MATCH' or contract['latest'][:10]>=str(days[-3])):
                reasons.append('check contract '+contract['case'])
        if halted: reasons.append('research halt')
        if any(x[1]==s and (end-date.fromisoformat(x[0])).days<=3 for x in inbox): reasons.append('check recent event')
        long=round(100*(b[-1][1]/mean(x[1] for x in b[-200:])-1),2) if len(b)>=200 else None
        watch.append([s,'PASS OVER' if reasons else 'REVIEW',round(turn/1e7,2),round(trend*100,2),long,'match' if s in pk else '—',', '.join(reasons) or '20-session breakout'])
    digest=hashlib.sha256(json.dumps([bars,opts,events,manifest,halted,quality,contracts],sort_keys=True).encode()).hexdigest()
    return dict(quality=quality,cases=contracts,id=digest[:16],input_sha256=digest,files=manifest,run_ist=now.strftime('%Y-%m-%d %H:%M:%S'),
        status='HALTED' if halted else ('DATA REVIEW • candidates suppressed' if quality and not args.demo else 'Historical screens only'),demo=args.demo,asof=str(end),start=str(days[50]),
        base=base,stress=stress,watch=watch,events=inbox,options=snapshots,marks=straddles(opts,snapshots))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--data',default='data')
    p.add_argument('--asof')
    p.add_argument('--openalgo',nargs='+')
    p.add_argument('--feeds',action='store_true')
    p.add_argument('--demo',action='store_true')
    args=p.parse_args()
    if args.demo and (args.openalgo or args.feeds or args.asof): p.error('Demo is offline and isolated')
    out=Path('demo' if args.demo else 'reports')
    out.mkdir(exist_ok=True)
    src.save(out/'index.html','<h1>Report unavailable. Check the latest run.</h1>')
    try:
        a=run(args)
        stem=a['asof']+'-'+a['id']
        src.save(out/(stem+'.json'),json.dumps(a,ensure_ascii=False,allow_nan=False,indent=2))
        src.save(out/'index.html',page(a))
        print(out/'index.html',a['status'])
        if a['quality'] and not args.demo: return 2
    except Exception as exc:
        print('BLOCKED',type(exc).__name__,str(exc)[:160],file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':sys.exit(main())
