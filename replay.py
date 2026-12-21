"""One-equity decision replay, entirely local. No trading or data connections."""
import argparse
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
from statistics import mean

import council
import filings
import guard
from engine import check, scan, symbol


def money(x):
    return Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def number(x):
    check(type(x) in (int, float), 'Use plain JSON numbers')
    v = Decimal(str(x))
    check(v.is_finite() and 0 <= v <= 10**12, 'Invalid number')
    return v


def amount(x):
    v = number(x)
    check(v == money(v), 'Expected nonnegative rupees in paise')
    return v


def count(x):
    check(type(x) is int and 0 <= x <= 10**10, 'Expected a nonnegative whole count')
    return x


def bar(row):
    o, c, v = amount(row['open']), amount(row['close']), count(row['volume'])
    check(min(o, c, v) > 0 and max(o, c) < 10**10, 'Expected a positive raw open, close and volume')
    return float(o), float(c), v


def charges(schedule, day, side, gross):
    effective = max((d for d in schedule if d <= day), default=None)
    check(effective, 'Missing cost schedule on execution date')
    rates = schedule[effective][side]

    def charge(base, key):
        bps = number(rates[key + '_bps'])
        check(bps <= 10000, 'Invalid charge rate')
        return money(base * bps / 10000)

    fees = {k: charge(gross, k) for k in ('brokerage', 'exchange', 'stt', 'stamp')}
    fees['gst'] = charge(fees['brokerage'] + fees['exchange'], 'gst')
    fees['depository'] = amount(rates['depository_inr'])
    return fees


class Account:
    """One long lot. No pyramiding. An outstanding exit persists across failed opens."""
    def __init__(self, spec):
        self.cash = amount(spec['cash'])
        self.q = count(spec['shares'])
        self.gross = self.basis = self.q * amount(spec['average_cost'])
        self.budget = amount(spec['budget'])
        self.size = count(spec['entry_shares'])
        self.fraction = number(spec['participation_pct']) / 100
        check(self.budget and 0 < self.size <= 10**9 and 0 < self.fraction <= 1, 'Invalid budget, size or participation')
        check(not self.q or (self.basis and spec['average_cost'] < 10**10), 'Invalid opening cost')
        self.opened = spec['history'][-1]['date'] if self.q and spec['history'] else None
        self.schedule = {guard.dt(r['effective']): r for r in spec['costs']}
        check(len(self.schedule) == len(spec['costs']), 'Duplicate charge effective date')
        check(self.schedule, 'Supply a charge schedule')
        for day in self.schedule:
            for side in ('BUY', 'SELL'):
                charges(self.schedule, day, side, Decimal(10000))
        self.pending = self.warning = None

    def open(self, day, status, price, limit, stress):
        if not self.pending:
            return dict(execution='No order', fees=0, realized=None, fill=None)
        side, requested, signal = self.pending
        qty = min(requested, limit)
        reason = ''
        if status in ('RESTRICTED', 'SUSPENDED', 'DELISTED', side + '_BLOCKED'):
            reason = status
        elif stress:
            reason = 'no-fill stress'
        elif not qty:
            reason = 'participation limit'
        if reason:
            qty = 0
        gross = price * qty if qty else Decimal(0)
        costs = charges(self.schedule, day, side, gross) if qty else {}
        fee = sum(costs.values())
        if qty:
            check(fee < gross, 'Costs must be below fill value')
        realized = None
        self.pending = None
        if side == 'BUY' and qty:
            if gross + fee > self.cash:
                qty, costs, fee, reason = 0, {}, 0, 'insufficient cash'
            else:
                self.cash -= gross + fee
                self.q, self.gross, self.basis = qty, gross, gross + fee
                self.opened = str(day)
        if side == 'SELL':
            if qty:
                principal = money(self.gross * qty / self.q)
                allocated = principal + money((self.basis - self.gross) * qty / self.q)
                realized = gross - fee - allocated
                self.cash += gross - fee
                self.q -= qty
                self.gross -= principal
                self.basis -= allocated
                w = self.warning
                if not w['first_fill']:
                    w.update(first_fill=str(day), first_price=float(price))
                w['gross_loss'] += principal - gross
                w['net_loss'] -= realized
                w['budget_pct'] = money(w['gross_loss'] * 100 / self.budget)
                w['complete'] = not self.q
            if self.q and status != 'DELISTED':
                self.pending = (side, self.q, signal)
        state = 'UNFILLED' if not qty else 'FILLED' if qty == requested else 'PARTIAL'
        fill = dict(state=state, side=side, queued_at=signal, requested=requested, filled=qty,
                    participation_cap=limit,
                    price=float(price) if qty else None, reason=reason,
                    charges={k: float(v) for k, v in costs.items()})
        text = f'{state} {side} {qty}/{requested} ' + (f'@ ₹{price}' if qty else reason)
        return dict(execution=text, fill=fill, fees=float(fee),
                    realized=float(realized) if realized is not None else None)

    def queue(self, cutoff, decision, close):
        if self.pending:
            return f'QUEUED SELL {self.q} · retry'
        if self.q and decision == 'EXIT REVIEW':
            self.warning = dict(at=cutoff, price=float(close), first_fill=None, first_price=None,
                                gross_loss=Decimal(0), net_loss=Decimal(0), budget=float(self.budget),
                                budget_pct=Decimal(0), complete=False)
            self.pending = ('SELL', self.q, cutoff)
        elif not self.q and decision == 'RESEARCH':
            self.pending = ('BUY', self.size, cutoff)
        else:
            return ''
        return f'SIGNAL → QUEUED {self.pending[0]} {self.pending[1]}'


def assess(issuer, days, bars, records, peers, account):
    """Use the desk's peer valuation, guard, price screen and twelve reviewers."""
    from desk import value

    day = str(days[-1])
    prices = [c for _, c, _ in bars]
    check(isinstance(peers, dict) and len(peers) <= 200, 'Use up to 200 peer closes')
    peer_book = {symbol(s): [(None, float(amount(p)), None)] for s, p in peers.items()}
    check(issuer not in peers and all(p[0][1] > 0 for p in peer_book.values()), 'Invalid peers')
    book = {issuer: bars, **peer_book}
    facts = value([r for r in records if r['symbol'] in book], days[-1], book)
    a = dict(asof=day, prices={issuer: prices}, facts=facts, holdings={}, cases=[], quality=[],
             demo=False, options=[], blocked=False)
    doc = None
    if account.q:
        # Rebuild today's lot on the current share basis. Only the cash budget can
        # trigger an exit in this long-term example. A 100% trail is disabled.
        doc = dict(version=1, entries=[dict(
            id='lot', symbol=issuer, date=account.opened, side='BUY', quantity=account.q,
            price=float(account.gross / account.q), fees=float(account.basis - account.gross),
            horizon='LONG', budget=float(account.budget), trail=100, review='9999-12-31',
            thesis='Cash generation persists', invalid='Reconcile negative operating cash')])
    x = dict(book={issuer: bars}, days=days)
    a['guard'] = guard.review(a, x, doc)
    h = next(iter(a['guard']['positions']), None)
    verdict = council.evaluate(a, issuer, {}, h)
    objections = scan(bars, len(bars)-1)[0]
    if objections and verdict['action'] == 'RESEARCH':
        verdict['action'] = 'WAIT'
    if verdict['veto']:
        reason = verdict['views'][-1]['reason']
    elif verdict['action'] == 'WAIT' and objections:
        reason = ', '.join(objections)
    else:
        reason = next((v['reason'] for v in verdict['views'] if v['stance'] == 'CAUTION'),
                      'No review trigger' if h else 'Breakout and committee gates passed')
    return verdict['action'], reason, verdict['views']


def _path(spec, mode, stress):
    account = Account(spec)
    issuer, ticker = symbol(spec['issuer']), symbol(spec['ticker'])
    listed = spec.get('listed', True)
    check(type(listed) is bool, 'Expected listed flag')
    history = spec['history']
    days = [guard.dt(r['date']) for r in history]
    bars = [bar(r) for r in history]
    check(days == sorted(set(days)) and (listed or not days), 'Invalid warm-up dates')
    check(not account.q or len(days) >= 50, 'Opening holding needs 50 warm-up sessions')
    previous = days[-1] if days else date.min
    cumulative_split = 1
    splits, rows, warnings = [], [], []
    for r in spec['sessions']:
        check(set(r) <= {'date', 'status', 'open', 'close', 'volume', 'peers', 'rename', 'split', 'dividend'},
              'Unknown session field')
        day = guard.dt(r['date'])
        check(day > previous, 'Use unique chronological sessions')
        previous = day
        cutoff = filings.cutoff(day)
        status = r['status']
        actions = []
        if status == 'LIST':
            check(not listed and not account.q, 'Cannot list an active name or unresolved position')
            listed, status = True, 'OPEN'
            days.clear()
            bars.clear()
            actions.append('LIST')
        elif status == 'DELIST':
            check(listed, 'Already delisted')
            listed, status = False, 'DELISTED'
            actions.append('DELIST')
        check(status in (('OPEN', 'BUY_BLOCKED', 'SELL_BLOCKED', 'RESTRICTED', 'SUSPENDED')
                         if listed else ('DELISTED',)), 'Invalid session or listing status')
        if 'rename' in r:
            check(listed, 'Rename requires a listing')
            ticker = symbol(r['rename'])
            actions.append('RENAME ' + ticker)

        # Entitlements attach to overnight shares. Keep original input bars untouched.
        dividend = amount(r.get('dividend', 0))
        distribution = dividend * account.q
        if dividend:
            check(status not in ('DELISTED', 'SUSPENDED'), 'Dividend needs an observed close')
            actions.append(f'₹{dividend} per prior share')
            account.cash += distribution
        split = count(r.get('split', 1))
        cumulative_split *= split
        check(1 <= cumulative_split <= 10000 and (listed or split == 1), 'Invalid split')
        check(account.q * split <= 10**9 and (not account.pending or account.pending[1]*split <= 10**9),
              'Position exceeds share limit')
        if split != 1:
            splits.append((str(day), split))
            bars = [(o/split, c/split, v*split) for o, c, v in bars]
            account.q *= split
            if account.pending:
                side, q, signal = account.pending
                account.pending = (side, q*split, signal)
            actions.append(f'{split}:1 split')
        limit = int(account.fraction * bars[-1][2]) if bars else 0
        o = c = total_return = None
        if status in ('DELISTED', 'SUSPENDED'):
            check(all(r.get(k) is None for k in ('open', 'close', 'volume')), 'Unpriced session has a bar')
        else:
            raw = bar(r)
            o, c = amount(r['open']), amount(r['close'])
            if bars:
                total_return = round(100*((raw[1] + float(dividend)/split) / bars[-1][1] - 1), 5)
            days.append(day)
            bars.append(raw)
        outcome = account.open(day, status, o, limit, stress)
        records = filings.select(spec['filings'], cutoff, mode)
        # Keep the selected source records exactly as filed in the audit output.
        adjusted = [dict(f) for f in records]
        own = [f for f in adjusted if f['symbol'] == issuer]
        for f in own:
            for when, ratio in splits:
                if f['period_end'] < when:
                    f['shares_cr'] *= ratio
        evidence = ', '.join(f"{f['period_end']} {f['revision_id']}" for f in own) or 'No filing'
        if own:
            evidence += f" · operating cash ₹{own[-1]['cfo_cr']:g} cr"
        if c is None or len(bars) < 50:
            decision, reason, views = 'WAIT', status if c is None else 'Need 50 sessions', []
        else:
            decision, reason, views = assess(issuer, days, bars, adjusted, r.get('peers', {}), account)
        signal = account.queue(cutoff.isoformat(), decision, c)
        if decision == 'EXIT REVIEW' and account.warning['at'] == cutoff.isoformat():
            warnings.append(account.warning)
        nav = None if account.q and c is None else account.cash + account.q*(c or 0)
        rows.append(dict(date=str(day), cutoff=cutoff.isoformat(), symbol=ticker, status=status,
                         action=' · '.join(actions), distribution=float(distribution),
                         evidence=evidence, filings=records, decision=decision, reason=reason,
                         views=views, signal=signal, open=float(o) if o else None,
                         close=float(c) if c else None, return_pct=total_return,
                         mean_50=round(mean(b[1] for b in bars[-50:]), 4) if len(bars)>=50 else None,
                         cash=float(account.cash), shares=account.q, basis=float(account.basis),
                         nav=float(nav) if nav is not None else None, **outcome))
    for w in warnings:
        # A delayed sale can recover above cost. Show the signed result too.
        w['gross_realized'] = float(-w['gross_loss'])
        w['net_realized'] = float(-w['net_loss'])
        for key in ('gross_loss', 'net_loss', 'budget_pct'):
            w[key] = max(0, float(w[key]))
    return rows, warnings


def run(spec, mode='live'):
    """Simulate independently, so the stress path never borrows actual fills or quantities."""
    check(isinstance(spec, dict) and all(isinstance(spec.get(k), list)
          for k in ('history', 'filings', 'costs', 'sessions')), 'Expected a replay scenario')
    check(0 < len(spec['sessions']) <= 100 and len(spec['history']) <= 500 and
          len(spec['filings']) <= 200 and len(spec['costs']) <= 100, 'Oversize or empty replay')
    check(all(isinstance(row, dict) and all(not isinstance(value, str) or len(value)<=1024
              for value in row.values()) for row in spec['filings']), 'Check filing record sizes')
    check(all(set(r) == {'date', 'open', 'close', 'volume'} for r in spec['history']),
          'Warm-up needs date, open, close and volume on one share basis')
    rows, warnings = _path(spec, mode, False)
    stress, _ = _path(spec, mode, True)
    for r, s in zip(rows, stress):
        r.update(stress_nav=s['nav'], stress_shares=s['shares'], stress_cash=s['cash'],
                 stress_execution=s['execution'])
    assumption = (f"{filings.MODES[mode]}. Raw next open capped at {spec['participation_pct']}% "
                  "of prior traded volume. No queue data. Stress assumes no fills. Gross closing NAV.")
    return dict(rows=rows, warnings=warnings, warning=warnings[0] if warnings else None,
                assumption=assumption)


def scenario():
    """A synthetic tape. The issuer ID stays fixed through the ticker change."""
    start = date(2025, 5, 12)
    days = [start - timedelta(days=n) for n in range(70, 0, -1)
            if (start - timedelta(days=n)).weekday() < 5]
    history = [dict(date=str(d), open=470 + i/2, close=470 + i/2, volume=500000)
               for i, d in enumerate(days)]
    sessions = []
    for i, (o, c) in enumerate([(500, 500), (500, 475), (450, 450), (440, 450), (450, 510),
                                (510, 512), (256, 256), (256, 257), (257, 258), (258, 259)]):
        day = start + timedelta(days=i + 2*(i//5))
        sessions.append(dict(date=str(day), status='OPEN', open=o, close=c, volume=500000,
                             peers={'PINE': 700, 'MAPLE': 740}))
    sessions[2]['status'] = 'SELL_BLOCKED'
    sessions[6]['split'] = 2
    sessions[7]['rename'] = 'LUMENX'
    sessions[9]['dividend'] = 1

    def filing(s, year, revision, published, seen, sales, cfo):
        row = dict(symbol=s, sector='Industrial', period_end=f'{year}-03-31', revision_id=revision,
                   published_at=published + ':00+05:30', first_seen_at=seen + ':00+05:30',
                   source='Synthetic accounts', sales_cr=sales, profit_cr=200, cfo_cr=cfo,
                   capex_cr=40, debt_cr=150, equity_cr=600, ebit_cr=250, shares_cr=10)
        row['source_hash'] = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        return row

    records = [
        filing('LUMEN', 2023, 'v1', '2023-05-08T15:30', '2023-05-08T15:35', 1000, 205),
        filing('LUMEN', 2024, 'v1', '2024-05-08T15:30', '2024-05-08T15:35', 1200, 240),
        filing('LUMEN', 2025, 'v1', '2025-05-12T18:05', '2025-05-12T18:10', 1440, 280),
        filing('LUMEN', 2025, 'v2', '2025-05-21T17:30', '2025-05-21T18:05', 1440, -10)]
    for peer in ('PINE', 'MAPLE'):
        records.append(filing(peer, 2025, 'v1', '2025-05-08T15:30', '2025-05-08T15:35', 1000, 200))
    buy = dict(brokerage_bps=2, exchange_bps=1, stt_bps=10, stamp_bps=1.5,
               gst_bps=1800, depository_inr=0)
    sell = dict(buy, stamp_bps=0, depository_inr=15)
    return dict(issuer='LUMEN', ticker='LUMEN', cash=50000, shares=100, average_cost=500,
                entry_shares=100, participation_pct=0.1, budget=2500, history=history,
                sessions=sessions, filings=records, costs=[
                    dict(effective='2025-01-01', BUY=buy, SELL=sell),
                    dict(effective='2025-05-19', BUY=dict(buy, brokerage_bps=1), SELL=sell)])


def example():
    return run(scenario())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path, help='JSON scenario (defaults to synthetic data)')
    parser.add_argument('--mode', choices=filings.MODES, default='live')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--template', action='store_true', help='Print editable sample inputs')
    output.add_argument('--json', action='store_true', help='Print machine-readable evidence and ledger')
    args = parser.parse_args()
    if args.template:
        print(json.dumps(scenario(), indent=2))
        return
    spec = json.loads(args.path.read_text(encoding='utf8')) if args.path else scenario()
    result = run(spec, args.mode)
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
        return
    print('User scenario' if args.path else 'Synthetic Decision Replay')
    print(result['assumption'])
    for row in result['rows']:
        print('{cutoff} {symbol} · {status} {action} · open {open} · close {close}'.format(**row))
        print('  {evidence} · {decision} · {reason}'.format(**row))
        print('  {execution} · fees {fees} · realized {realized} · {signal}'.format(**row))
        print('  Cash {cash} · shares {shares} · NAV {nav} · no-fill NAV {stress_nav}'.format(**row))
    for w in result['warnings']:
        print('Warning {at} @ {price} · first fill {first_fill} @ {first_price} · gross loss '
              '{gross_loss} ({budget_pct}% of budget) · net loss {net_loss} · complete {complete}'.format(**w))


if __name__ == '__main__':
    main()
