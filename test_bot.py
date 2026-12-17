import unittest, tempfile, json, os
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from datetime import date,timedelta
import inputs as src,engine as e,bot

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.end,cls.b,cls.o,cls.ev=src.demo()
        cls.days,cls.book=e.market(cls.b,cls.end)
    def test_duplicate(self):
        with self.assertRaises(ValueError):e.market(self.b+self.b[:1],self.end)
    def test_gap(self):
        with self.assertRaises(ValueError):e.market(self.b[1:],self.end)
    def test_nan(self):
        with self.assertRaises(ValueError):e.num('nan')
    def test_crossed(self):
        with self.assertRaises(ValueError):e.chain([dict(self.o[0],bid=200)],self.end)
    def test_iv(self):
        for a in ('CE','PE'):
            p=e.bs(100,105,.5,.06,.22,a)[0]
            self.assertAlmostEqual(e.implied(100,105,.5,.06,p,a)[0],.22)
    def test_no_roll(self):
        rows=self.o[:24]
        m=e.straddles(rows,e.chain(rows,self.end))
        self.assertEqual(sum(x['pnl_before_fees'] is None for x in m),1)
    def test_rank(self):
        rows=self.o[:24]
        self.assertIsNone(e.chain(rows,self.end)[-1]['rank'])
    def test_causality(self):
        a=e.replay(self.days,self.book)
        b=e.replay(self.days[:180],self.book)
        self.assertEqual(a['curve'][:130],b['curve'])
        self.assertTrue(b['trades'])
    def test_next_open(self):
        bars=[(100,100,1e6)]*50+[(100,110,1e6),(110.5,112,1e6)]
        t=e.replay(self.days[:52],{'X':bars})['trades']
        self.assertEqual(t,[[str(self.days[51]),'X','ENTER',9,110.5,None]])
    def test_gap_halt(self):
        bars=[(100,100,1e6)]*50+[(100,110,1e6),(110.5,112,1e6),(10,10,1e6),(8,7,1e6)]
        a=e.replay(self.days[:54],{s:bars for s in 'ABCD'})
        self.assertTrue(a['paused'])
        self.assertFalse(a['open_positions'])
    def test_html(self):
        self.assertNotIn('<script>',bot.table(['test'],[['<script>']]))
    def test_feed(self):
        xml=b'<rss><channel><item><title>Rail bid</title><pubDate>Mon, 01 Jan 2024 08:00:00 GMT</pubDate></item></channel></rss>'
        with patch('inputs.request',return_value=xml):
            a=src.feed(dict(url='https://example.org/rss',keyword='rail',symbol='SECTOR'),self.end,{})
            self.assertEqual(a[0]['kind'],'UNVERIFIED')
    def test_openalgo(self):
        response=dict(status='success',data=[dict(timestamp=1704067200,open=1,close=2,volume=5000)])
        with patch.dict(os.environ,OPENALGO_APIKEY='test'),patch('inputs.request',return_value=json.dumps(response)) as f,patch('inputs.time.sleep'):
            r=src.history(['TEST'],self.end)
            self.assertEqual(f.call_args.args[1],'/api/v1/history')
            self.assertEqual(r[0]['date'],'2024-01-01')
    def test_file_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            import csv
            with open(Path(tmp)/'bars.csv','w',newline='') as h:
                w=csv.DictWriter(h,fieldnames=list(self.b[0]))
                w.writeheader();w.writerows(self.b)
            a=SimpleNamespace(data=tmp,asof=str(self.end),demo=False,openalgo=None,feeds=False)
            self.assertEqual(bot.run(a)['options'],[])
            a.asof=str(self.end+timedelta(days=1))
            with self.assertRaises(ValueError):bot.run(a)
    def test_fee_boundary(self):
        bars=[(100,100,1e6)]*50+[(100,110,1e6),(111,112,1e6)]
        self.assertFalse(e.replay(self.days[:52],{'X':bars})['trades'])
    def test_snapshot(self):
        import upstox_data as u
        expiry=self.end+timedelta(days=30)
        q={'market_data':dict(bid_price=23,ask_price=24)}
        row=dict(expiry=str(expiry),underlying_spot_price=1000,strike_price=1000,call_options=q,put_options=q)
        with patch('upstox_data.get',return_value=[row]):
            self.assertEqual(len(u.capture(expiry,25,.06,self.end)),2)
    def test_upstox_bars(self):
        import upstox_data as u
        raw=[[str(d)+'T00:00:00+05:30',100,101,99,100,500000] for d in self.days]
        with patch('upstox_data.get',return_value={'candles':raw}),patch('upstox_data.time.sleep'):
            self.assertEqual(len(u.history({'TEST':'NSE_EQ|TEST'},self.end)),320)
if __name__=='__main__':unittest.main()
