import json,tempfile,unittest
from pathlib import Path
from datetime import date,timedelta
from types import SimpleNamespace
from unittest.mock import patch
import guard,launch
from cloud import worker
D=date(2025,6,2)
def trade(**fields):
    return dict(dict(date='2025-05-01',symbol='TEST',side='BUY',quantity=10,price=100,fees=0,id='1',
                horizon='LONG',thesis='Growth',invalid='Lost customer',trail=10,budget=100,review='2025-09-01'),**fields)
def doc(*x):return dict(version=1,entries=list(x))
def position(price=100,peak=110,plan=None,events=()):
    days=[D-timedelta(days=64-i) for i in range(65)]
    bars=[(100,100,800000)]*63+[(100,peak,800000),(price,price,800000)]
    a=dict(asof=str(D),demo=False,facts={'TEST':dict(stale=False,fcf=1,de=1)},quality=[],cases=[])
    return guard.review(a,dict(book={'TEST':bars},days=days),doc(plan or trade()),events)['positions'][0]

class PersonalTests(unittest.TestCase):
    def test_fifo(self):
        data=doc(trade(fees=10),trade(id='2',price=110),trade(id='3',side='SELL',price=120,quantity=12,fees=12))
        p,sales=guard.ledger(data,D)
        self.assertEqual((p['TEST']['q'],p['TEST']['cost']),(8,110))
        self.assertEqual(sum(x[-1] for x in sales),198)
    def test_reopen(self):
        items=doc(trade(),trade(id='2',side='SELL'),trade(id='3',thesis='New business'))
        self.assertEqual(guard.ledger(items,D)[0]['TEST']['plan']['thesis'],'New business')
    def test_duplicate(self):
        with self.assertRaises(ValueError):guard.ledger(doc(trade(),trade()),D)
    def test_oversell(self):
        with self.assertRaises(ValueError):guard.ledger(doc(trade(),trade(id='2',side='SELL',quantity=11)),D)
    def test_future(self):
        self.assertEqual(guard.ledger(doc(trade(date='2025-09-30')),D),({},[]))
        with self.assertRaises(ValueError):guard.prepare(doc(trade(date='2025-09-30')),D)
    def test_marker_never_overrides_market(self):
        p,_=guard.ledger(doc(trade(),trade(id='m',side='MARK',price=55)),D)
        self.assertEqual(p['TEST']['cost'],100)
    def test_warning(self):
        self.assertEqual(position(92,100)['status'],'REVIEW')
        self.assertEqual(position(90,100)['status'],'EXIT REVIEW')
    def test_time_horizons(self):
        self.assertEqual(position(103,120)['status'],'REVIEW')
        self.assertEqual(position(103,120,trade(horizon='SWING'))['status'],'EXIT REVIEW')
    def test_missing_price(self):
        x=guard.review(dict(asof=str(D)),dict(book={}),doc(trade()))
        self.assertEqual(x['positions'][0]['status'],'NO PRICE')
    def test_future_news(self):
        e=dict(symbol='TEST',kind='AUDITOR_EXIT',source='filing',available='2025-06-03')
        self.assertEqual(position(events=[e])['status'],'MONITOR')
        e['available']='2025-06-02'
        self.assertEqual(position(events=[e])['status'],'EXIT REVIEW')
    def test_volume_prior_only(self):
        signal=guard.signals([(100,100,100000)]*21+[(100,150,400000)])
        self.assertEqual(signal['spike'],4)
        self.assertTrue(signal['rapid'] and signal['heavy'] and signal['thin'])
    def test_reversal(self):
        self.assertTrue(guard.signals([(100,100,100000)]*20+[(100,105,20000),(95,96,100000)])['reversal'])
    def test_server(self):
        with tempfile.TemporaryDirectory() as t,patch('launch.STORE',Path(t)):
            server=SimpleNamespace(current=None)
            req=dict(op='record',revision=0,entry=trade())
            self.assertIsNone(launch.action(server,req)['review'])
            with self.assertRaises(ValueError):launch.action(server,req)
            self.assertEqual(len(launch.action(server,dict(op='ledger'))['doc']['entries']),1)
    def test_committee_rejection(self):
        bars=[(100,100,800000)]*64+[(101,150,4000000)]
        a=dict(asof=str(D),watch=[['TEST','REVIEW',10,40,None,'','breakout']],holdings={})
        guard.attach(a,dict(book={'TEST':bars}))
        self.assertEqual(a['watch'][0][1],'HOLD BACK')
    def test_steady_series(self):
        a=dict(asof=str(D),watch=[['TEST','REVIEW',10,40,None,'','breakout']],holdings={})
        guard.attach(a,dict(book={'TEST':[(100,100,800000)]*65}))
        self.assertFalse(a['guard']['flags']['TEST']['reasons'])
    def test_cloud_review_privacy(self):
        from test_desk import config
        cfg=config()
        a,x=launch.make(cfg,cfg['files'])
        guard.bind(a,x,doc(trade(price=130),trade(id='2',symbol='GONE')))
        m=worker.metrics(dict(analysis=a,journal=None))
        self.assertEqual(m['exit_reviews'],1)
        self.assertEqual(m['missing_prices'],1)
        self.assertNotIn('TEST',str(m))
    def test_api_roundtrip(self):
        import threading,http.client,re
        with tempfile.TemporaryDirectory() as t,patch('launch.STORE',Path(t)),launch.HTTPServer(('127.0.0.1',0),launch.Handler) as srv:
            srv.host='127.0.0.1:'+str(srv.server_port);srv.nonce='test'
            thr=threading.Thread(target=srv.serve_forever,daemon=True);thr.start()
            def call(req):
                c=http.client.HTTPConnection(srv.host,timeout=4)
                if req:c.request('POST','/api',json.dumps(req),{'Origin':'http://'+srv.host,'X-Desk':'test'})
                else:c.request('GET','/portfolio')
                r=c.getresponse();v=r.read();c.close()
                return r.status,v
            try:
                code,body=call(None)
                self.assertEqual(code,200)
                self.assertNotIn(b'__NONCE__',body)
                self.assertEqual(call(dict(op='record',revision=0,entry=trade()))[0],200)
                self.assertEqual(len(json.loads(call(dict(op='ledger'))[1])['doc']['entries']),1)
                self.assertEqual(call(dict(op='record',revision=0,entry=trade()))[0],400)
            finally:srv.shutdown()
