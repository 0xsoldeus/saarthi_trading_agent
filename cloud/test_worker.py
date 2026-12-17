import tempfile,unittest,sqlite3,json,threading,http.client
from datetime import datetime,date
from pathlib import Path
from unittest.mock import patch
from cloud import worker as w,bootstrap,dashboards
import evidence,desk

class CloudTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        m=patch.object(w,'ROOT',self.root);m.start();self.addCleanup(m.stop)
        bootstrap.init(self.root)
        self.data=self.root/'data'
        self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
        self.store=w.Store(self.db)
        self.now=datetime(2025,6,2,18,tzinfo=w.IST)
        self.cfg=dict(w.config(),source='files',paper=True)
        self.days=evidence.sessions(date(2025,1,1),self.now.date())
        self.bars='date,symbol,open,close,volume\n'+''.join(f'{d},TEST,100,101,1200000\n' for d in self.days)
        for name in ('bars','reference'):(self.data/(name+'.csv')).write_text(self.bars)
    def execute(self):
        return w.process(self.store,self.cfg,self.now,self.data)
    def test_calendar(self):
        self.assertTrue(w.schedule(self.now,self.cfg,self.data))
        self.assertFalse(w.schedule(self.now.replace(hour=17,minute=44),self.cfg,self.data))
        self.assertFalse(w.schedule(self.now.replace(month=3,day=31),self.cfg,self.data))
        with self.assertRaises(ValueError):w.schedule(self.now.replace(year=2028),self.cfg,self.data)
    def test_calendar_override(self):
        (self.data/'calendar.csv').write_text('date\n2025-01-01\n2025-12-31\n')
        self.assertFalse(w.schedule(self.now,self.cfg,self.data))
    def test_idempotent_and_report(self):
        a=self.execute()
        self.assertEqual(w.canonical(a),w.canonical(self.execute()))
        self.assertEqual(self.store.verify()[0],1)
        w.publish(a,self.root/'reports','day')
        txt=(self.root/'reports/latest.html').read_text()
        self.assertIn('Cloud archive',txt)
        self.assertNotIn('const SNAP=null;',txt)
    def test_restart(self):
        p=self.root/'new.db'
        for i in range(2):
            db=sqlite3.connect(p)
            try:
                st=w.Store(db);w.process(st,self.cfg,self.now,self.data)
                self.assertEqual(st.verify()[0],1)
            finally:db.close()
    def test_chain_tampering(self):
        self.execute()
        self.db.execute("UPDATE runs SET payload='{}'")
        with self.assertRaises(ValueError):self.store.verify()
    def test_mismatch(self):
        (self.data/'reference.csv').write_text(self.bars.replace('101','103'))
        with self.assertRaises(ValueError):self.execute()
        self.assertEqual(self.store.verify()[0],0)
    def test_halt(self):
        (self.data/'HALT').touch()
        with self.assertRaises(ValueError):self.execute()
    def test_independent_reference_required(self):
        (self.data/'reference.csv').unlink()
        with self.assertRaises(ValueError):self.execute()
    def test_forward(self):
        self.execute()
        for dt in (3,4):
            self.now=self.now.replace(day=dt)
            self.bars+=f'2025-06-0{dt},TEST,100,101,1200000\n'
            for name in ('bars','reference'):(self.data/(name+'.csv')).write_text(self.bars)
            a=self.execute()
            self.assertEqual(a['journal']['history'][-1]['day'],str(self.now.date()))
        self.assertEqual(self.store.verify()[0],3)
    def test_db_transaction(self):
        with patch('desk.paper',side_effect=ValueError):
            with self.assertRaises(ValueError):self.execute()
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.store.verify()[0],0)
    def test_metric_privacy(self):
        status=w.Status()
        status.values.update(w.metrics(self.execute()))
        out=status.text()
        self.assertIn('saarthi_universe 1',out)
        self.assertNotIn('TEST',out)
        self.assertNotIn('db_password',out)
    def test_endpoint(self):
        server=w.ThreadingHTTPServer(('127.0.0.1',0),w.Endpoint)
        self.addCleanup(server.server_close)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        self.addCleanup(server.shutdown)
        for path,code in [('/metrics',200),('/health',200),('/reports',404),('/private',404)]:
            c=http.client.HTTPConnection(*server.server_address,timeout=4)
            c.request('GET',path);r=c.getresponse();r.read()
            self.assertEqual(r.status,code);c.close()
    def test_demo_paper_blocked(self):
        (self.root/'config.json').write_text(json.dumps(dict(self.cfg,source='demo')))
        with self.assertRaises(ValueError):w.config()
    def test_regeneration(self):
        original=(self.root/'secrets/db_password').read_bytes()
        bootstrap.init(self.root)
        self.assertEqual(original,(self.root/'secrets/db_password').read_bytes())
    def test_snapshot_once(self):
        cfg=dict(self.cfg,source='upstox',capture=True)
        (self.data/'expiries.json').write_text('[{"expiry":"2025-06-12","lot":25,"rate":0.06}]')
        with patch('cloud.worker.secret',return_value='mock'),patch('upstox_data.capture',return_value=[{'side':'CE'}]) as fn:
            for minute in [10,15,16,27]:
                w.capture_chain(cfg,self.now.replace(hour=15,minute=minute),self.data)
            self.assertEqual(fn.call_count,1)
    def test_tamper_replay_denied(self):
        self.execute()
        self.db.execute("UPDATE runs SET payload='{}'")
        with self.assertRaises(ValueError):self.execute()
    def test_missing_capture(self):
        cfg=dict(self.cfg,source='upstox',capture=True)
        (self.data/'mapping.json').write_text('{"TEST":"NSE_EQ|TEST"}')
        with patch('cloud.worker.secret',return_value='mock'),patch('upstox_data.history',return_value=[{'symbol':'TEST'}]):
            with self.assertRaisesRegex(ValueError,'snapshot missing'):
                w.read_files(cfg,self.now.date(),self.data)
    def test_ping_disabled(self):
        with patch('inputs.request') as req:
            w.ping()
            req.assert_not_called()
