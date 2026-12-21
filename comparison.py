"""Prospective paired tests of the original screen and the additional entry filter.

Each decision reserves the same independent cash slot in both arms.
Outcomes are forward price observations using assumed opening liquidity.
"""
from copy import deepcopy
from math import isfinite

from engine import check

VERSION = 1
HORIZONS = (10, 252, 756)


def _arm():
    return dict(entries=0, entry_value=0, costs=0, net=0, exposure_pct=None, return_pct=None)


def _row(sessions):
    return dict(sessions=sessions, pending=0, skipped=0, skips={}, n=0, unfilled=0,
                reserved=0, screen=_arm(), committee=_arm(),
                vetoes=0, losses_avoided=0, gains_forgone=0, waits=0, wait_net=0)


def _freeze(a, symbol):
    c = a['council'][symbol]
    cfg = a['config']
    slot = cfg['capital'] * .01
    close = a['prices'][symbol][-1]
    requested = int(slot / (close * (1 + cfg['bps'] / 10000)))
    return dict(symbol=symbol, date=a['asof'], report=a['id'], close=close,
                action=c['action'], veto=c['veto'], version=c['version'],
                window=cfg['window'], slot=slot, bps=cfg['bps'], requested=requested,
                elapsed=0, last_close=close)


def _advance(a, case, index, last, sessions):
    """Bridge consecutive checked reports, including rolling price histories.

    A gap between reports can be covered by intervening checked bars. Never
    infer elapsed trading sessions from a count of calendar days or reports.
    """
    s = case['symbol']
    prices, opens = a['prices'].get(s), a['opens'].get(s)
    days = a['days']
    if not prices or not opens or len(prices) != len(days) or len(opens) != len(days):
        return 'missing prices'
    if last not in index:
        return 'missing overlap'
    i = index[last]
    if prices[i] != case['last_close']:
        return 'revised prior close'

    # Recheck frozen observations for as long as the rolling file includes them.
    start = i - case['elapsed']
    if case['date'] >= days[0] or start >= 0:
        if index.get(case['date']) != start:
            return 'revised calendar'
        if prices[start] != case['close']:
            return 'revised decision close'
    if case['elapsed'] == 0:
        case.update(entry_date=days[i+1], entry=opens[i+1])
    elif case['entry_date'] >= days[0] or start+1 >= 0:
        if index.get(case['entry_date']) != start + 1:
            return 'revised calendar'
        if opens[start+1] != case['entry']:
            return 'revised opening price'

    end = min(start + sessions, len(days) - 1)
    if not all(x is not None and isfinite(x) and x > 0 for x in (case['entry'], prices[end])):
        return 'missing prices'
    case.update(elapsed=end-start, last_close=prices[end], end=days[end])
    return None


def _settle(row, case):
    fee = case['bps'] / 10000
    entry, mark, slot = case['entry'], case['last_close'], case['slot']
    q = case['requested']
    if q * entry * (1 + fee) > slot:
        q = 0
    costs = round(q * (entry + mark) * fee, 2)
    net = round(q * (mark - entry) - costs, 2)
    allowed = case['action'] == 'RESEARCH' and not case['veto']

    row['n'] += 1
    row['reserved'] += slot
    row['unfilled'] += int(not q)
    for arm in ('screen', 'committee'):
        if arm == 'committee' and not allowed:
            continue
        totals = row[arm]
        totals['entries'] += int(q > 0)
        totals['entry_value'] = round(totals['entry_value'] + q * entry, 2)
        totals['costs'] = round(totals['costs'] + costs, 2)
        totals['net'] = round(totals['net'] + net, 2)
    if case['veto']:
        row['vetoes'] += 1
        row['losses_avoided'] = round(row['losses_avoided'] + max(-net, 0), 2)
        row['gains_forgone'] = round(row['gains_forgone'] + max(net, 0), 2)
    elif not allowed:
        row['waits'] += 1
        row['wait_net'] = round(row['wait_net'] + net, 2)
    return dict(case, sessions=row['sessions'], quantity=q, exit=mark,
                costs=costs, net=net, committee_net=net if allowed else 0)


def track(a, previous=None):
    """Attach a JSON-safe comparison to a checked scheduled report.

    Pass the prior report's comparison, including today's first checked snapshot
    on a rerun. Do not edit that report or replace a same-day decision.
    """
    if a['demo'] or a['quality'] or a.get('filing_mode') == 'publication':
        return
    check(not previous or previous['version'] == VERSION, 'Incompatible comparison history')
    state = deepcopy(previous) if previous else dict(
        version=VERSION, rows=[_row(n) for n in HORIZONS], pending={}, recent=[])
    last = state.get('asof')
    check(not last or last <= a['asof'], 'Future comparison history')
    if last == a['asof']:
        a['comparison'] = state
        return

    days = a['days']
    check(days and days[-1] == a['asof'] and days == sorted(set(days)), 'Invalid comparison sessions')
    index = {day: i for i, day in enumerate(days)}
    eligible = sorted(s for s, (status, _) in a['original_screen'].items()
                      if status == 'REVIEW' and not a['blocked'] and not a['council'][s]['held'])
    completed = []
    for row in state['rows']:
        horizon = row['sessions']
        pending = state['pending'].setdefault(str(horizon), {})
        for s, case in list(pending.items()):
            issue = _advance(a, case, index, last, horizon)
            if issue:
                row['skipped'] += 1
                row['skips'][issue] = row['skips'].get(issue, 0) + 1
            elif case['elapsed'] == horizon:
                completed.append(_settle(row, case))
            else:
                continue
            del pending[s]
        for s in eligible:
            if s not in pending:
                pending[s] = _freeze(a, s)
        row['pending'] = len(pending)
        if row['reserved']:
            for arm in (row['screen'], row['committee']):
                arm['exposure_pct'] = round(100 * arm['entry_value'] / row['reserved'], 4)
                arm['return_pct'] = round(100 * arm['net'] / row['reserved'], 4)

    state['recent'] = sorted(state['recent'] + completed, key=lambda c: c['end'])[-100:]
    state.update(asof=a['asof'], report=a['id'])
    a['comparison'] = state
