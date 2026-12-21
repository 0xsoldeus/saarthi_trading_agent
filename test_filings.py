import csv
import io
import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import evidence
import filings
import inputs


def annual(**changes):
    row = dict(period_end='2025-03-31', published_at='2025-05-15T18:05:00+05:30',
               first_seen_at='2025-05-15T18:06:00+05:30', revision_id='original',
               source_hash='a' * 64, symbol='TEST', sector='Industrial',
               sales_cr=240, profit_cr=18, cfo_cr=24, capex_cr=8, debt_cr=45,
               equity_cr=95, ebit_cr=33, shares_cr=5, source='Synthetic annual filing')
    return dict(row, **changes)


class Filings(unittest.TestCase):
    def setUp(self):
        self.end = filings.cutoff(date(2025, 5, 16))
        self.restatement = annual(revision_id='correction', profit_cr=-7, source_hash='B' * 64,
                                  published_at='2025-05-16T17:35:00+05:30',
                                  first_seen_at='2025-05-16T17:46:00+05:30')

    def test_late_filing_and_restatement(self):
        original = annual()
        history = [original, self.restatement]
        self.assertEqual(filings.select(history, filings.cutoff('2025-05-15')), [])
        frozen = filings.select([original], self.end)
        self.assertEqual(filings.select(history, self.end), frozen)
        self.assertEqual(frozen[0]['profit_cr'], 18)
        revised, = filings.select(history, filings.cutoff('2025-05-19'))
        self.assertEqual(revised['profit_cr'], -7)
        self.assertEqual(revised['revision_id'], 'correction')
        self.assertEqual(revised['source_hash'], 'b' * 64)
        self.assertEqual(revised['date'], original['period_end'])
        self.assertEqual(revised['available_at'], self.restatement['first_seen_at'])
        self.assertNotIn('date', original)
        self.assertEqual(filings.select(reversed(history), self.end), frozen)

    def test_exact_cutoff_in_other_zone(self):
        self.assertEqual(self.end.isoformat(), '2025-05-16T17:45:00+05:30')
        data = annual(published_at='2025-05-16T12:15:00Z', first_seen_at='2025-05-16T12:15:00Z')
        fact, = filings.select([data], self.end.astimezone(timezone.utc))
        self.assertEqual(fact['published_at'], self.end.isoformat())
        data['first_seen_at'] = '2025-05-16T12:15:00.000001Z'
        self.assertFalse(filings.select([data], self.end))
        with self.assertRaises(ValueError):
            filings.select([data], datetime(2025, 5, 16, 17, 45))

    def test_publication_assumption_is_explicit(self):
        missing = annual(first_seen_at='')
        with self.assertRaisesRegex(ValueError, 'first_seen_at'):
            filings.select([missing], self.end)
        fact, = filings.select([missing, self.restatement], self.end, 'publication')
        self.assertEqual(fact['availability_mode'], 'publication')
        self.assertEqual(fact['available_at'], fact['published_at'])
        self.assertIsNone(fact['first_seen_at'])
        self.assertEqual(fact['revision_id'], 'original')
        with self.assertRaises(ValueError):
            filings.select([missing], self.end, 'fallback')

    def test_order_by_period_and_publication_not_arrival(self):
        rows = [annual(symbol='ZZ'), annual(first_seen_at='2025-05-17T09:00:00+05:30'),
                self.restatement, annual(period_end='2024-03-31')]
        facts = filings.select(rows, filings.cutoff('2025-05-19'))
        self.assertEqual([(f['symbol'], f['date']) for f in facts],
                         [('TEST', '2024-03-31'), ('TEST', '2025-03-31'), ('ZZ', '2025-03-31')])
        self.assertEqual(facts[1]['revision_id'], 'correction')

    def test_conflict_only_after_both_rows_available(self):
        duplicate = dict(self.restatement, revision_id='original')
        self.assertEqual(len(filings.select([annual(), duplicate], self.end)), 1)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            filings.select([annual(), duplicate], filings.cutoff('2025-05-19'))
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            filings.select([annual(), annual(revision_id='different',
                                             published_at='2025-05-15T12:35Z')], self.end)

    def test_invalid_fields(self):
        for bad in (dict(published_at='2025-05-15T17:30'), dict(period_end='2025-06-30'),
                    dict(first_seen_at='2025-05-15T17:00:00+05:30'), dict(source_hash='x' * 64),
                    dict(revision_id=' '), dict(symbol='a'), dict(source=''), dict(capex_cr=-1),
                    dict(shares_cr=0), dict(debt_cr='nan'), dict(working_capital_cr='-inf'),
                    dict(gnpa_pct=-1), dict(deposit_funding_pct=101), dict(cash_cr=-1),
                    dict(maintenance_capex_cr=8.02), dict(maintenance_capex_cr=5, expansion_capex_cr=1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                filings.select([annual(**bad)], self.end)

    def test_sector_fields_from_csv(self):
        text = io.StringIO()
        writer = csv.DictWriter(text, fieldnames=filings.HEADER.split(','))
        writer.writeheader()
        writer.writerow(annual(working_capital_cr=-3, maintenance_capex_cr=3, expansion_capex_cr=4.99))
        writer.writerow(annual(symbol='ZZ', sector='Bank', gnpa_pct=2.3, nnpa_pct=0.6,
                               nim_pct=3.1, slippages_pct=1, credit_cost_pct=-0.1,
                               capital_adequacy_pct=15, deposit_funding_pct=70))
        text.seek(0)
        industry, bank = filings.select(csv.DictReader(text), self.end)
        self.assertEqual(industry['working_capital_cr'], -3)
        self.assertNotIn('nim_pct', industry)
        self.assertEqual(bank['gnpa_pct'], 2.3)
        self.assertEqual(bank['availability_mode'], 'live')
        self.assertNotIn('cash_cr', bank)


class DesktopFilings(unittest.TestCase):
    def setUp(self):
        import desk
        import launch
        self.desk, self.launch = desk, launch
        self.server = SimpleNamespace()
        store = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(launch, 'STORE', Path(store)))
        self.day = '2025-05-16'
        days = evidence.sessions(date(2025, 1, 1), date.fromisoformat(self.day))
        panel = desk.encode([dict(date=d, symbol='TEST', open=100, close=101, volume=1000000)
                             for d in days])
        self.files = dict(bars=panel, reference=panel.replace(',101,', ',101.01,'))
        self.config = dict(launch.DEFAULT, op='run', end=self.day, mode='upload', files=self.files)

    def upload(self, *rows, mode='live'):
        self.files['filings'] = self.desk.encode(rows)
        request = dict(self.config, filing_mode=mode)
        return self.launch.action(self.server, request)['a']

    def test_cutoff_shared_by_accounts_contracts_and_committee(self):
        award = dict(case_id='ORDER', symbol='TEST', stage='AWARD',
                     available_at=self.day + 'T17:45:00+05:30', crore=100,
                     url='https://example.org/award')
        self.files['contracts'] = self.desk.encode([
            award, dict(award, stage='FILING', available_at=self.day + 'T18:05:00+05:30',
                        url='https://example.org/filing')])
        baseline = self.upload(annual())
        correction = annual(revision_id='revision', source_hash='b' * 64, cfo_cr=-50,
                            published_at=self.day + 'T17:30:00+05:30',
                            first_seen_at=self.day + 'T17:46:00+05:30')
        report = self.upload(annual(), correction)
        self.assertEqual(report['cutoff'], self.day + 'T17:45:00+05:30')
        self.assertEqual(report['cases'][0]['status'], 'UNCONFIRMED')
        self.assertEqual(report['revisions'][0]['revision_id'], 'original')
        self.assertEqual(report['facts']['TEST']['cfo'], 24)
        for key in ('revisions', 'watch', 'council', 'memos'):
            self.assertEqual(report[key], baseline[key])
        correction['first_seen_at'] = report['cutoff']
        revised = self.upload(annual(), correction)
        self.assertEqual(revised['council']['TEST']['views'][2]['stance'], 'VETO')
        self.assertEqual(revised['revisions'][0]['source_hash'], 'b' * 64)

    def test_publication_mode_persists_and_blocks_paper(self):
        with self.assertRaisesRegex(ValueError, 'first_seen_at'):
            self.upload(annual(first_seen_at=''))
        report = self.upload(annual(first_seen_at=''), mode='publication')
        self.assertEqual(report['filing_note'], filings.MODES['publication'])
        self.assertEqual(report['revisions'][0]['availability_mode'], 'publication')
        saved = self.launch.action(self.server, dict(op='initial'))['a']
        self.assertEqual(saved['id'], report['id'])
        self.assertFalse(report['quality'])
        with self.assertRaisesRegex(ValueError, 'Paper journal'):
            self.desk.paper(*self.server.current, None)

    def test_early_run_and_staleness_follow_separate_clocks(self):
        old = annual(period_end='2023-03-31', published_at=self.day + 'T17:10:00+05:30',
                     first_seen_at=self.day + 'T17:30:00+05:30')
        report = self.upload(old)
        self.assertTrue(report['facts']['TEST']['stale'])
        early = datetime.fromisoformat(self.day + 'T17:15:00+05:30')
        before, _ = self.launch.make(dict(self.config, run_at=early), self.files)
        self.assertFalse(before['revisions'])
        self.assertFalse(before['facts'])
        self.assertNotEqual(before['id'], report['id'])

    def test_legacy_and_revisions_cannot_be_mixed(self):
        row = dict(annual(), date=self.day)
        header = self.desk.FIELDS['fundamentals'].split(',')
        self.files['fundamentals'] = self.desk.encode([{key: row[key] for key in header}])
        with self.assertRaisesRegex(ValueError, 'fundamentals.csv'):
            self.upload(annual())

    def test_rss_timestamp_across_desktop_daily_and_cloud(self):
        import daily
        from cloud import worker

        spec = dict(url='https://example.org/rss', keyword='order', symbol='TEST')
        items = [('early', '17:00:00 +0530'), ('boundary', '12:15:00 GMT'),
                 ('late', '12:15:01 GMT'), ('next day', '19:00:00 GMT')]
        xml = '<rss><channel>' + ''.join(
            f'<item><title>Order {name}</title><pubDate>Fri, 16 May 2025 {time}</pubDate></item>'
            for name, time in items) + '</channel></rss>'
        self.enterContext(patch('inputs.request', return_value=xml.encode()))
        day = date.fromisoformat(self.day)
        legacy = inputs.feed(spec, day, {})
        self.assertEqual([r['title'] for r in legacy], ['Order early', 'Order boundary', 'Order late'])
        with self.assertRaisesRegex(ValueError, 'timezone'):
            inputs.feed(spec, day, {}, cutoff=datetime(2025, 5, 16, 17, 15))

        root = self.launch.STORE / 'app'
        data = root / 'data'
        data.mkdir(parents=True)
        (root / 'desk.html').write_text('const SNAP=null;', encoding='utf8')
        (data / 'feeds.json').write_text(json.dumps([spec]), encoding='utf8')
        for name, content in self.files.items():
            (data / (name + '.csv')).write_text(content, encoding='utf8')
        self.enterContext(patch.object(self.launch, 'ROOT', root))
        clock = self.enterContext(patch.object(self.launch, 'datetime'))
        cloud = dict(source='files', feeds=True, feed_hosts=['example.org'])
        for time, expected in [('17:15', ['Order early']), ('18:05', ['Order early', 'Order boundary'])]:
            with self.subTest(time=time):
                stamp = datetime.fromisoformat(self.day + 'T' + time + ':00+05:30')
                clock.now.return_value = stamp
                request = dict(self.config, mode='folder', feeds=True)
                report = self.launch.action(self.server, request)['a']
                self.assertEqual(report['cutoff'], min(stamp, filings.cutoff(day)).isoformat())
                self.assertCountEqual([e[3] for e in report['events']], expected)
                stem = daily.daily(stamp, feeds=True)
                path = self.launch.STORE / 'briefings' / (stem + '.json')
                scheduled = json.loads(path.read_text('utf8'))
                self.assertCountEqual([e[3] for e in scheduled['events']], expected)
                files = worker.read_files(cloud, day, data, run_at=stamp)
                rows = csv.DictReader(io.StringIO(files['events']))
                self.assertCountEqual([r['title'] for r in rows], expected)
