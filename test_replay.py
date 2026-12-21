from copy import deepcopy
import json
import unittest

import replay


class DecisionReplay(unittest.TestCase):
    def setUp(self):
        self.spec = replay.scenario()
        self.tape = self.spec['sessions']

    def rows(self):
        return replay.run(self.spec)['rows']

    def test_no_lookahead(self):
        frozen = deepcopy(self.spec)
        rows = self.rows()
        self.assertEqual(self.spec, frozen)
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(len(r['views']) == 12 for r in rows))
        self.assertNotIn('2025-03-31', rows[0]['evidence'])  # filed after 17:45
        self.assertIn('2025-03-31 v1', rows[1]['evidence'])
        self.assertNotIn('v2', rows[7]['evidence'])  # published but not ingested
        self.assertIn('v2', rows[8]['evidence'])
        self.assertEqual(rows[8]['views'][2]['stance'], 'VETO')
        self.spec['filings'].pop(3)
        self.assertEqual(self.rows()[:8], rows[:8])
        self.assertNotEqual(self.rows()[8]['decision'], rows[8]['decision'])
        json.dumps(rows, allow_nan=False)

    def test_reconstruction_requires_explicit_choice(self):
        self.spec['filings'][3]['first_seen_at'] = ''
        with self.assertRaises(ValueError):
            self.rows()
        result = replay.run(self.spec, 'publication')
        self.assertIn('reconstruction', result['assumption'])
        self.assertIn('v2', result['rows'][7]['evidence'])

    def test_warning_rejection_and_first_fill(self):
        result = replay.run(self.spec)
        rows = result['rows']
        self.assertEqual(rows[1]['decision'], 'EXIT REVIEW')
        self.assertIn('QUEUED SELL 100', rows[1]['signal'])
        self.assertEqual(rows[2]['fill']['state'], 'UNFILLED')
        self.assertEqual(rows[2]['shares'], 100)
        self.assertIsNone(rows[2]['realized'])
        self.assertEqual(rows[3]['fill']['queued_at'], rows[1]['cutoff'])
        self.assertEqual(rows[3]['realized'], -6074.58)
        self.assertEqual(rows[3]['shares'], 0)
        self.assertEqual(rows[3]['stress_shares'], 100)
        self.assertEqual(rows[3]['stress_nav'], 95000)
        w = result['warning']
        self.assertEqual((w['at'], w['price']), (rows[1]['cutoff'], 475))
        self.assertEqual((w['first_fill'], w['first_price']), ('2025-05-15', 440))
        self.assertEqual((w['gross_loss'], w['budget_pct'], w['net_loss']), (6000, 240, 6074.58))

    def test_raw_fills_split_basis_rename_and_dividend(self):
        rows = self.rows()
        self.assertEqual(rows[4]['decision'], 'RESEARCH')
        self.assertEqual(rows[5]['fill']['price'], 510)
        self.assertEqual((rows[5]['shares'], rows[6]['shares']), (100, 200))
        self.assertEqual(rows[5]['basis'], rows[6]['basis'])
        self.assertEqual(rows[5]['nav'], rows[6]['nav'])
        self.assertEqual(rows[6]['return_pct'], 0)
        self.assertEqual(rows[6]['decision'], 'MONITOR')
        self.assertLess(rows[6]['mean_50'], 256)
        self.assertEqual(rows[5]['views'][0]['reason'], rows[6]['views'][0]['reason'])
        self.assertEqual(rows[5]['filings'], rows[6]['filings'])
        self.assertEqual(rows[7]['symbol'], 'LUMENX')
        self.assertEqual(rows[9]['distribution'], 200)
        self.assertAlmostEqual(rows[9]['cash'] - rows[8]['cash'], 200)
        self.assertEqual(rows[9]['return_pct'], round(200/258, 5))
        for row in rows:
            self.assertAlmostEqual(row['nav'], row['cash'] + row['close'] * row['shares'])
            self.assertAlmostEqual(row['stress_nav'], row['stress_cash'] + row['close'] * row['stress_shares'])

    def test_split_adjusts_queued_order(self):
        self.spec['sessions'] = self.tape[:4]
        self.tape[3].update(split=2, open=220, close=225)
        result = replay.run(self.spec)
        self.assertEqual(result['rows'][3]['fill']['filled'], 200)
        self.assertEqual(result['warning']['gross_loss'], 6000)

    def test_charges_take_effect_by_side_on_fill_day(self):
        rows = self.rows()
        self.assertEqual(rows[3]['fill']['charges'], dict(brokerage=8.8, exchange=4.4,
                         gst=2.38, depository=15, stamp=0, stt=44))
        self.assertEqual(rows[5]['fill']['charges'], dict(brokerage=5.1, exchange=5.1,
                         gst=1.84, depository=0, stamp=7.65, stt=51))
        self.assertEqual(rows[5]['basis'], 51070.69)
        self.spec['costs'] = self.spec['costs'][1:]
        with self.assertRaisesRegex(ValueError, 'schedule'):
            self.rows()

    def test_partial_uses_prior_volume_and_retries_balance(self):
        self.tape[2]['volume'] = 40000
        self.spec['sessions'] = self.tape[:5]
        result = replay.run(self.spec)
        partial, final = result['rows'][3:5]
        self.assertEqual(partial['fill']['state'], 'PARTIAL')
        self.assertEqual(partial['fill']['filled'], 40)
        self.assertEqual(partial['basis'], 30000)
        self.assertEqual(final['fill']['filled'], 60)
        self.assertEqual(final['shares'], 0)
        self.assertEqual(result['warning']['gross_loss'], 5400)
        self.tape[3]['volume'] = 1
        self.assertEqual(self.rows()[3]['fill'], partial['fill'])
        self.assertFalse(replay.run(self.spec)['warning']['complete'])

    def test_no_assumed_fill_or_mark_on_suspension_or_delisting(self):
        self.tape[2] = dict(date=self.tape[2]['date'], status='SUSPENDED')
        self.tape[3] = dict(date=self.tape[3]['date'], status='DELIST')
        self.spec['sessions'] = self.tape[:4]
        result = replay.run(self.spec)
        for r in result['rows'][-2:]:
            self.assertIsNone(r['nav'])
            self.assertEqual(r['shares'], 100)
            self.assertEqual(r['fill']['state'], 'UNFILLED')
        self.assertFalse(result['warning']['complete'])
        self.assertIsNone(result['warning']['first_price'])
        self.assertEqual(result['rows'][-1]['signal'], '')

    def test_sell_can_recover_after_warning(self):
        self.tape[3]['open'] = 505
        w = replay.run(self.spec)['warning']
        self.assertEqual(w['gross_realized'], 500)
        self.assertEqual((w['gross_loss'], w['net_loss'], w['budget_pct']), (0, 0, 0))

    def test_unaffordable_and_blocked_entries_expire(self):
        self.tape[5]['open'] = 990
        r = self.rows()[5]
        self.assertEqual((r['shares'], r['fees'], r['basis']), (0, 0, 0))
        self.assertEqual(r['fill']['reason'], 'insufficient cash')
        self.tape[5]['status'] = 'BUY_BLOCKED'
        self.assertEqual(self.rows()[5]['fill']['reason'], 'BUY_BLOCKED')

    def test_new_listing_has_no_prior_signal(self):
        self.spec.update(shares=0, listed=False, history=[])
        self.tape[0]['status'] = 'LIST'
        rows = self.rows()
        self.assertTrue(all(r['decision'] == 'WAIT' and r['shares'] == 0 for r in rows))
        self.assertIn('LIST', rows[0]['action'])

    def test_bad_tape_fails_closed(self):
        for invalid in [dict(date='2025-05-12'), dict(close=float('inf')), dict(open=-1),
                        dict(volume=0), dict(status='UNKNOWN'), dict(split=0), dict(split=10**8),
                        dict(split=1.5), dict(dividend=-1), dict(bonus=2), dict(status='SUSPENDED')]:
            self.tape[1] = dict(replay.scenario()['sessions'][1], **invalid)
            with self.subTest(invalid), self.assertRaises(ValueError):
                self.rows()


if __name__ == '__main__':
    unittest.main()
