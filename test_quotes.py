from datetime import date, datetime, timedelta
from math import exp, log, sqrt
from statistics import NormalDist
from unittest import TestCase
from unittest.mock import patch

import desk
import engine


DAY = date(2025, 3, 3)
EXPIRY = DAY + timedelta(days=30)


def black(forward, strike, days, vol, side):
    t = days / 365
    sd = vol * sqrt(t)
    d1 = log(forward / strike) / sd + sd / 2
    sign = 1 if side == 'CE' else -1
    cdf = NormalDist().cdf
    return sign * exp(-.06 * t) * (forward * cdf(sign * d1) - strike * cdf(sign * (d1 - sd)))


def quotes(day=DAY, expiry=EXPIRY, timed=True, vol=.28):
    rows = []
    for k in (980, 1000, 1020):
        for side in ('CE', 'PE'):
            mid = black(980, k, (expiry - day).days, vol, side)
            row = dict(date=str(day), expiry=str(expiry), symbol='INDEX', spot=1000,
                       strike=k, side=side, lot=25, bid=mid - .05, ask=mid + .05, rate=.06)
            if timed:
                row.update(quoted_at=f'{day}T15:19:59+05:30', observed_at=f'{day}T15:20:00+05:30',
                           bid_size=50, ask_size=25)
            rows.append(row)
    return rows


class QuoteLab(TestCase):
    def test_wide_spread_probability_bases(self):
        rows = quotes()
        for r in rows:
            mid = (r['bid'] + r['ask']) / 2
            r.update(bid=mid - 5, ask=mid + 5)
        snap, = engine.chain(rows, DAY)
        desk.analytics([snap], fees=25)
        self.assertAlmostEqual(snap['lot'] * snap['premium_mid'], 1561.06, places=2)
        self.assertEqual(snap['debit'], 1811.06)
        self.assertEqual(snap['prob_fees'], 25)
        self.assertEqual(snap['prob'], snap['prob_mid'])
        self.assertAlmostEqual(snap['prob_mid'], 42.6767017186)
        self.assertAlmostEqual(snap['prob_ask'], 35.6252738841)
        self.assertAlmostEqual(snap['prob_cost'], 34.9625421814)
        self.assertAlmostEqual(snap['prob_mid'] - snap['prob_ask'], 7.05, places=2)
        for side, expected in [('call', 30.6949473472), ('put', 32.9162957869)]:
            p = desk.expiry_probabilities(snap, side, fees=25)
            self.assertAlmostEqual(p['prob_cost'], expected)
            self.assertGreater(p['prob_mid'], p['prob_ask'])
            self.assertGreater(p['prob_ask'], p['prob_cost'])
        desk.analytics([snap])
        self.assertEqual(snap['prob_fees'], 0)
        self.assertEqual(snap['prob_ask'], snap['prob_cost'])

    def test_single_legs_with_asymmetric_spreads_and_legacy_carry(self):
        rows = quotes(timed=False)
        for r in rows:
            if r['side'] == 'PE':
                r['bid'] -= 2
                r['ask'] += 2
        snap, = engine.chain(rows, DAY)
        t = 30 / 365
        sigma = snap['iv_pct'] / 100
        law = NormalDist(log(snap['spot']) + (snap['rate'] - sigma**2 / 2) * t, sigma * sqrt(t))
        for side in ('call', 'put'):
            r = next(q for q in rows if q['strike'] == snap['strike'] and
                     q['side'] == ('CE' if side == 'call' else 'PE'))
            p = desk.expiry_probabilities(snap, side, fees=75)
            for field, premium in [('prob_mid', (r['bid'] + r['ask']) / 2),
                                   ('prob_ask', r['ask']), ('prob_cost', r['ask'] + 3)]:
                expected = (1 - law.cdf(log(snap['strike'] + premium)) if side == 'call'
                            else law.cdf(log(snap['strike'] - premium)))
                self.assertAlmostEqual(p[field], 100 * expected)

    def test_zero_spread_impossible_put_and_invalid_fees(self):
        rows = quotes()
        for r in rows:
            r['bid'] = r['ask'] = (r['bid'] + r['ask']) / 2
        snap, = engine.chain(rows, DAY)
        for side in ('call', 'put', 'both'):
            p = desk.expiry_probabilities(snap, side)
            self.assertEqual(p['prob_mid'], p['prob_ask'])
            self.assertEqual(p['prob_ask'], p['prob_cost'])
        self.assertEqual(desk.expiry_probabilities(snap, 'put', fees=25000)['prob_cost'], 0)
        for fees in (-1, float('inf'), float('nan')):
            with self.assertRaises(ValueError):
                desk.expiry_probabilities(snap, fees=fees)
        with self.assertRaises(ValueError):
            desk.expiry_probabilities(dict(snap, lot=0), fees=5)

    def test_parity_forward_and_spot_greeks(self):
        rows = quotes()
        rows[0]['quoted_at'] = f'{DAY}T09:49:57+00:00'
        snap, = engine.chain(rows, DAY)
        self.assertTrue(snap['timed'])
        self.assertEqual((snap['pair_count'], snap['age_seconds']), (3, 3))
        self.assertAlmostEqual(snap['forward'], 980)
        self.assertLess(snap['forward_low'], 980)
        self.assertGreater(snap['forward_high'], 980)
        self.assertEqual((snap['strike'], snap['iv_pct']), (980, 28))

        def value(spot, vol=.28):
            return 25 * sum(black(.98 * spot, 980, 30, vol, side) for side in ('CE', 'PE'))

        self.assertAlmostEqual(snap['premium_mid'], value(1000) / 25)
        self.assertAlmostEqual(snap['delta'], (value(1000.1) - value(999.9)) / .2, places=4)
        self.assertAlmostEqual(snap['gamma'], (value(1000.1) - 2*value(1000) + value(999.9)) / .01, places=4)
        self.assertAlmostEqual(snap['vega'], (value(1000, .2801) - value(1000, .2799)) * 50, places=4)

    def test_incompatible_spreads_rejected_before_inversion(self):
        rows = quotes()
        rows[0]['bid'] += 1
        rows[0]['ask'] += 1
        with patch('engine.implied') as solve:
            with self.assertRaisesRegex(ValueError, 'parity'):
                engine.chain(rows, DAY)
            solve.assert_not_called()

    def test_stale_missing_or_unsynchronized(self):
        for change in (dict(quoted_at=f'{DAY}T15:18:59+05:30'),
                       dict(quoted_at=f'{DAY}T15:20:01+05:30'),
                       dict(quoted_at=f'{DAY}T15:19:56+05:30'),
                       dict(quoted_at=f'{DAY}T15:19:59'),
                       dict(observed_at=f'{DAY}T15:20:01+05:30'),
                       dict(observed_at=''), dict(bid_size=0), dict(ask_size=1.5)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rows = quotes()
                rows[0].update(change)
                engine.chain(rows, DAY)
        for rows in (quotes()[:2], quotes()[:-1], quotes()[:2] + quotes(timed=False)[2:]):
            with self.assertRaises(ValueError):
                engine.chain(rows, DAY)

    def test_capture_cutoff(self):
        cutoff = datetime.fromisoformat(f'{DAY}T15:20:00+05:30')
        self.assertTrue(engine.chain(quotes(), DAY, cutoff=cutoff))
        with self.assertRaisesRegex(ValueError, 'cutoff'):
            engine.chain(quotes(), DAY, cutoff=cutoff - timedelta(seconds=1))

    def test_legacy_unverified_and_separate_rank(self):
        rows = []
        for i in range(252):
            day = DAY - timedelta(days=252 - i)
            rows.extend(quotes(day, day + timedelta(days=30), False, .25 + i * .0001))
        snapshots = engine.chain(rows + quotes(), DAY)
        legacy, timed = snapshots[0], snapshots[-1]
        self.assertFalse(legacy['timed'])
        self.assertIn('unverified', legacy['model'])
        self.assertIsNone(legacy['forward'])
        self.assertTrue(timed['timed'])
        self.assertIsNone(timed['rank'])
        self.assertIsNone(timed['percentile'])

    def test_quote_changes_require_both_sides_and_matching_timing(self):
        next_day = DAY + timedelta(days=1)

        def mark(rows):
            snapshots = engine.chain(rows, next_day)
            return engine.straddles(rows, snapshots)[0]['pnl_before_fees']

        rows = quotes() + quotes(next_day)
        self.assertAlmostEqual(mark(rows), round(25 * sum(rows[i+6]['bid'] - rows[i]['ask'] for i in (0, 1)), 2))
        rows[7]['bid_size'] = 24
        self.assertIsNone(mark(rows))
        rows[7]['bid_size'] = 25
        rows[0]['ask_size'] = 24
        self.assertIsNone(mark(rows))
        self.assertIsNone(mark(quotes() + quotes(next_day, timed=False)))
