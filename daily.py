"""Optional scheduled single run. Does not change the interactive import cache."""
from pathlib import Path
from datetime import datetime
import argparse,json,os
import launch,inputs,desk,upstox_data
from inputs import IST,save
from engine import check

def daily(now,broker=False,feeds=False,advance=False):
    check(now.hour>=17,'Wait for completed session, after 17:00 IST')
    path=launch.ROOT/'data'
    cfg=launch.load('settings.json',launch.DEFAULT)
    cfg=dict(cfg,mode='saved',end=str(now.date()),filing_mode='live',run_at=now)
    files={k:(path/(k+'.csv')).read_text('utf-8-sig') for k in desk.FILES if (path/(k+'.csv')).exists()}
    if broker:
        mapping=json.loads((path/'mapping.json').read_text('utf-8-sig'))
        check(0<len(mapping)<=100 and len(set(mapping.values()))==len(mapping),'Use unique instrument keys')
        files['bars']=desk.encode(inputs.history(list(mapping),now.date()))
        files['reference']=desk.encode(upstox_data.history(mapping,now.date()))
    if feeds:
        inbox=inputs.rows(path/'events.csv',{})
        cutoff=min(now,desk.filings.cutoff(now.date()))
        for spec in json.loads((path/'feeds.json').read_text('utf8')):
            inbox.extend(inputs.feed(spec,now.date(),{},cutoff=cutoff))
        if inbox:files['events']=desk.encode(inbox)
    a,x=launch.make(cfg,files)
    if (launch.STORE/'portfolio.json').exists():
        import guard
        guard.bind(a,x,launch.load('portfolio.json'))
    out=launch.STORE/'briefings';out.mkdir(parents=True,exist_ok=True)
    # The first checked decision on a date owns its forward observations.
    reports=sorted(f for f in out.glob('????-??-??-*.json') if f.name[:10]<=a['asof'])
    prior={}
    for report in reversed(reports):
        candidate=json.loads(report.read_text('utf8'))
        if candidate.get('scorecard') and candidate.get('comparison'):
            prior=candidate
            break
    if not a['quality']:
        if prior.get('asof')==a['asof']:
            a['scorecard']=prior['scorecard']
        else:
            desk.council.track(a,prior.get('scorecard'))
        desk.comparison.track(a,prior.get('comparison'))
    stem=a['asof']+'-'+a['id']
    target=out/(stem+'.json')
    if target.exists():
        a=json.loads(target.read_text('utf8'))
    else:
        save(target,json.dumps(a,allow_nan=False))
    html=(launch.ROOT/'desk.html').read_text('utf8')
    snapshot=json.dumps(dict(a=a,journal=None,halt=Path('HALT').exists(),saved=False),ensure_ascii=True).replace('<','\\u003c')
    html=html.replace('const SNAP=null;','const SNAP='+snapshot+';').replace('Interactive sample ·','Saved research report ·')
    save(out/(stem+'.html'),html)
    check(not a['quality'],'Data checks failed. See the dated report.')
    if advance:
        check(not Path('HALT').exists(),'Manual pause')
        journal=desk.paper(a,x,launch.load('daily-journal.json'))
        launch.persist('daily-journal.json',journal)
    return stem

if __name__=='__main__':
    os.chdir(launch.ROOT)
    p=argparse.ArgumentParser()
    for name in ('broker','feeds','advance'):p.add_argument('--'+name,action='store_true')
    args=p.parse_args()
    launch.STORE.mkdir(exist_ok=True)
    lock=launch.STORE/'daily.lock'
    with lock.open('x') as f:f.write(str(os.getpid()))
    try:
        stamp=datetime.now(IST)
        result=daily(stamp,**vars(args))
        save(launch.STORE/'daily-status.txt',str(stamp)+' Completed '+result)
        print(result)
    except Exception as exc:
        save(launch.STORE/'daily-status.txt',str(stamp)+' Blocked '+type(exc).__name__+' '+str(exc)[:140])
        raise
    finally:lock.unlink(missing_ok=True)
