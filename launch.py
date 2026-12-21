from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer as HTTPServer
from threading import Lock
LOCK=Lock()
from pathlib import Path
import json,secrets,webbrowser,os,tempfile,sys,traceback
from datetime import datetime
import desk,inputs,upstox_data,guard
from engine import check
from inputs import IST,save
ASSETS=Path(__file__).resolve().parent
ROOT=Path(sys.executable).parent if getattr(sys,'frozen',False) else ASSETS
STORE=ROOT/'private'
DEFAULT=dict(capital=100000,limit=3,bps=20,window=20,mode='demo')
def load(name,default=None):
    f=STORE/name
    return json.loads(f.read_text('utf8')) if f.exists() else default
def persist(name,obj):
    STORE.mkdir(exist_ok=True)
    save(STORE/name,json.dumps(obj,allow_nan=False))
def make(p,files):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        for key,v in files.items():
            check(key in desk.FILES and isinstance(v,str),'Unknown file type')
            (path/(key+'.csv')).write_text(v,encoding='utf8')
        a,x=desk.analyze(p,path)
        json.dumps(a,allow_nan=False)
        return a,x
def action(server,p):
    op=p['op']
    if op=='replay':
        # A transient scenario cannot change the active analysis or a paper journal.
        spec=p.get('scenario')
        if spec is None:
            return desk.decision_replay.scenario()
        check(isinstance(spec,dict) and isinstance(spec.get('sessions'),list) and 1<=len(spec['sessions'])<=60,
              'Desktop replays require 1–60 sessions. The CLI accepts up to 100.')
        return desk.decision_replay.run(spec,p.get('filing_mode','live'))
    if op in ('ledger','record'):
        from datetime import date
        doc=load('portfolio.json',dict(version=1,entries=[]))
        if op=='record':
            check(p['revision']==len(doc['entries']),'Ledger changed. Reload first.')
            doc['entries'].append(p['entry'])
            guard.prepare(doc,datetime.now(IST).date())
            persist('portfolio.json',doc)
        current=getattr(server,'current',None)
        result=dict(doc=doc,review=None,verified=False)
        if current and not current[0]['demo']:
            a,x=current
            if op=='record':
                server.ledger_changed=True
            result['review']=guard.review(a,x,doc,x.get('risk_events',[]))
            result['verified']=not a['quality']
        return result
    if op=='paper':
        a,x=server.current
        check(p['id']==a['id'],'Run changed. Refresh.')
        check(getattr(server,'ledger_changed',False) is not True,'Portfolio changed. Reload the desktop before advancing paper.')
        journal=desk.paper(a,x,load('journal.json'))
        persist('journal.json',journal)
        return journal
    if op=='ask':
        a,x=server.current
        check(p['id']==a['id'],'Run changed')
        if p.get('committee'):
            return desk.committee(a,p['s'],p['q'],p['model'])
        return desk.model_review(a,p['s'],p['q'],p['model'])
    if op=='halt':
        if p['on']:(ROOT/'HALT').touch()
        else:(ROOT/'HALT').unlink(missing_ok=True)
        return True
    if op=='initial':
        p=load('settings.json',DEFAULT)
    else:check(op=='run','Unknown request')
    cfg={k:p[k] for k in DEFAULT}
    cfg['filing_mode']=p.get('filing_mode','live')
    check(cfg['filing_mode'] in ('live','publication'),'Invalid filing availability mode')
    mode=cfg['mode'];check(mode in ('demo','upload','saved','broker','folder'),'Unknown source')
    run_at=datetime.now(IST)
    files={}
    if mode!='demo':
        cfg['end']=p['end']
        if mode=='saved':files=load('inputs.json',{})
        elif mode=='folder':
            for k in desk.FILES:
                f=ROOT/'data'/(k+'.csv')
                if f.exists():files[k]=f.read_text('utf-8-sig')
            if p.get('feeds'):
                manifest={}
                from datetime import date
                end=date.fromisoformat(cfg['end'])
                cutoff=min(run_at,desk.filings.cutoff(end))
                feedrows=inputs.rows(ROOT/'data/events.csv',manifest)
                for entry in json.loads((ROOT/'data/feeds.json').read_text('utf8')):
                    feedrows.extend(inputs.feed(entry,end,manifest,cutoff=cutoff))
                if feedrows:files['events']=desk.encode(feedrows)
        else:files=p.get('files',{})
        if mode=='broker':
            from datetime import date
            end=date.fromisoformat(cfg['end'])
            mapping=json.loads(p['mapping'])
            check(isinstance(mapping,dict) and 0<len(mapping)<=100 and len(set(mapping.values()))==len(mapping),'Check instrument mapping')
            files['bars']=desk.encode(inputs.history(list(mapping),end))
            files['reference']=desk.encode(upstox_data.history(mapping,end))
        cfg['mode']='saved'
    a,x=make(dict(cfg,run_at=run_at),files)
    if mode!='demo' and (STORE/'portfolio.json').exists():
        guard.bind(a,x,load('portfolio.json'))
    if mode not in ('demo','saved'):persist('inputs.json',files)
    persist('settings.json',cfg)
    server.ledger_changed=False
    server.current=(a,x)
    return dict(a=a,journal=load('journal.json'),halt=(ROOT/'HALT').exists(),saved=(STORE/'inputs.json').exists())
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,data,mime,code=200):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'; base-uri 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=self.server.host or self.path not in ('/','/portfolio'):return self.send_error(404)
        self.respond((ASSETS/('Portfolio.html' if self.path=='/portfolio' else 'desk.html')).read_text('utf8').replace('__NONCE__',self.server.nonce).encode(),'text/html')
    def do_POST(self):
        if (self.path!='/api' or self.headers.get('Host')!=self.server.host or self.headers.get('Origin')!='http://'+self.server.host or self.headers.get('X-Desk')!=self.server.nonce):return self.send_error(403)
        try:
            length=int(self.headers['Content-Length'])
            check(0<length<=40000000,'Maximum 40 MB per import')
            p=json.loads(self.rfile.read(length))
            if p.get('op')=='replay':
                check(length<=1100000,'Use a replay JSON file up to 1 MB')
            with LOCK:
                if p.get('op') in ('initial','run'):self.server.current=None
                out=action(self.server,p)
            self.respond(json.dumps(out,allow_nan=False).encode(),'application/json')
        except Exception as e:
            msg=str(e)[:180] if isinstance(e,(ValueError,KeyError,ConnectionError,TimeoutError)) else type(e).__name__
            self.respond(json.dumps(dict(error=msg)).encode(),'application/json',400)
if __name__=='__main__':
    os.chdir(ROOT)
    with HTTPServer(('127.0.0.1',0),Handler) as srv:
        srv.host='127.0.0.1:'+str(srv.server_port);srv.nonce=secrets.token_hex(20)
        print('http://'+srv.host,flush=True)
        if '--test' not in sys.argv:webbrowser.open('http://'+srv.host)
        srv.serve_forever()
