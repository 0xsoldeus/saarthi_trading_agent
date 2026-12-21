from datetime import date, datetime, timedelta
from math import exp, log, sqrt
from statistics import NormalDist
from unittest import TestCase
from unittest.mock import patch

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
