"""Dated equity memos. Assumptions and observations stay separate from paper gates."""
import math
import filings
import re
from collections import defaultdict
from datetime import date
from urllib.parse import urlsplit

from engine import check, symbol

HEADERS = {
    'valuation': 'available,symbol,case,growth,margin,wacc,terminal,reinvest,tax',
    'disclosures': 'available,symbol,kind,fact,source,assumption',
}
KINDS = {'PLEDGE', 'RELATED_PARTY', 'AUDITOR_CHANGE', 'THESIS_BROKEN', 'THESIS_RESTORED',
         'CONTRACT_LOSS', 'CUSTOMER_LOSS', 'BACKLOG', 'REVENUE', 'COLLECTED', 'ALTERNATIVE'}
STATES = {'THESIS_BROKEN', 'THESIS_RESTORED'}
CASES = ('Bear', 'Base', 'Bull')
DRIVERS = ('growth', 'margin', 'wacc', 'terminal', 'reinvest', 'tax')
BANK_METRICS = {'nim_pct': 'NIM', 'slippages_pct': 'Slippages', 'gnpa_pct': 'Gross NPA',
                'nnpa_pct': 'Net NPA', 'credit_cost_pct': 'Credit cost',
                'capital_adequacy_pct': 'Capital adequacy', 'deposit_funding_pct': 'Deposit funding'}


def is_bank(sector):
    return bool(re.search(r'\bbank(?:s|ing)?\b', sector, re.I)
                and not re.search(r'\b(?:non[ -]?bank(?:s|ing)?|nbfcs?)\b', sector, re.I))


def is_financial(sector):
    return is_bank(sector) or bool(re.search(
        r'\b(?:financials?|finance|insurance|insurers?|nbfcs?|non[ -]?bank(?:s|ing)?)\b',
        sector, re.I))


def _available(row, end, universe):
    d = row['available']
    check(date.fromisoformat(d).isoformat() == d, 'Use ISO availability dates')
    if d > str(end):
        return False
    check(symbol(row['symbol']) in universe, 'Unknown memo symbol')
    return True


def disclosures(rows, end, universe):
    """The date is the first session when the linked document was usable."""
    result = defaultdict(list)
    changes = set()
    for r in rows:
        if not _available(r, end, universe):
            continue
        s, d, k = r['symbol'], r['available'], r['kind']
        url = r['source'].strip()
        u = urlsplit(url)
        check(u.scheme == 'https' and u.hostname and u.username is None and
              not any(c.isspace() for c in url), 'Link the original HTTPS disclosure')
        check(k in KINDS and r['fact'].strip(), 'Unknown disclosure or empty fact')
        if k in STATES:
            check(r['assumption'].strip(), 'Name the affected thesis assumption')
            check((s, d) not in changes, 'Conflicting thesis changes on the same day')
            changes.add((s, d))
        result[s].append(dict(date=d, kind=k, fact=r['fact'], source=url, assumption=r['assumption']))
    for facts in result.values():
        facts.sort(key=lambda f: (f['date'], f['kind'], f['source']))
    return dict(result)


def broken(facts):
    for fact in reversed(facts):
        if fact['kind'] in STATES and not fact.get('expired'):
            return fact if fact['kind'] == 'THESIS_BROKEN' else None
    return None


def _assumptions(rows, end, universe):
    batches = defaultdict(dict)
    latest = {}
    for row in rows:
        if not _available(row, end, universe):
            continue
        s, d, case = row['symbol'], row['available'], row['case'].title()
        batch = batches[s, d]
        check(case in CASES and case not in batch, 'Expected one Bear, Base and Bull case per date')
        v = {k: float(row[k]) for k in DRIVERS}
        check(-99 <= v['growth'] <= 100 and 0 < v['margin'] <= 100 and
              0 <= v['terminal'] < v['wacc'] <= 100 and 0 <= v['reinvest'] < 100
              and 0 <= v['tax'] < 100, 'Check DCF percentages and terminal growth below WACC')
        batch[case] = v
        latest[s] = max(latest.get(s, ''), d)
    check(all(len(batch) == 3 for batch in batches.values()), 'Incomplete DCF scenario set')
    return {s: (d, [batches[s, d][k] for k in CASES]) for s, d in latest.items()}


def dcf(row, *, growth, margin, wacc, terminal, reinvest, tax):
    """Five years of FCFF and a growing perpetuity. Inputs in percentage points."""
    spread = (wacc - terminal) / 100
    check(spread > 0, 'Terminal growth must be below WACC')
    factor = (1 + growth / 100) / (1 + wacc / 100)
    cash_flow = float(row['sales_cr']) * margin / 100 * (1 - tax / 100) * (1 - reinvest / 100)
    enterprise = cash_flow * (sum(factor ** t for t in range(1, 6)) +
                              factor ** 5 * (1 + terminal / 100) / spread)
    equity = enterprise + float(row.get('cash_cr') or 0) - float(row['debt_cr'])
    per_share = equity / float(row['shares_cr'])
    check(math.isfinite(per_share), 'Invalid DCF result')
    return max(0., per_share)


def _solve(row, base, price, key):
    # With positive sales, margin and an unchanged reinvestment share, both
    # single-input solves are monotone. Never pin an impossible result to a bound.
    lo, hi = (-99., 100.) if key == 'growth' else (0., 100.)

    def value(v):
        return dcf(row, **dict(base, **{key: v}))

    if not value(lo) <= price <= value(hi):
        return None
    for _ in range(55):
        mid = (lo + hi) / 2
        if value(mid) < price:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 2)


def _sensitivity(row, base):
    shocks = []
    # Common step keeps the WACC / terminal spread positive in both directions.
    step = min(1., (base['wacc'] - base['terminal']) / 2)
    for k in DRIVERS:
        lower = max(-99 if k in ('growth', 'terminal') else 0, base[k] - step)
        upper = min(100, base[k] + step)
        low, high = (dcf(row, **dict(base, **{k: v})) for v in (lower, upper))
        shocks.append(dict(driver=k, low=round(low, 2), high=round(high, 2),
                           swing=round(abs(high - low), 2),
                           lower=round(lower, 4), upper=round(upper, 4)))
    return sorted(shocks, key=lambda item: -item['swing'])


def _valuation(history, price, stale, custom):
    result = dict(scenarios=[], sensitivity=[], implied_growth=None, implied_margin=None)
    if not history or stale:
        return dict(result, model='Need current annual accounts for a valuation range.')
    r = history[-1]
    if is_financial(r['sector']):
        return dict(result, model='Financial issuer. Operating FCFF is unsuitable. '
                                  'An equity valuation needs distributable capital and a cost of equity.')
    margin = 100 * float(r['ebit_cr']) / float(r['sales_cr'])
    if custom:
        d, values = custom
        source = f'Assumptions dated {d}.'
    elif 0 < margin <= 100:
        values = [dict(growth=g, margin=m, wacc=w, terminal=t, reinvest=30, tax=25)
                  for g, m, w, t in ((3, max(margin / 2, margin - 2), 14, 3),
                                     (8, margin, 12, 4), (13, min(100, margin + 2), 10, 5))]
        source = 'Illustrative assumptions. Base margin uses the last EBIT margin.'
    else:
        return dict(result, model='Supply explicit positive normalized EBIT margins in valuation.csv.')
    cash = r.get('cash_cr')
    bridge = 'assumed ₹0 cash' if cash is None else f'₹{float(cash):g} cr cash'
    result['model'] = (f'5-year FCFF + perpetuity. {source} Equity adds {bridge} and '
                       f'deducts ₹{float(r["debt_cr"]):g} cr debt. Reverse solves hold other base inputs fixed.')
    amounts = [dcf(r, **v) for v in values]
    check(amounts == sorted(amounts), f'{r["symbol"]} DCF values must be ordered Bear ≤ Base ≤ Bull')
    result['scenarios'] = [dict(case=k, value=round(amount, 2), **{n: round(v, 4) for n, v in params.items()})
                           for k, amount, params in zip(CASES, amounts, values)]
    result['sensitivity'] = _sensitivity(r, values[1])
    for k in ('growth', 'margin'):
        result['implied_' + k] = _solve(r, values[1], price, k)
    return result


def _annual_pair(a, b):
    return 270 <= (date.fromisoformat(b['date']) - date.fromisoformat(a['date'])).days <= 460


def _quality(history):
    """Use closing balances as proxies. A missing observation is distinct from zero."""
    rows = []
    previous = None
    for r in history:
        sales, profit, shares, equity, debt, ebit = (
            float(r[k + '_cr']) for k in ('sales', 'profit', 'shares', 'equity', 'debt', 'ebit'))
        check(sales > 0 and shares > 0, 'Nonpositive annual sales or shares')
        annual = previous and _annual_pair(previous, r)
        metrics = {'Shares cr': shares, 'Share Δ %': 100 * (shares / float(previous['shares_cr']) - 1)
                   if annual else None}
        if is_financial(history[-1]['sector']):
            metrics['ROE %'] = 100 * profit / equity if equity > 0 else None
            if is_bank(history[-1]['sector']):
                for k, label in BANK_METRICS.items():
                    metrics[label + ' %'] = r.get(k)
        else:
            capital = debt + equity
            added = capital - float(previous['debt_cr']) - float(previous['equity_cr']) if annual else 0
            metrics.update({
                'EBIT %': 100 * ebit / sales,
                'ROCE %': 100 * ebit / capital if capital > 0 else None,
                'ΔEBIT/Δcapital %': 100 * (ebit - float(previous['ebit_cr'])) / added if added > 0 else None,
                'Debt cr': debt,
                'CFO/profit %': 100 * float(r['cfo_cr']) / profit if profit > 0 else None,
                'WC days': 365 * float(r['working_capital_cr']) / sales if 'working_capital_cr' in r else None,
                'Capex cr': r['capex_cr'],
                'Maintenance cr': r.get('maintenance_capex_cr'),
                'Expansion cr': r.get('expansion_capex_cr'),
            })
        rows.append(dict(date=r['date'], source=r['source'],
                         **{k: round(float(v), 2) if v is not None else None for k, v in metrics.items()}))
        previous = r
    return rows


def _interpret(quality):
    if len(quality) < 3 or not all(_annual_pair(a, b) for a, b in zip(quality, quality[1:])):
        return 'Need at least three consecutive annual statements to judge durability.'
    metrics = ('ROE %', 'NIM %', 'Net NPA %') if 'ROE %' in quality[-1] else ('EBIT %', 'ROCE %', 'CFO/profit %')
    trends = []
    for k in metrics:
        first, last = quality[0].get(k), quality[-1].get(k)
        if first is not None and last is not None:
            trends.append(f'{k.removesuffix(" %")} {last-first:+.2f} pp')
    if not trends:
        return 'Comparable profitability inputs are missing.'
    return f'Change over {len(quality)} statements · ' + ', '.join(trends) + '. Check the intervening years.'


def _baseline(s, purchase, history, originals, days, mode):
    """Compare like fields at two desk cutoffs. Never backdate a later revision."""
    before = next((d for d in reversed(days) if d < purchase), None)
    if not before or not history:
        return None
    if originals:
        earlier = filings.select(originals, filings.cutoff(before), mode)
    else:
        earlier = [r for r in history if r['date'] <= before]
    if not earlier:
        return None
    prior, latest = earlier[-1], history[-1]
    if prior['sector'] != latest['sector']:
        return None

    def describe(row):
        measures = {'Shares cr': float(row['shares_cr']), 'Profit cr': float(row['profit_cr'])}
        if is_bank(row['sector']):
            measures.update({label + ' %': row.get(k) for k, label in BANK_METRICS.items()})
        elif not is_financial(row['sector']):
            measures.update({'Sales cr': float(row['sales_cr']),
                             'EBIT %': 100 * float(row['ebit_cr']) / float(row['sales_cr']),
                             'Operating cash cr': float(row['cfo_cr']), 'Debt cr': float(row['debt_cr'])})
        return dict(period=row['date'], revision=row.get('revision_id'), source=row['source'],
                    hash=row.get('source_hash'), measures=measures)

    return dict(asof=before, prior=describe(prior), current=describe(latest))


def _holding_changes(h, purchased, facts, history, price):
    if not h:
        return []
    plan = h.get('plan') or {}
    start = str(purchased or plan.get('date') or '')
    changes = [f'Price vs average cost {100 * (price / h["cost"] - 1):+.2f}%.']
    if plan:
        changes.append(f'Thesis · {plan["thesis"]} Failure test · {plan["invalid"]}')
    if not broken(facts):
        changes.append('No explicit thesis break recorded. Check the assumptions independently.')
    alternative = next((f for f in reversed(facts) if f['kind'] == 'ALTERNATIVE'), None)
    if alternative:
        comparison = f'Opportunity cost · {alternative["date"]} · {alternative["fact"]}'
        if alternative['assumption']:
            comparison += ' · Assumption · ' + alternative['assumption']
        changes.append(comparison)
    else:
        changes.append('Opportunity cost · No competing use of capital documented.')
    if not start:
        changes.append('Purchase date missing. Cannot attribute evidence to the holding period.')
        return changes
    label = 'purchase' if purchased else 'plan'
    changes.append(f'Evidence after {label} on {start} (same-day ordering unknown)')
    observed = [f'{f["date"]} · {f["kind"]} · {f["fact"]}' +
                (f' · Assumption · {f["assumption"]}' if f['assumption'] else '')
                for f in facts if f['date'] > start and f['kind'] != 'ALTERNATIVE']
    for r in history:
        available = r.get('available_at', r['date'])[:10]
        if available > start:
            revision = f' · revision {r["revision_id"]}' if r.get('revision_id') else ''
            metric = (f'Equity ₹{float(r["equity_cr"]):g} cr' if is_financial(r['sector']) else
                      f'EBIT margin {100 * float(r["ebit_cr"]) / float(r["sales_cr"]):.2f}%')
            observed.append(f'{available} · Annual accounts {r["date"]}{revision} · {metric}')
    changes.extend(sorted(observed) or ['No later evidence supplied. Recheck the thesis independently.'])
    return changes


def _evidence(a, x):
    result = defaultdict(list, disclosures(x.get('disclosures', []), a['asof'], a['prices']))
    for r in x.get('risk_events', []):
        if r['available'] <= a['asof']:
            age = (date.fromisoformat(a['asof']) - date.fromisoformat(r['available'])).days
            result[r['symbol']].append(dict(date=r['available'], kind=r['kind'], expired=age > 30,
                fact='Risk event outside review window' if age > 30 else 'Reported risk event',
                source=r['source'], assumption=''))
    for case in a.get('cases', []):
        for s in case['symbol'].split(', '):
            documents = [doc for doc in case['documents'] if doc['symbol'] == s]
            for doc in documents or [None]:
                kind = doc['stage'] if doc else 'CONTRACT'
                amount = doc['crore'] if doc else case['crore']
                d = doc['available_at'] if doc else case['latest']
                # The current reconciliation must not relabel an earlier document.
                label = case['case'] if doc else f'{case["case"]} · {case["status"]}'
                result[s].append(dict(date=d[:10], kind=kind,
                    fact=label + (f' · ₹{amount} cr' if amount else ''),
                    source=doc['url'] if doc else '', assumption=''))
    for facts in result.values():
        facts.sort(key=lambda f: f['date'])
    return result


def _challenge(council, failure, valuation, price):
    if failure:
        return 'Thesis break · ' + (failure['assumption'] or failure['fact'])
    for v in council['views'][:10]:
        if v['stance'] == 'VETO':
            return f'{v["name"]} · {v["reason"]}'
    if council.get('fresh_action') == 'AVOID' and council['views']:
        return 'Entry veto · ' + council['views'][-1]['reason']
    for v in council['views'][:10]:
        if v['stance'] == 'CAUTION':
            return f'{v["name"]} · {v["reason"]}'
    scenarios = valuation['scenarios']
    if not scenarios:
        return 'No defensible operating valuation from these accounts.'
    if price >= scenarios[1]['value']:
        return 'The base case offers no discount. Review the assumptions needed to justify this price.'
    bear = scenarios[0]['value']
    if price > bear:
        return f'Bear value is {100 * (1 - bear / price):.1f}% below this close. Verify margins and cash conversion.'
    return 'Even the bear case assumes positive margins. Lasting impairment could invalidate all three cases.'


def _catalyst(facts, failure, history, end, unresolved):
    if failure:
        return f'{failure["date"]} · {failure["fact"]} Revisit after documented restoration of the thesis.'
    if unresolved:
        return (f'{unresolved["latest"][:10]} · {unresolved["case"]} · {unresolved["status"]}. '
                'Reassess once the award and issuer filing agree and any later changes are resolved.')
    active = [f for f in facts if not f.get('expired')]
    if active:
        last = active[-1]
        test = ('Reassess this assumption · ' + last['assumption'] if last['assumption'] else
                'Revisit when the issuer confirms or corrects the disclosure.')
        return f'{last["date"]} · {last["kind"]} · {last["fact"]} · {test}'
    if history:
        r = history[-1]
        day = r.get('available_at', r['date'])[:10]
        if not is_financial(r['sector']):
            margin = 100 * float(r['ebit_cr']) / float(r['sales_cr'])
            return f'{day} · EBIT margin {margin:.2f}%. Revalue if the next filing shows a lower margin.'
        return f'{day} · Equity ₹{float(r["equity_cr"]):g} cr. Review any deterioration in capital.'
    return f'{end} · No annual accounts available. Reassess when a dated filing arrives.'


def build(a, x):
    """One memo per priced issuer, after the committee has evaluated the same snapshot."""
    evidence = _evidence(a, x)
    custom = _assumptions(x.get('valuation', []), a['asof'], a['prices'])
    held = {h['symbol']: h for h in a['guard']['positions']}
    records = defaultdict(list)
    for r in x.get('annual', []):
        if r['date'] <= a['asof']:
            records[r['symbol']].append(r)
    originals = defaultdict(list)
    for row in x.get('filing_history', []):
        originals[(row.get('symbol') or '').strip()].append(row)
    result = {}
    unresolved = {}
    for case in sorted(a.get('cases', []), key=lambda c: c['latest']):
        if case['status'] != 'DOCUMENTS MATCH':
            for s in case['symbol'].split(', '):
                unresolved[s] = case
    for s, prices in a['prices'].items():
        price = prices[-1]
        history = sorted(records[s], key=lambda r: r['date'])
        quality = _quality(history[-5:])
        valuation = _valuation(history, price, a['facts'].get(s, {}).get('stale', True), custom.get(s))
        facts = evidence[s]
        failure = broken(facts)
        council = a['council'][s]
        action = council.get('fresh_action', council['action'])
        scenarios = valuation['scenarios']
        if failure:
            reason = 'An explicit thesis break remains unresolved.'
        elif action != 'RESEARCH':
            reason = f'Fresh screen and committee · {action}.'
        elif not scenarios:
            reason = 'Valuation is incomplete.'
        elif price >= scenarios[1]['value']:
            reason = 'Price is at or above the base case.'
        else:
            reason = ''
        decision = 'WAIT IN CASH' if reason else 'RESEARCH'
        reopen = ('No · ' + reason if reason else
                  'Eligible for fresh research below the base case. Check the bear case first.')
        purchase = x.get('purchases', {}).get(s)
        changes = _holding_changes(held.get(s), purchase, facts, history, price)
        baseline = None
        if purchase and s in held:
            baseline = _baseline(s, purchase, history, originals[s], a.get('days', []), a.get('filing_mode'))
            if not baseline:
                changes.append('No comparable accounts for a covered session before purchase.')
        result[s] = dict(price=price, baseline=baseline, decision=decision, reopen=reopen, changes=changes,
                         counterargument=_challenge(council, failure, valuation, price),
                         catalyst=_catalyst(facts, failure, history, a['asof'], unresolved.get(s)), facts=facts,
                         quality=quality, interpretation=_interpret(quality), **valuation)
    return result
