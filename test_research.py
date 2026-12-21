"""End-to-end checks of the same data through accounts, reviews and memos."""
from types import SimpleNamespace
from unittest import TestCase

import desk
import guard
import launch
import memo
from test_desk import config
from test_filings import annual
from test_guard import doc, trade


class Research(TestCase):
    def report(self, statements, **files):
        cfg = config()
        return launch.make(cfg, dict(cfg['files'], filings=desk.encode(statements), **files))

    def test_bank_bypasses_industrial_veto(self):
        current = annual(sector='Private Sector Banks', debt_cr=1500, cfo_cr=-50,
                         nim_pct=3.5, gnpa_pct=4, nnpa_pct=1, credit_cost_pct=1,
                         slippages_pct=1, capital_adequacy_pct=16, deposit_funding_pct=68)
        prior = dict(current, period_end='2024-03-31', published_at='2024-05-10T16:30+05:30',
                     first_seen_at='2024-05-11T09:30+05:30')
        a, x = self.report([current, prior])
        guard.bind(a, x, doc(trade()))
        self.assertEqual(a['guard']['positions'][0]['status'], 'MONITOR')
        self.assertEqual(a['council']['TEST']['views'][2]['stance'], 'MIXED')
        self.assertIsNone(a['facts']['TEST']['de'])
        self.assertFalse(a['memos']['TEST']['scenarios'])
        self.assertIn('NIM %', a['memos']['TEST']['quality'][0])
        for k in memo.BANK_METRICS:
            v = current[k]
            worsening = v-1 if k in ('nim_pct','capital_adequacy_pct','deposit_funding_pct') else v+1
            self.assertEqual(desk.financial_review(dict(current, **{k:worsening}), prior)[0], 'CAUTION')
        for changes, expected in [(dict(gnpa_pct=''), 'ABSTAIN'), (dict(equity_cr=0),'VETO'),
                                  (dict(sector='NBFC'), 'ABSTAIN'), (dict(sector='Industrial'),'VETO')]:
            with self.subTest(changes=changes):
                a, _ = self.report([dict(current, **changes), prior])
                self.assertEqual(a['council']['TEST']['views'][2]['stance'], expected)

    def test_reconstruct_revision_before_purchase_using_ingestion_clock(self):
        correction = annual(published_at='2025-05-19T16:00+05:30', first_seen_at='2025-05-19T18:00+05:30',
                            revision_id='corrected', source_hash='b'*64, cfo_cr=-42)
        a, x = self.report([correction, annual()],
            trades='date,symbol,side,quantity,price,charges\n2025-05-20,TEST,BUY,10,100,0\n')
        baseline = a['memos']['TEST']['baseline']
        self.assertEqual(baseline['asof'], '2025-05-19')
        self.assertEqual(baseline['prior']['measures']['Operating cash cr'], 24)
        self.assertEqual(baseline['current']['measures']['Operating cash cr'], -42)
        self.assertEqual(baseline['prior']['revision'], 'original')
        self.assertEqual(baseline['current']['revision'], 'corrected')
        guard.bind(a, x, doc(trade(date='2025-05-01')))
        self.assertIsNone(a['memos']['TEST']['baseline'])

    def test_documented_thesis_survives_review_window_until_restored(self):
        broken = dict(symbol='TEST', available='2025-04-30', kind='THESIS_BROKEN',
                      fact='Contract ended', assumption='Renewal', source='https://example.org/end')
        restored = dict(broken, available='2025-06-02', kind='THESIS_RESTORED', fact='New contract')
        for rows, expected in [([broken],True), ([broken,restored],False)]:
            a, x = self.report([annual()], disclosures=desk.encode(rows))
            guard.bind(a, x, doc(trade()))
            self.assertEqual(a['guard']['positions'][0]['status']=='EXIT REVIEW', expected)
            self.assertEqual(a['council']['TEST']['views'][6]['stance']=='VETO', expected)
            self.assertEqual('Thesis break' in a['memos']['TEST']['counterargument'], expected)

    def test_missing_quote_does_not_hide_material_event(self):
        a, x = self.report([annual()], risk_events='available,symbol,kind,source\n2025-05-30,OTHER,DEFAULT,Filing\n')
        guard.bind(a, x, doc(trade(symbol='OTHER',review='2025-06-01')))
        h = a['guard']['positions'][0]
        self.assertEqual(h['status'],'NO PRICE')
        self.assertIn('Thesis review due',h['reasons'])
        self.assertIn('DEFAULT',' '.join(h['reasons']))
        self.assertIsNone(a['riskbook']['value'])

    def test_replay_is_independent(self):
        server = SimpleNamespace(current='original')
        scenario = launch.action(server, dict(op='replay'))
        result = launch.action(server, dict(op='replay', scenario=scenario))
        self.assertEqual(result['warning']['net_loss'],6074.58)
        self.assertEqual(server.current,'original')
        with self.assertRaisesRegex(ValueError, '60 sessions'):
            launch.action(server,dict(op='replay',scenario={'sessions': [{}]*61}))
