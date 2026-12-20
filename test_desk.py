from unittest import TestCase
from unittest.mock import patch
import tempfile,threading,json,http.client
from pathlib import Path
from datetime import date,timedelta
import desk,launch,evidence
D=date(2025,6,2)
days=evidence.sessions(date(2025,1,1),D)
def panel(ds=days):
    return 'date,symbol,open,close,volume\n'+''.join(f'{d},TEST,100,101,1000000\n' for d in ds)
def config(ds=days):
    return dict(launch.DEFAULT,mode='upload',end=str(ds[-1]),op='run',files={'bars':panel(ds),'reference':panel(ds)})
class Desk(TestCase):
    def test_future_filing(self):
        f=desk.demo()[1][0]
        self.assertFalse(desk.value([dict(f,date='2099-01-01')],D,{}))
    def test_accounts(self):
        f=desk.demo()[1][0]
        r=desk.value([f],D,{'ARUNA':[(90,100,300)]})['ARUNA']
        self.assertEqual(r['fcf'],70)
        self.assertAlmostEqual(r['pe'],1000/70)
    def test_fifo(self):
        buy=dict(date=str(D),symbol='TEST',price=100,charges=2,quantity=2,side='BUY')
        orders=[buy,dict(buy,price=200),dict(buy,quantity=3,side='SELL',price=150,charges=3)]
        sales,pos=desk.fifo(orders,D,{'TEST':[(99,100,500)]})
        self.assertEqual([x[-1] for x in sales],[96,-52])
        self.assertEqual(pos['TEST']['q'],1)
        with self.assertRaises(ValueError):desk.fifo(orders[-1:],D,{})
    def test_paper(self):
        cfg=config()
        a,x=launch.make(cfg,cfg['files'])
        a['watch'][0][1]='REVIEW'
        self.assertFalse(desk.paper(a,x,None)['pending'])
        # Inject approval to exercise the forward fill path independently.
        a['council']['TEST'].update(action='RESEARCH',veto=False)
        state=desk.paper(a,x,None)
        self.assertEqual(len(state['pending']),1)
        self.assertEqual(len(desk.paper(a,x,state)['history']),1)
        nextday=days+[D+timedelta(days=1)]
        cfg=config(nextday)
        b,y=launch.make(cfg,cfg['files'])
        self.assertEqual(desk.paper(b,y,state)['held']['TEST'],9)
        with self.assertRaises(ValueError):desk.paper(a,x,state)
    def test_single_source(self):
        p=config();a,x=launch.make(p,{'bars':panel()})
        self.assertTrue(a['blocked'])
        with self.assertRaises(ValueError):desk.paper(a,x,None)
    def test_iv(self):
        o=dict(symbol='IDX',date=str(D),expiry=str(D+timedelta(days=6)),spot=1000,call=13,put=12,strike=1000,rate=.05,iv_pct=20,gamma=.1)
        opts=[dict(o,date=str(D+timedelta(days=i)),expiry=str(D+timedelta(days=i+6))) for i in range(7)]
        self.assertEqual(desk.analytics(opts)[0][-1],400)
        self.assertTrue(0<opts[0]['prob']<100)
    def test_walk_forward(self):
        ds=days+[D+timedelta(days=i) for i in range(1,90)]
        b={'TEST':[(100,100+i%8,1e6) for i in range(len(ds))]}
        f=desk.simulate(ds,b,[],100000,3,20,20)['folds']
        b['TEST'][-1]=(100,800,1e6)
        self.assertEqual(f[-1][2],desk.simulate(ds,b,[],100000,3,20,20)['folds'][-1][2])
    def test_paths(self):
        with self.assertRaises(ValueError):launch.make(config(),{'../invalid':'x'})
    def test_api(self):
        with tempfile.TemporaryDirectory() as temp,patch('launch.STORE',Path(temp)),launch.HTTPServer(('127.0.0.1',0),launch.Handler) as srv:
            srv.host='127.0.0.1:'+str(srv.server_port);srv.nonce='test'
            t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            def req(p,token='test'):
                c=http.client.HTTPConnection(srv.host,timeout=10)
                c.request('POST','/api',json.dumps(p),{'Origin':'http://'+srv.host,'X-Desk':token})
                r=c.getresponse();data=r.read();c.close()
                return r.status,json.loads(data) if r.status==200 else None
            try:
                self.assertEqual(req(config(),'wrong')[0],403)
                code,res=req(config())
                self.assertEqual(code,200)
                self.assertFalse(res['a']['demo'])
                self.assertEqual(req({'op':'initial'})[1]['a']['id'],res['a']['id'])
                self.assertEqual(req({'op':'paper','id':res['a']['id']})[0],200)
                self.assertEqual(req({'op':'paper','id':'wrong'})[0],400)
            finally:srv.shutdown()
    def test_local_ai(self):
        a,_=launch.make(config(),config()['files'])
        with patch('desk.http.client.HTTPConnection') as c:
            res=c.return_value.getresponse.return_value
            res.status=200;res.read.return_value=b'{"response":"OK"}'
            self.assertEqual(desk.model_review(a,'TEST','why','local:1'),'OK')
            self.assertEqual(c.call_args.args,('127.0.0.1',11434))
    def test_scheduler(self):
        import daily,datetime,shutil
        with tempfile.TemporaryDirectory() as temp,patch('launch.ROOT',Path(temp)),patch('launch.STORE',Path(temp)/'private'):
            root=Path(temp)
            shutil.copy(launch.ASSETS/'desk.html',root)
            (root/'data').mkdir()
            for key in ('bars','reference'):(root/'data'/(key+'.csv')).write_text(panel())
            stamp=datetime.datetime(2025,6,2,18,0,tzinfo=desk.IST)
            name=daily.daily(stamp,advance=True)
            self.assertTrue((launch.STORE/'briefings'/(name+'.html')).exists())
            daily.daily(stamp,advance=True)
            self.assertEqual(len(launch.load('daily-journal.json')['history']),1)
    def test_committee(self):
        a,_=launch.make(config(),config()['files'])
        with patch('desk.model_review',return_value='Opinion') as m:
            text=desk.committee(a,'TEST','Describe','mock')
            self.assertEqual(m.call_count,3)
            self.assertIn('HOLD BACK',text)
