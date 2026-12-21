"""Private scheduled EOD research. Only paper entries can be generated."""
import argparse, csv, hashlib, io, json, logging, math, os, shutil, sqlite3, time
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import http.client
import guard, desk, inputs, launch, upstox_data, evidence
from engine import check
from inputs import IST

ROOT=Path(os.environ.get('SAARTHI_RUNTIME','cloud/runtime'))
LOG=logging.getLogger('saarthi')
ZERO='0'*64

def canonical(obj):
    return json.dumps(obj,allow_nan=False,sort_keys=True,separators=(',',':'))

def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()

def secret(name):
    return (Path(os.environ.get('SAARTHI_SECRETS',str(ROOT/'secrets')))/name).read_text().strip()

def config():
    cfg=json.loads((ROOT/'config.json').read_text('utf8'))
    check(cfg['source'] in ('demo','files','upstox'),'Invalid data source')
    check(isinstance(cfg['paper'],bool) and not (cfg['source']=='demo' and cfg['paper']),'Paper requires real data')
    desk.validate(cfg)
    return cfg

def connect():
    if os.getenv('PGHOST'):
        import psycopg
        return psycopg.connect(dbname='saarthi',user='research',password=secret('db_password'),
                               connect_timeout=10,options='-c lock_timeout=10000')
    return sqlite3.connect(ROOT/'state'/'local.db',timeout=10)

class Store:
    def __init__(self,db):
        self.db=db
        self.pg=not isinstance(db,sqlite3.Connection)
        db.execute('CREATE TABLE IF NOT EXISTS runs (seq BIGINT PRIMARY KEY, session_id TEXT UNIQUE NOT NULL, payload TEXT NOT NULL, parent TEXT NOT NULL, checksum TEXT NOT NULL)')
        db.commit()
    def execute(self,sql,args=()):
        return self.db.execute(sql.replace('?','%s') if self.pg else sql,args)
    def find(self,key):
        row=self.execute('SELECT seq,payload,parent,checksum FROM runs WHERE session_id=?',(key,)).fetchone()
        if not row:return None
        seq,body,prev,checksum=row
        check(digest([seq,key,body,prev])==checksum,'Invalid stored report')
        return json.loads(body)
    def verify(self):
        parent=ZERO
        count=0
        for seq,key,body,prev,sha in self.execute('SELECT * FROM runs ORDER BY seq'):
            count+=1
            check(seq==count and parent==prev and digest([seq,key,body,prev])==sha,'Broken audit chain')
            parent=sha
        return count,parent
    def append(self,key,analysis,extra,advance):
        try:
            if self.pg:self.execute('LOCK TABLE runs IN EXCLUSIVE MODE')
            else:self.execute('BEGIN IMMEDIATE')
            hit=self.find(key)
            if hit:return hit
            last=self.execute('SELECT seq,checksum FROM runs ORDER BY seq DESC LIMIT 1').fetchone()
            n,prev=(last[0]+1,last[1]) if last else (1,ZERO)
            if not analysis['demo']:
                prefix=key.split(':')[0]+':'
                prior=self.execute('SELECT session_id FROM runs WHERE session_id LIKE ? AND session_id < ? ORDER BY session_id DESC LIMIT 1',(prefix+'%',key)).fetchone()
                previous=self.find(prior[0])['analysis'] if prior else {}
                desk.council.track(analysis,previous.get('scorecard'))
                desk.comparison.track(analysis,previous.get('comparison'))
            state=None
            if advance:
                row=self.execute("SELECT session_id FROM runs WHERE session_id LIKE 'paper:%' ORDER BY seq DESC LIMIT 1").fetchone()
                old=self.find(row[0])['journal'] if row else None
                state=desk.paper(analysis,extra,old)
                if len(state['history'])>1:state['history']=state['history'][-1:]
            packet={'analysis':analysis,'journal':state}
            body=canonical(packet)
            self.execute('INSERT INTO runs VALUES (?,?,?,?,?)',(n,key,body,prev,digest([n,key,body,prev])))
            return packet
        except Exception:
            self.db.rollback()
            raise
        finally:self.db.commit()

def sessions_today(day,root):
    override=root/'calendar.csv'
    if override.exists():
        dates=[date.fromisoformat(r['date']) for r in inputs.rows(override,{})]
        check(dates and sorted(set(dates))==dates and dates[0]<=day<=dates[-1],'Calendar coverage expired')
        return day in dates
    return bool(evidence.sessions(day,day))

def schedule(now,cfg,root):
    if cfg['source']=='demo':return True
    return now.hour*60+now.minute>=1065 and sessions_today(now.date(),root)

def capture_chain(cfg,now,root):
    """At most one complete paired chain snapshot per session. Never invent expired rows."""
    day=now.date()
    if not cfg.get('capture') or cfg['source']!='upstox' or (root/'HALT').exists():return
    if not (915<=now.hour*60+now.minute<925) or not sessions_today(day,root):return
    path=ROOT/'state'/f'options-{day}.csv'
    if path.exists():return
    contracts=json.loads((root/'expiries.json').read_text('utf8'))
    selected=sorted((date.fromisoformat(x['expiry']),int(x['lot']),float(x['rate']))
                    for x in contracts if date.fromisoformat(x["expiry"])>day)[:1]
    check(selected and len(set(d for d,_,_ in selected))==len(selected),'Review expiry metadata')
    os.environ['UPSTOX_TOKEN']=secret('upstox')
    try:
        collected=[]
        for expiry,lot,rate in selected:
            collected.extend(upstox_data.capture(expiry,lot,rate,day))
        check(collected,'No quotes')
        inputs.save(path,desk.encode(collected))
    finally:os.environ.pop('UPSTOX_TOKEN',None)

def ping():
    # Private operator-configured HTTPS heartbeat. No report or account data.
    path=Path(os.environ.get('SAARTHI_SECRETS',str(ROOT/'secrets')))/'watchdog'
    if not path.exists():return
    u=urlsplit(path.read_text().strip())
    check(u.scheme=='https' and u.hostname and not u.username and u.port in (None,443),'Use HTTPS')
    inputs.request(http.client.HTTPSConnection(u.hostname,timeout=10),(u.path or '/')+('?'+u.query if u.query else ''))

def read_files(cfg,end,root,*,run_at=None):
    files={}
    for k in desk.FILES:
        path=root/(k+'.csv')
        if path.exists():
            check(path.stat().st_size<=40000000,'Input exceeds size limit')
            files[k]=path.read_text('utf-8-sig')
    cal=root/'calendar.csv'
    if cal.exists():files['sessions']=cal.read_text('utf-8-sig')
    if cfg['source']=='upstox':
        mapping=json.loads((root/'mapping.json').read_text('utf8'))
        check(0<len(mapping)<=100 and len(set(mapping.values()))==len(mapping),'Check mapping')
        os.environ['UPSTOX_TOKEN']=secret('upstox')
        try:files['bars']=desk.encode(upstox_data.history(mapping,end))
        finally:os.environ.pop('UPSTOX_TOKEN',None)
    if cfg.get('capture'):
        check(cfg['source']=='upstox','Chain capture needs Upstox')
        path=ROOT/'state'/f'options-{end}.csv'
        check(path.exists(),'Scheduled snapshot missing')
        check(not inputs.rows(root/'options.csv',{}),'Remove overlapping manual options file')
        history=[]
        for f in sorted((ROOT/'state').glob('options-????-??-??.csv')):
            if f.name<=path.name:history.extend(inputs.rows(f,{}))
        files['options']=desk.encode(history)
    if cfg.get('reference_host'):
        host=cfg['reference_host']
        import re
        check(re.fullmatch(r'[a-z0-9.-]+',host) and '.' in host,'Invalid reference hostname')
        raw=inputs.request(http.client.HTTPSConnection(host,timeout=25),'/'+str(end)+'.csv')
        files['reference']=raw.decode('utf-8-sig')
    if cfg.get('feeds'):
        inbox=inputs.rows(root/'events.csv',{})
        cutoff=min(run_at or datetime.now(IST),desk.filings.cutoff(end))
        for item in json.loads((root/'feeds.json').read_text('utf8')):
            check(urlsplit(item['url']).hostname in cfg['feed_hosts'],'RSS host outside list')
            inbox.extend(inputs.feed(item,end,{},cutoff=cutoff))
        if inbox:files['events']=desk.encode(inbox)
    return files

def metrics(packet):
    a=packet['analysis'];b=a['base'];j=packet['journal']
    final=[o for o in a['options'] if o['date']==a['asof']]
    out=dict(demo=int(a['demo']),universe=len(a['watch']),above_mean=sum(x[3]>0 for x in a['watch']),
        candidates=sum(x[1]=='REVIEW' for x in a['watch']),contracts=len(a['cases']),
        matched=sum(c['status']=='DOCUMENTS MATCH' for c in a['cases']),headlines=len(a['events']),
        chains=len(final),closed=b['closed'],drawdown_pct=b['drawdown_pct'],mean_exposure_pct=b['mean_exposure'],
        replay_nav=b['nav'],stress_nav=a['stress']['nav'],paused=int(a['blocked'] or bool(j and j['paused'])),
        paper_enabled=int(j is not None),paper_positions=len(j['held']) if j else 0)
    reviews=a.get('guard',{})
    for k,level in [('exit_reviews','EXIT REVIEW'),('position_reviews','REVIEW'),('missing_prices','NO PRICE')]:
        out[k]=sum(x['status']==level for x in reviews.get('positions',[]))
    out['flagged_names']=sum(bool(x['reasons']) for x in reviews.get('flags',{}).values())
    if j:out['paper_nav']=j['history'][-1]['nav']
    if final:
        import statistics
        out['median_iv_pct']=statistics.median(o['iv_pct'] for o in final)
        out['median_spread_pct']=statistics.median(o['spread_pct'] for o in final)
    return out

def key_for(cfg,d):
    return ('demo' if cfg['source']=='demo' else 'paper' if cfg['paper'] else 'research')+':'+str(d)

def process(store,cfg,now,root):
    key=key_for(cfg,now.date())
    check(not (root/'HALT').exists(),'Paused by operator')
    existing=store.find(key)
    store.db.commit()
    if existing:return existing
    sample=cfg['source']=='demo'
    files={} if sample else read_files(cfg,now.date(),root,run_at=now)
    p={**cfg,'filing_mode':'live','run_at':now,'mode':'demo' if sample else 'saved','end':str(now.date())}
    a,x=launch.make(p,files)
    if not sample:
        check(not a['quality'],'Price or calendar disagreement')
        if (root/'portfolio.json').exists():
            guard.bind(a,x,json.loads((root/'portfolio.json').read_text('utf-8-sig')))
        check(not (root/'HALT').exists(),'Paused by operator')
    return store.append(key,a,x,cfg['paper'])

def publish(packet,folder,day):
    folder.mkdir(parents=True,exist_ok=True)
    data=canonical(dict(a=packet['analysis'],journal=packet['journal'],halt=False,saved=False)).replace('<','\\u003c')
    html=(launch.ASSETS/'desk.html').read_text('utf8')
    check('const SNAP=null;' in html,'Invalid dashboard template')
    html=html.replace('const SNAP=null;','const SNAP='+data+';').replace('Interactive sample · Open Start.cmd in the full release for imports, reruns and local AI.','Cloud archive · Read-only snapshot')
    inputs.save(folder/(day+'.html'),html)
    inputs.save(folder/'latest.html',html)

class Status:
    def __init__(self):
        self.values=dict(last_success_seconds=0,last_attempt_seconds=0,failed=0,manual_pause=0,
                         heartbeat_seconds=time.time(),due=0,demo=1)
    def text(self):
        vals=self.values.copy()
        vals["disk_free_bytes"]=shutil.disk_usage(ROOT/"reports").free
        if Path('/proc/meminfo').exists():
            vals['memory_available_bytes']=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
            vals['load1']=os.getloadavg()[0]
        return ''.join(f'saarthi_{k} {v}\n' for k,v in sorted(vals.items()) if math.isfinite(v))
STATUS=Status()

class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/metrics':body=STATUS.text().encode()
        elif self.path=='/health':
            if time.time()-STATUS.values['heartbeat_seconds']>1800:return self.send_error(503)
            body=b'ok\n'
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type','text/plain; version=0.0.4; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

def serve(once=False):
    (ROOT/'state').mkdir(exist_ok=True,parents=True)
    if not once:
        server=ThreadingHTTPServer((os.getenv('METRICS_BIND','127.0.0.1'),9108),Endpoint)
        threading.Thread(target=server.serve_forever,daemon=True).start()
    done=None
    ping_at=0
    while True:
        now=datetime.now(IST)
        status=STATUS.values
        status.update(heartbeat_seconds=time.time(),manual_pause=int((ROOT/'data/HALT').exists()))
        try:
            cfg=config()
            if not once and time.monotonic()>=ping_at:
                try:
                    ping()
                    status['watchdog_failed']=0
                except Exception:status['watchdog_failed']=1
                ping_at=time.monotonic()+300
            capture_chain(cfg,now,ROOT/'data')
            key=key_for(cfg,now.date())
            due=schedule(now,cfg,ROOT/'data')
            status.update(demo=int(cfg['source']=='demo'),due=int(due and done!=key))
            if not status['manual_pause'] and due and done!=key:
                status.update(last_attempt_seconds=time.time())
                db=connect()
                try:
                    store=Store(db)
                    packet=process(store,cfg,now,ROOT/'data')
                    publish(packet,ROOT/'reports',key.replace(':','-'))
                    done=key
                    STATUS.values={**metrics(packet),**{k:status[k] for k in ('heartbeat_seconds','manual_pause','last_attempt_seconds')},
                        'last_success_seconds':time.time(),'failed':0,'due':0}
                    LOG.info('Report ready %s',key)
                finally:db.close()
            if not due:status['failed']=0
            if once:return
        except Exception as exc:
            status.update(failed=1)
            LOG.error('Research blocked (%s). Check input, calendar and service health.',type(exc).__name__)
            if once:raise
        time.sleep(120 if STATUS.values['failed'] else 30)

if __name__=='__main__':
    logging.basicConfig(level=logging.INFO)
    command=argparse.ArgumentParser()
    command.add_argument('mode',choices=['serve','once','verify'],nargs='?',default='serve')
    args=command.parse_args()
    if args.mode=='verify':
        db=connect()
        try:print(Store(db).verify())
        finally:db.close()
    else:serve(args.mode=='once')
