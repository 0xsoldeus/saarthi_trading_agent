import unittest
from datetime import date,datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from evidence import cases,assess,sessions,reaction
from inputs import rows,IST
from case_study import study,root
from reconcile import compare

class Evidence(unittest.TestCase):
    def setUp(self):
        self.docs=rows(root/'example/contracts.csv',{})
        self.cut=datetime(2025,4,1,tzinfo=IST)
        self.days=sessions(date(2025,3,28),date(2025,4,2))
        self.ref=[dict(symbol='HAL',date=str(d),open=100,close=99,volume=200) for d in self.days]
        self.book={'HAL':[(100,99,200)]*3}
    def test_hal(self):
        r=study()
        self.assertEqual(r['timeline'][0],[])
        self.assertEqual(r['timeline'][1][0]['status'],'UNCONFIRMED')
        self.assertEqual(r['prices']['session'],'2025-04-01')
        self.assertLess(r['prices']['intraday_pct'],0)
    def test_duplicates(self):
        self.assertEqual(cases(self.docs*2,self.cut)[0]['crore'],'62700')
    def test_mismatch(self):
        self.docs[0]['crore']='62701'
        self.assertIsNone(cases(self.docs,self.cut)[0]['crore'])
    def test_cancellation(self):
        self.docs.append(dict(self.docs[0],stage='CANCELLED'))
        self.assertEqual(cases(self.docs,self.cut)[0]['status'],'CANCELLED')
    def test_same_url(self):
        self.docs[0]['url']=self.docs[1]['url']
        self.assertIsNone(cases(self.docs,self.cut)[0]['crore'])
    def test_calendar(self):
        self.assertEqual(len(self.days),3)
        self.assertEqual(sessions(date(2026,1,15),date(2026,1,15)),[])
        self.assertEqual(len(sessions(date(2026,2,1),date(2026,2,1))),1)
    def test_missing(self):
        self.assertTrue(assess(self.days[::2],{'HAL':self.book['HAL'][::2]},self.ref[::2]))
    def test_agree(self):
        self.assertEqual(assess(self.days,self.book,self.ref),[])
    def test_mismatch_volume(self):
        self.ref[1]['volume']=201
        self.assertTrue(assess(self.days,self.book,self.ref))
    def test_compare(self):
        days=sessions(date(2025,1,1),date(2025,6,2))
        bars=[dict(self.ref[0],date=str(d)) for d in days]
        with TemporaryDirectory() as tmp,patch('reconcile.history',return_value=bars),patch('reconcile.other',return_value=bars):
            self.assertFalse(compare({'HAL':'test'},days[-1],Path(tmp)/'result'))
