import json
import shutil
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch

import comparison
import daily
import desk
import evidence
import launch
from cloud import worker


DAYS = [str(date(2020, 1, 1) + timedelta(days=i)) for i in range(900)]


def report(day=0, actions=None, start=0):
    actions = actions or {'AAA': 'RESEARCH'}
    n = day - start + 1
    return dict(asof=DAYS[day], id=f'report-{day}', days=DAYS[start:day+1],
                demo=False, quality=[], blocked=False,
                config=dict(capital=100000, window=20, bps=20),
                prices={s: [100.] * n for s in actions},
                opens={s: [100.] * n for s in actions},
                original_screen={s: ['REVIEW', 'breakout'] for s in actions},
                council={s: dict(action=act, held=False, veto=act == 'AVOID', version='test')
                         for s, act in actions.items()})


def advance(a, prev=None):
    comparison.track(a, prev)
    return json.loads(json.dumps(a['comparison'], allow_nan=False))


class PairedForwardTest(unittest.TestCase):
    def test_same_cases_including_veto_and_wait(self):
        actions = dict(AAA='RESEARCH', BBB='AVOID', CCC='AVOID', DDD='WAIT')
        original = advance(report(actions=actions))
        # Reversed views and altered parameters at maturity cannot rewrite the entry.
        today = report(10, {s: 'RESEARCH' for s in actions})
        today['config'].update(capital=250000, bps=50)
        for s, price in zip(actions, [110, 90, 120, 105]):
            today['prices'][s][-1] = price
        state = advance(today, original)
        row = state['rows'][0]
        self.assertEqual((row['n'], row['vetoes'], row['waits']), (4, 2, 1))
        self.assertEqual(row['screen']['net'], 210.15)
        self.assertEqual(row['screen']['costs'], 14.85)
        self.assertEqual(row['committee']['net'], 86.22)
        self.assertEqual(row['committee']['costs'], 3.78)
        self.assertEqual(row['screen']['exposure_pct'], 90)
        self.assertEqual(row['committee']['exposure_pct'], 22.5)
        self.assertEqual(row['losses_avoided'], 93.42)
        self.assertEqual(row['gains_forgone'], 176.04)
        self.assertEqual(row['wait_net'], 41.31)
        self.assertEqual({x['bps'] for x in state['recent']}, {20})
        self.assertEqual(original['rows'][0]['n'], 0)
        self.assertEqual(state['pending']['10']['AAA']['bps'], 50)
        self.assertEqual(state['pending']['252']['AAA']['bps'], 20)

    def test_next_open_and_horizon_close_with_gaps_between_reports(self):
        first = advance(report())
        interim = report(9)
        interim['opens']['AAA'][1] = 95
        interim['council']['AAA'].update(action='AVOID', veto=True)
        midway = advance(interim, first)
        self.assertFalse(midway['recent'])
        self.assertEqual(midway['rows'][0]['pending'], 1)
        today = report(13)
        today['opens']['AAA'][1] = 95
        today['prices']['AAA'][10] = 105
        today['prices']['AAA'][-1] = 150
        one = advance(today, midway)['recent'][0]
        self.assertEqual((one['entry_date'], one['end']), (DAYS[1], DAYS[10]))
        self.assertEqual((one['quantity'], one['net'], one['committee_net']), (9, 86.4, 86.4))

    def test_long_windows_on_rolling_history(self):
        prev = advance(report(64))
        for day in range(65, 821):
            a = report(day, start=day-64)
            a['blocked'] = True  # Existing cases must still mature.
            prev = advance(a, prev)
        self.assertEqual([row['n'] for row in prev['rows']], [1, 1, 1])
        self.assertEqual([case['end'] for case in prev['recent']],
                         [DAYS[74], DAYS[316], DAYS[820]])
        self.assertFalse(any(row['skipped'] for row in prev['rows']))
        self.assertEqual(prev['recent'][-1]['net'], -3.6)

    def test_no_fabricated_fills_or_veto_credit(self):
        actions = {'AAA': 'AVOID', 'BBB': 'RESEARCH'}
        a = report(actions=actions)
        a['prices']['BBB'][0] = 2000  # Too expensive even for one share.
        b = report(10, actions)
        b['prices']['BBB'][0] = 2000
        b['opens']['AAA'][1] = 112  # Overnight jump pushes order over slot.
        b['prices']['AAA'][-1] = 50
        row = advance(b, advance(a))['rows'][0]
        self.assertEqual((row['n'], row['unfilled']), (2, 2))
        self.assertEqual(row['screen']['entries'], 0)
        self.assertEqual(row['screen']['costs'], 0)
        self.assertEqual(row['losses_avoided'], 0)
        self.assertEqual(row['screen']['return_pct'], 0)

    def test_missing_and_revised_anchors_skip_both_arms(self):
        prev = advance(report(3), advance(report()))
        for reason in ('missing prices', 'missing overlap', 'revised decision close',
                       'revised opening price', 'revised prior close', 'revised calendar'):
            with self.subTest(reason=reason):
                a = report(10, start=5 if reason == 'missing overlap' else 0)
                if reason == 'missing prices':
                    a['opens'].clear()
                if reason == 'revised decision close':
                    a['prices']['AAA'][0] = 95
                if reason == 'revised opening price':
                    a['opens']['AAA'][1] = 101
                if reason == 'revised prior close':
                    a['prices']['AAA'][3] = 99
                if reason == 'revised calendar':
                    del a['days'][2]
                    del a['prices']['AAA'][2]
                    del a['opens']['AAA'][2]
                row = advance(a, prev)['rows'][0]
                self.assertEqual(row['skips'], {reason: 1})
                self.assertEqual(row['n'], 0)
                self.assertIsNone(row['committee']['return_pct'])

    def test_checked_new_opportunities_only(self):
        for change in [dict(demo=True), dict(quality=['Single price source']),
                       dict(filing_mode='publication')]:
            a = dict(report(), **change)
            comparison.track(a)
            self.assertNotIn('comparison', a)
        a = report(actions=dict(AAA='RESEARCH', BBB='WAIT', CCC='MONITOR'))
        a['original_screen']['BBB'][0] = 'HOLD BACK'
        a['council']['CCC']['held'] = True
        checked = advance(a)
        self.assertEqual(list(checked['pending']['10']), ['AAA'])

    def test_first_checked_run_wins_and_history_is_ordered(self):
        first = advance(report(5))
        second = dict(report(5, {'AAA': 'AVOID'}), id='replacement')
        self.assertEqual(advance(second, first), first)
        with self.assertRaisesRegex(ValueError, 'Future'):
            advance(report(4), first)

    def test_recent_details_bounded_without_losing_totals(self):
        actions = {f'S{i}': 'RESEARCH' for i in range(110)}
        state = advance(report(10, actions), advance(report(actions=actions)))
        self.assertEqual(len(state['recent']), 100)
        self.assertEqual(state['rows'][0]['n'], 110)
        self.assertEqual(state['rows'][0]['screen']['net'], -396)


class ScheduledComparisonTest(unittest.TestCase):
    """Use the real screen, committee, storage and scheduled report readers."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / 'data'
        self.data.mkdir()
        self.start = date(2025, 6, 2)
        self.sessions = evidence.sessions(date(2025, 1, 1), date(2025, 7, 1))
        self.index = self.sessions.index(self.start)
        self.symbols = ['MISSING', 'PASS', 'PEERA', 'PEERB']

    def _inputs(self, offset, complete=True):
        bars = ['date,symbol,open,close,volume']
        for d in self.sessions[:self.index + offset + 1]:
            for s in self.symbols:
                close = 100
                if d == self.start and s in ('MISSING', 'PASS'):
                    close = 101
                elif d == self.sessions[self.index + 10]:
                    close = 90 if s == 'MISSING' else 105
                bars.append(f'{d},{s},100,{close},1200000')
        for name in ('bars', 'reference'):
            (self.data / (name + '.csv')).write_text('\n'.join(bars), encoding='utf8')
        facts = [desk.FIELDS['fundamentals']]
        for s in self.symbols:
            if s != 'MISSING' or complete:
                for year, sales in [(2024, 1000), (2025, 1200)]:
                    facts.append(f'{year}-04-30,{s},Industrial,{sales},100,110,40,90,640,140,10,Annual')
        (self.data / 'fundamentals.csv').write_text('\n'.join(facts), encoding='utf8')
        return datetime.combine(self.sessions[self.index + offset], time(18), desk.IST)

    def _check_outcome(self, first, rerun, final):
        self.assertEqual(first['original_screen']['MISSING'][0], 'REVIEW')
        self.assertEqual(first['council']['MISSING']['action'], 'AVOID')
        self.assertEqual(first['council']['PASS']['action'], 'RESEARCH')
        self.assertEqual(rerun['comparison'], first['comparison'])
        self.assertEqual(rerun['comparison']['report'], first['id'])
        row = final['comparison']['rows'][0]
        self.assertEqual((row['n'], row['vetoes']), (2, 1))
        self.assertEqual(row['screen']['net'], -52.11)
        self.assertEqual(row['committee']['net'], 41.31)
        self.assertEqual(row['losses_avoided'], 93.42)
        self.assertEqual({c['report'] for c in final['comparison']['recent']}, {first['id']})

    def test_daily_checked_rerun_preserves_comparison_across_files(self):
        shutil.copy(launch.ASSETS / 'desk.html', self.root)
        with patch.object(launch, 'ROOT', self.root), patch.object(launch, 'STORE', self.root / 'private'):
            def run(*args, **kwargs):
                stem = daily.daily(self._inputs(*args, **kwargs))
                return launch.load('briefings/' + stem + '.json')
            first = run(0, complete=False)
            rerun = run(0)
            self.assertNotEqual(rerun['id'], first['id'])
            self.assertEqual(rerun['council']['MISSING']['action'], 'RESEARCH')
            self.assertEqual(run(0, complete=False), first)
            self._check_outcome(first, rerun, run(10))

    def test_cloud_duplicate_and_restart_retain_original_outcome(self):
        cfg = dict(launch.DEFAULT, source='files', paper=False)
        def run(*args, **kwargs):
            stamp = self._inputs(*args, **kwargs)
            db = sqlite3.connect(self.root / 'runs.db')
            try:
                store = worker.Store(db)
                result = worker.process(store, cfg, stamp, self.data)
                self.assertEqual(store.verify()[0], 1 if stamp.date() == self.start else 2)
                return result['analysis']
            finally:
                db.close()
        first = run(0, complete=False)
        rerun = run(0)
        self.assertEqual(rerun['id'], first['id'])
        self._check_outcome(first, rerun, run(10))
