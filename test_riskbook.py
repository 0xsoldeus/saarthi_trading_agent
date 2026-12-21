import json
from unittest import TestCase

import guard
import riskbook


def link(symbol, **fields):
    return dict(dict(symbol=symbol, available='2025-05-01', kind='CUSTOMER',
                     tag='Grid authority', active='1', source='Annual report'), **fields)


class RiskBook(TestCase):
    def setUp(self):
        # Three ₹50,000 positions with different quantities, liquidity and shared exposures.
        holdings = {'A': dict(q=100, cost=500), 'B': dict(q=500, cost=99), 'C': dict(q=50, cost=900)}
        industrial = dict(sector='Industrial', date='2025-04-01', source='Report', fcf=1, de=1, stale=False)
        facts = {'A': industrial, 'B': dict(industrial, sector='Industrial  '), 'C': dict(industrial, sector='Energy')}
        self.a = dict(asof='2025-06-02', holdings=holdings, facts=facts, cases=[], quality=[])
        book = {s: [(100, 50000 / h['q'], 1000)] * 22 for s, h in holdings.items()}
        self.x = dict(book=book, exposures=[
            link('A'), link('B', tag='GRID   AUTHORITY'),
            link('B', kind='REFINANCING', tag='2026 debt'),
            link('C', kind='REFINANCING', tag='2026 debt')])
        self.a['guard'] = guard.review(self.a, self.x)

    def test_common_risks_are_separate_scenarios(self):
        r = riskbook.build(self.a, self.x)
        json.dumps(r, allow_nan=False)
        self.assertEqual((r['value'], r['gap_loss'], r['selloff_loss']), (150000, 15000, 30000))
        self.assertEqual((r['days'], r['thin_days']), (10, 20))
        self.assertEqual([p['days'] for p in r['positions']], [2, 10, 1])
        self.assertEqual([p['selloff_loss'] for p in r['positions']], [10000] * 3)
        groups = {g['tag']: g for g in r['groups']}
        customer = groups['Grid authority']
        self.assertEqual((customer['value'], customer['pct'], customer['loss']), (100000, 66.67, 25000))
        self.assertEqual(customer['by_symbol'], {'A': 12500, 'B': 12500})
        self.assertEqual(groups['2026 debt']['symbols'], ['B', 'C'])
        self.assertEqual(groups['Industrial']['loss'], 15000)
        self.assertEqual(groups['Energy']['loss'], 7500)

    def test_asof_and_inactive_links(self):
        self.x['exposures'][:0] = [
            link('A', available='2025-06-02', active='0'),
            link('A', available='2025-06-03'),
            link('B', available='2025-06-03', active='0'),
            link('B', available='2025-05-10', source='Reconfirmed')]
        r = riskbook.build(self.a, self.x)
        customer = next(g for g in r['groups'] if g['kind'] == 'CUSTOMER')
        self.assertEqual(customer['symbols'], ['B'])
        self.assertEqual(customer['evidence'][0]['source'], 'Reconfirmed')
        self.assertEqual(r['positions'][0]['customers'], [])

    def test_bad_links(self):
        for fields in (dict(kind='SECTOR'), dict(tag=' '), dict(source=' '), dict(active='2'),
                       dict(tag='  GRID AUTHORITY '), dict(available='20250501')):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                riskbook.build(self.a, dict(self.x, exposures=[link('A'), link('A', **fields)]))

    def test_missing_price_and_subtotals(self):
        self.a['guard']['positions'] = [self.a['guard']['positions'][0],
                                        dict(symbol='B', q=100, status='NO PRICE')]
        r = riskbook.build(self.a, self.x)
        self.assertEqual((r['missing'], r['value'], r['gap_loss']), (['B'], 50000, 5000))
        self.assertIsNone(r['days'])
        self.assertIsNone(r['positions'][1]['selloff_loss'])
        self.assertIsNone(r['groups'][0]['by_symbol']['B'])
        self.a['guard']['positions'].pop(0)
        all_missing = riskbook.build(self.a, self.x)
        self.assertIsNone(all_missing['value'])
        self.assertIsNone(all_missing['groups'][0]['loss'])

    def test_reprice_after_personal_ledger_replaces_imported_holdings(self):
        import launch
        from test_desk import config
        from test_guard import doc, trade

        cfg = config()
        cfg['files'].update(
            holdings='symbol,quantity,average_cost\nTEST,100,90\n',
            exposures=riskbook.HEADERS['exposures'] + '\n2025-05-15,TEST,CUSTOMER,Grid,1,Example\n')
        a, x = launch.make(cfg, cfg['files'])
        self.assertEqual(a['riskbook']['groups'][0]['loss'], 2525)
        guard.bind(a, x, doc(trade(), trade(id='2', symbol='GONE')))
        self.assertEqual(a['riskbook']['missing'], ['GONE'])
        self.assertEqual(a['riskbook']['groups'][0]['loss'], 252.50)

    def test_volume_capacity_and_coverage(self):
        self.x['book']['A'] = [(100, 500, 39)] * 19 + [(100, 500, 1e8)]
        self.x['book']['B'] = self.x['book']['B'][:19]
        r = riskbook.build(self.a, self.x)
        a, b, _ = r['positions']
        self.assertEqual(a['days'], 100)
        self.assertIsNone(a['thin_days'])
        self.assertIsNone(b['days'])
        self.assertIsNone(r['thin_days'])

    def test_missing_tags_and_unverified_data(self):
        del self.x['exposures']
        self.a.update(quality=['One price source'], facts={})
        r = riskbook.build(self.a, self.x)
        self.assertFalse(r['groups'])
        self.assertTrue(any('verification' in note for note in r['notes']))
        self.assertTrue(any('tags' in note for note in r['notes']))

    def test_round_each_holding_before_subtotalling(self):
        for p in self.a['guard']['positions']:
            p['value'] = 100.05
        r = riskbook.build(self.a, self.x)
        self.assertEqual(r['gap_loss'], 30.03)
