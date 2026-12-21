"""Reconcile thesis transitions in the desk, personal ledger and committee."""
from unittest import TestCase

import desk
import guard
import launch
from test_desk import config, days
from test_filings import annual
from test_guard import doc, trade


def risk(day='2025-05-12', kind='THESIS_BROKEN'):
    return dict(available=day, symbol='TEST', kind=kind, source=f'Filing {day}')


def restoration(day='2025-05-30'):
    return dict(available=day, symbol='TEST', kind='THESIS_RESTORED',
                source='https://example.org/renewal', fact='Contract restored',
                assumption='Customer renews')


class ThesisHistory(TestCase):
    def report(self, events=(), disclosures=(), **purchase):
        # Flat, liquid prices and a complete plan through 2 June. Only the
        # supplied events and purchase cost should change the guard verdict.
        cfg = config()
        files = dict(cfg['files'], filings=desk.encode([annual()]))
        if events:
            files['risk_events'] = desk.encode(events)
        if disclosures:
            files['disclosures'] = desk.encode(disclosures)
        a, x = launch.make(cfg, files)
        initial = a['guard']['flags']['TEST']
        self.assertEqual(guard.review(a, x)['flags']['TEST'], initial)
        guard.bind(a, x, doc(trade(**purchase)))
        flag = a['guard']['flags']['TEST']
        self.assertEqual(initial, flag)
        self.assertEqual(flag['thesis'], a['memos']['TEST']['thesis'])
        return a

    def test_restoration_clears_the_risk_veto_and_preserves_both_sources(self):
        a = self.report([risk()], [restoration()])
        flag = a['guard']['flags']['TEST']
        self.assertEqual(a['guard']['positions'][0]['status'], 'MONITOR')
        self.assertFalse(flag['urgent'])
        self.assertFalse(flag['events'])
        self.assertEqual(a['council']['TEST']['views'][6]['stance'], 'MIXED')
        m = a['memos']['TEST']
        self.assertNotIn('No explicit thesis break recorded', ' '.join(m['changes']))
        self.assertEqual(m['thesis']['status'], 'RESTORED')
        self.assertEqual(m['thesis']['date'], '2025-05-30')
        self.assertEqual(m['thesis']['origin'], 'disclosures.csv')
        self.assertEqual(m['thesis']['source'], restoration()['source'])
        self.assertEqual([(f['date'], f['origin'], f['source']) for f in m['facts']], [
            ('2025-05-12', 'risk_events.csv', risk()['source']),
            ('2025-05-30', 'disclosures.csv', restoration()['source'])])

    def test_rebreak_is_active_regardless_of_file_order(self):
        later = risk('2025-06-02')
        a = self.report([later, risk()], [restoration('2025-06-03'), restoration()])
        m = a['memos']['TEST']
        self.assertEqual(m['thesis']['status'], 'BROKEN')
        self.assertEqual(m['thesis']['date'], later['available'])
        self.assertEqual(m['thesis']['origin'], 'risk_events.csv')
        self.assertEqual(m['thesis']['source'], later['source'])
        self.assertEqual([f['date'] for f in m['facts']], ['2025-05-12', '2025-05-30', '2025-06-02'])
        self.assertEqual(a['guard']['positions'][0]['status'], 'EXIT REVIEW')
        self.assertEqual(a['council']['TEST']['views'][6]['stance'], 'VETO')
        self.assertEqual(m['decision'], 'WAIT IN CASH')

    def test_only_risk_events_expire_after_30_days(self):
        for day, state, verdict in [('2025-05-03', 'BROKEN', 'EXIT REVIEW'),
                                    ('2025-05-02', 'EXPIRED', 'MONITOR')]:
            with self.subTest(day=day):
                a = self.report([risk(day)])
                self.assertEqual(a['memos']['TEST']['thesis']['status'], state)
                self.assertEqual(a['guard']['positions'][0]['status'], verdict)
        persistent = dict(restoration('2025-04-30'), kind='THESIS_BROKEN',
                          source='https://example.org/break', fact='Contract lost')
        a = self.report([risk('2025-05-02')], [persistent])
        state = a['memos']['TEST']['thesis']
        self.assertEqual(state['status'], 'BROKEN')
        self.assertEqual(state['source'], persistent['source'])
        self.assertEqual(a['guard']['positions'][0]['status'], 'EXIT REVIEW')

    def test_restoration_does_not_clear_unrelated_reasons(self):
        a = self.report([risk(), risk('2025-05-15', 'DEFAULT')], [restoration()])
        self.assertEqual(a['memos']['TEST']['thesis']['status'], 'RESTORED')
        self.assertEqual([r[1] for r in a['guard']['flags']['TEST']['events']], ['DEFAULT'])
        self.assertEqual(a['guard']['positions'][0]['status'], 'EXIT REVIEW')
        self.assertEqual(a['council']['TEST']['views'][6]['stance'], 'VETO')
        a = self.report([risk()], [restoration()], price=120)
        h = a['guard']['positions'][0]
        self.assertEqual(a['memos']['TEST']['thesis']['status'], 'RESTORED')
        self.assertEqual(h['status'], 'EXIT REVIEW')
        self.assertIn('Loss budget reached', h['reasons'])
        self.assertFalse(a['guard']['flags']['TEST']['urgent'])

    def test_same_day_corroboration_keeps_linked_filing_and_one_alert(self):
        statement = dict(restoration('2025-05-12'), kind='THESIS_BROKEN',
                         source='https://example.org/break', fact='Contract lost')
        a = self.report([risk()], [statement])
        flag = a['guard']['flags']['TEST']
        self.assertEqual(flag['thesis']['origin'], 'disclosures.csv')
        self.assertEqual(flag['events'], [['2025-05-12', 'THESIS_BROKEN', statement['source']]])
        self.assertEqual({r['source'] for r in a['memos']['TEST']['facts']},
                         {statement['source'], risk()['source']})

    def test_ordering_and_source_requirements(self):
        with self.assertRaises(ValueError):
            self.report([risk()], [restoration('2025-05-12')])
        with self.assertRaises(ValueError):
            self.report([risk(), risk('2025-05-30', 'THESIS_RESTORED')])
        with self.assertRaises(ValueError):
            self.report([risk()], [dict(restoration(), assumption='')])

    def test_fresh_breakout_passes_only_after_documented_restoration(self):
        names = ('TEST', 'PEERA', 'PEERB')
        bars = desk.encode([
            dict(date=str(d), symbol=s, open=100, volume=1000000,
                 close=102 if s == 'TEST' and d == days[-1] else 101)
            for d in days for s in names])
        current = annual(sales_cr=1000, ebit_cr=180, profit_cr=150, cfo_cr=160)
        prior = dict(current, sales_cr=850, period_end='2024-03-31',
                     published_at='2024-05-10T16:30+05:30', first_seen_at='2024-05-11T09:00+05:30')
        facts = desk.encode([dict(r, symbol=s) for r in (prior, current) for s in names])
        for day, action, decision, pending in [
            ('2025-06-03', 'AVOID', 'WAIT IN CASH', []),
            ('2025-06-02', 'RESEARCH', 'RESEARCH', [['ENTER', 'TEST', 9]])]:
            with self.subTest(day=day):
                files = dict(bars=bars, reference=bars, filings=facts, risk_events=desk.encode([risk()]),
                             disclosures=desk.encode([restoration(day)]))
                a, x = launch.make(config(), files)
                self.assertEqual(a['council']['TEST']['action'], action)
                self.assertEqual(a['memos']['TEST']['decision'], decision)
                self.assertEqual(desk.paper(a, x, None)['pending'], pending)
