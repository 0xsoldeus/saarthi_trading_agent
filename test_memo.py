import json
from unittest import TestCase

import memo


def account(year=2025, **kwargs):
    return dict(dict(date=f'{year}-03-31', symbol='ACME', sector='Industrial',
                     sales_cr=1000, profit_cr=75, cfo_cr=90, capex_cr=35, debt_cr=50,
                     equity_cr=400, ebit_cr=100, shares_cr=10, cash_cr=20,
                     source='https://example.org/annual'), **kwargs)


def evidence(kind='PLEDGE', day='2025-05-12'):
    return dict(available=day, symbol='ACME', kind=kind,
                fact='Disclosed change', assumption='Customer renews',
                source='https://example.org/disclosure')


def forecasts():
    return [dict(available='2025-05-10', symbol='ACME', case=k, growth=0, margin=m,
                 wacc=10, terminal=0, reinvest=0, tax=25)
            for k, m in zip(memo.CASES, (8, 10, 12))]


def report(price=72, stale=False, action='RESEARCH', **inputs):
    x = dict(annual=[account()], disclosures=[], valuation=forecasts(),
             purchases={'ACME': '2025-05-01'})
    x.update(inputs)
    a = dict(asof='2025-06-02', prices={'ACME': [price]}, facts={'ACME': dict(stale=stale)},
             guard=dict(positions=[dict(symbol='ACME', cost=80)]),
             council={'ACME': dict(action='MONITOR', fresh_action=action, views=[])})
    return memo.build(a, x)['ACME']


class Memo(TestCase):
    def test_perpetuity_and_one_factor_solves(self):
        # Constant ₹75 crore FCFF / 10% = ₹750 cr EV, less ₹30 cr net debt.
        m = report()
        self.assertEqual([v['value'] for v in m['scenarios']], [57, 72, 87])
        self.assertEqual(m['implied_margin'], 10)
        self.assertEqual(m['implied_growth'], 0)
        self.assertEqual(m['decision'], 'WAIT IN CASH')
        self.assertEqual(report(71)['decision'], 'RESEARCH')
        self.assertEqual(report(71, action='WAIT')['decision'], 'WAIT IN CASH')
        self.assertEqual(report(87)['implied_margin'], 12)
        self.assertIsNone(report(1e8)['implied_growth'])
        self.assertIsNone(report(1e8)['implied_margin'])
        swings = [s['swing'] for s in m['sensitivity']]
        self.assertEqual(swings, sorted(swings, reverse=True))
        self.assertEqual(set(s['driver'] for s in m['sensitivity']), set(memo.DRIVERS))
        json.dumps(m, allow_nan=False)

    def test_dated_assumptions_and_bounds(self):
        rows = forecasts()
        self.assertEqual(report(valuation=rows + [dict(rows[0], available='2025-06-03', margin=90)]),
                         report(valuation=rows))
        for invalid in (rows[1:], rows + rows, [dict(rows[0], margin=13), *rows[1:]],
                        [dict(rows[0], terminal=10), *rows[1:]],
                        [dict(rows[0], growth='nan'), *rows[1:]]):
            with self.assertRaises(ValueError):
                report(valuation=invalid)

    def test_history_and_missing_fields(self):
        rows = [account(y) for y in range(2019, 2025)] + [
            account(shares_cr=11, working_capital_cr=100, maintenance_capex_cr=10,
                    expansion_capex_cr=25, ebit_cr=110, equity_cr=450)]
        m = report(annual=rows[::-1], valuation=[])
        self.assertEqual(len(m['quality']), 5)
        last = m['quality'][-1]
        self.assertEqual((last['Share Δ %'], last['EBIT %'], last['ΔEBIT/Δcapital %']), (10, 11, 20))
        self.assertEqual((last['WC days'], last['CFO/profit %']), (36.5, 120))
        self.assertEqual((last['Maintenance cr'], last['Expansion cr']), (10, 25))
        self.assertIsNone(m['quality'][0]['Maintenance cr'])
        self.assertIn('5 statements', m['interpretation'])
        self.assertIn('Illustrative', m['model'])
        gap = report(annual=[account(2022), account(2023), account()])
        self.assertIsNone(gap['quality'][-1]['Share Δ %'])
        self.assertIn('consecutive', gap['interpretation'])
        for m in (report(annual=[]), report(stale=True), report(annual=[account(ebit_cr=-2)], valuation=[])):
            self.assertEqual(m['scenarios'], [])
            self.assertEqual(m['decision'], 'WAIT IN CASH')

    def test_banks_are_separate(self):
        m = report(annual=[account(sector='Private sector banks', nim_pct=3.1,
                                   gnpa_pct=2, deposit_funding_pct=67, cfo_cr=-240)])
        last = m['quality'][0]
        self.assertEqual((last['NIM %'], last['Gross NPA %'], last['Deposit funding %']), (3.1, 2, 67))
        self.assertNotIn('CFO/profit %', last)
        self.assertEqual(m['scenarios'], [])
        self.assertFalse(memo.is_bank('Non-Banking Financial Company'))
        self.assertTrue(memo.is_financial('NBFC'))
        self.assertEqual(report(annual=[account(sector='Insurance')])['scenarios'], [])

    def test_price_drop_and_thesis_are_separate(self):
        alternative = dict(evidence('ALTERNATIVE'), fact='Term deposit posted at 6%',
                           assumption='Same holding period')
        news = [evidence('PLEDGE', '2025-04-30'), alternative, evidence('RELATED_PARTY')]
        m = report(68, disclosures=news)
        changes = ' '.join(m['changes'])
        self.assertIn('-15.00%', changes)
        self.assertIn('Opportunity cost · 2025-05-12 · Term deposit posted at 6%', changes)
        self.assertIn('Same holding period', changes)
        self.assertIn('No explicit thesis break recorded', changes)
        self.assertIn('RELATED_PARTY', changes)
        self.assertNotIn('PLEDGE', changes)
        self.assertEqual(m['decision'], 'RESEARCH')
        news += [evidence('THESIS_BROKEN', '2025-05-11'), evidence('THESIS_RESTORED', '2025-06-03')]
        m = report(68, disclosures=news)
        self.assertEqual(m['decision'], 'WAIT IN CASH')
        self.assertIn('Customer renews', m['counterargument'])
        self.assertIn('2025-05-11', m['catalyst'])
        self.assertNotIn('2025-06-03', json.dumps(m))
        news.append(evidence('THESIS_RESTORED', '2025-05-15'))
        self.assertEqual(report(68, disclosures=news)['decision'], 'RESEARCH')

    def test_provenance_and_ambiguity(self):
        with self.assertRaises(ValueError):
            report(disclosures=[dict(evidence(), source='javascript:alert(1)')])
        with self.assertRaises(ValueError):
            report(disclosures=[evidence('THESIS_BROKEN'), evidence('THESIS_RESTORED')])
        with self.assertRaises(ValueError):
            report(disclosures=[dict(evidence('THESIS_BROKEN'), assumption='')])

    def test_contract_veto_and_memo_have_separate_roles(self):
        import launch
        a, x = launch.make(launch.DEFAULT, {})
        grove = a['memos']['GROVE']
        self.assertIn('Unresolved contract', grove['counterargument'])
        self.assertIn('award and issuer filing', grove['catalyst'])
        self.assertEqual(a['memos']['HELIO']['decision'], 'WAIT IN CASH')
        a['council']['ARUNA'].update(fresh_action='RESEARCH', action='MONITOR')
        a['prices']['ARUNA'][-1] = 1
        before = json.dumps(a)
        self.assertEqual(memo.build(a, x)['ARUNA']['decision'], 'RESEARCH')
        self.assertEqual(json.dumps(a), before)

    def test_expired_risk_remains_in_history_without_driving_verdict(self):
        event = dict(available='2025-05-02',symbol='ACME',kind='THESIS_BROKEN',source='Filing')
        m = report(71, risk_events=[event])
        self.assertTrue(m['facts'][0]['expired'])
        self.assertEqual(m['decision'], 'RESEARCH')
        self.assertNotIn('THESIS_BROKEN', m['catalyst'])
        active = dict(event,available='2025-05-03')
        self.assertEqual(report(71,risk_events=[active])['decision'],'WAIT IN CASH')

    def test_earlier_award_does_not_inherit_later_cancellation(self):
        docs = [dict(symbol='ACME',stage=kind,available_at=day+'T12:00:00+05:30',
                     crore=500,url='https://example.org/'+kind)
                for day,kind in [('2025-04-01','AWARD'),('2025-05-01','CANCELLED')]]
        case = dict(symbol='ACME',case='A-1',documents=docs,status='CANCELLED')
        facts = memo._evidence(dict(asof='2025-06-02',prices={'ACME':[]},cases=[case]),{})['ACME']
        self.assertEqual(facts[0]['kind'],'AWARD')
        self.assertNotIn('CANCELLED',facts[0]['fact'])
        self.assertEqual(facts[1]['kind'],'CANCELLED')
