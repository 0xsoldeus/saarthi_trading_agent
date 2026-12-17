import unittest
from datetime import date,timedelta
from engine import replay

class OrderTests(unittest.TestCase):
    def setUp(self):
        self.days=[date(2025,1,1)+timedelta(days=i) for i in range(52)]
        self.book={s:[(100,100,1000000)]*50+[(100,110,1000000),(110,110,1000000)] for s in 'ABCDE'}
    def test_no_replacement_at_open(self):
        self.book['A'][-1]=(130,130,1000000)
        r=replay(self.days,self.book)
        self.assertEqual(set(r['open_positions']),set('BCD'))
        self.assertEqual(r['cancelled'],1)
    def test_prior_trend_wins(self):
        self.book['E'][-2]=(110,115,1000000)
        r=replay(self.days,self.book)
        self.assertEqual(set(r['open_positions']),set('ABCE'))
    def test_no_affordable_shares(self):
        r=replay(self.days,self.book,capital=1000)
        self.assertEqual(r['unaffordable'],5)
        self.assertEqual(r['mean_exposure'],0)
        self.assertIsNone(r['win_pct'])
    def test_order_independence(self):
        a=replay(self.days,self.book)
        self.assertEqual(a,replay(self.days,dict(reversed(self.book.items()))))
