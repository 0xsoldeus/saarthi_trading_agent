"""Separate stress marks for open long equities. No order or fill model."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from statistics import median

from engine import check, symbol
from guard import dt

HEADERS = {'exposures': 'available,symbol,kind,tag,active,source'}
GROUP_SHOCKS = {'SECTOR': 15, 'CUSTOMER': 25, 'REFINANCING': 15}
GAP, SELLOFF = 10, 20
PARTICIPATION = 5
WINDOW = 20


def _tags(rows, end):
    """Use the last known state of each link, independently of CSV row order."""
    latest, seen = {}, set()
    for r in rows:
        day = dt(r['available'])
        if day > end:
            continue
        s, kind = symbol(r['symbol']), r['kind']
        tag = ' '.join(r['tag'].split())
        check(kind in ('CUSTOMER', 'REFINANCING') and 0 < len(tag) <= 120,
              'Use a customer or refinancing tag in exposures.csv')
        check(r['active'] in ('0', '1') and r['source'].strip(),
              'Exposure needs a source and active 1 or 0')
        key = s, kind, tag.casefold()
        check((key, day) not in seen, 'Duplicate dated exposure')
        seen.add((key, day))
        if key not in latest or day > latest[key][0]:
            latest[key] = day, tag, r
    by_symbol = defaultdict(list)
    for (s, kind, _), (day, tag, r) in sorted(latest.items()):
        if r['active'] == '1':
            by_symbol[s].append((kind, tag, str(day), r['source']))
    return by_symbol


def _days(q, volume, divisor=1):
    if volume is None:
        return None
    capacity = int(volume * PARTICIPATION / (100 * divisor))
    return (q + capacity - 1) // capacity if capacity else None


def _loss(value, pct):
    if value is None:
        return None
    # Round per holding so the displayed losses add to the displayed subtotal.
    return float((Decimal(str(value)) * pct / 100).quantize(Decimal('.01'), ROUND_HALF_UP))


def _total(values):
    priced = [Decimal(str(v)) for v in values if v is not None]
    return float(sum(priced)) if priced else None


def build(a, x):
    """Reprice only the guard's active book. Do not combine imported and personal lots."""
    tags = _tags(x.get('exposures', ()), dt(a['asof']))
    groups, positions, missing, notes = {}, [], [], []
    for h in sorted(a['guard']['positions'], key=lambda h: h['symbol']):
        s, q, value = h['symbol'], h['q'], h.get('value')
        if value is None:
            missing.append(s)
        bars = x['book'].get(s, ())
        volume = median(b[2] for b in bars[-WINDOW:]) if value is not None and len(bars) >= WINDOW else None
        fact = a['facts'].get(s, {})
        sector = ' '.join(fact.get('sector', '').split())
        links = tags[s]
        if sector:
            links.append(('SECTOR', sector, fact.get('available_at', fact.get('date')), fact.get('source')))
        positions.append(dict(
            symbol=s, q=q, value=value, sector=sector or None,
            customers=[tag for k, tag, *_ in links if k == 'CUSTOMER'],
            refinancing=[tag for k, tag, *_ in links if k == 'REFINANCING'],
            median_volume=volume, days=_days(q, volume), thin_days=_days(q, volume, 2),
            gap_loss=_loss(value, GAP), selloff_loss=_loss(value, SELLOFF)))
        for kind, tag, available, source in links:
            group = groups.setdefault((kind, tag.casefold()), dict(
                kind=kind, tag=tag, symbols=[], shock_pct=GROUP_SHOCKS[kind],
                by_symbol={}, evidence=[]))
            group['symbols'].append(s)
            group['by_symbol'][s] = _loss(value, group['shock_pct'])
            group['evidence'].append(dict(symbol=s, available=available, source=source))

    values = {p['symbol']: p['value'] for p in positions}
    total = _total(values.values())
    for group in groups.values():
        value = _total(values[s] for s in group['symbols'])
        pct = round(100 * value / total, 2) if total and value is not None else None
        group.update(value=value, pct=pct, loss=_total(group['by_symbol'].values()))
    if missing:
        notes.append('Priced holdings only. Missing marks for ' + ', '.join(missing) + '.')
    if a.get('quality') and not a.get('demo'):
        notes.append('Price verification incomplete. Treat these marks as provisional.')
    if any(p['thin_days'] is None and p['value'] is not None for p in positions):
        notes.append('Exit time unavailable with short volume history or capacity below one share per session.')
    if any(not p['sector'] or not p['customers'] or not p['refinancing'] for p in positions):
        notes.append('Incomplete exposure tags. Missing links do not rule out shared risks.')

    def completion(key):
        # Parallel exits. An unknown time for any holding makes completion unknown.
        days = [p[key] for p in positions]
        return max(days) if days and None not in days else None

    return dict(
        assumption=(
            f'Overnight gap −{GAP}% or sell-off −{SELLOFF}% with half volume. '
            f'Exit assumes {PARTICIPATION}% of {WINDOW}-session median volume, selling in parallel. '
            f'One group at a time, customer cancellation −{GROUP_SHOCKS["CUSTOMER"]}%, '
            f'sector −{GROUP_SHOCKS["SECTOR"]}% or refinancing −{GROUP_SHOCKS["REFINANCING"]}%. '
            'Groups can overlap. Losses are from the close, before costs. No fill guarantee or portfolio loss cap.'),
        notes=notes, missing=missing, positions=positions, value=total,
        gap_loss=_total(p['gap_loss'] for p in positions),
        selloff_loss=_total(p['selloff_loss'] for p in positions),
        days=completion('days'), thin_days=completion('thin_days'),
        groups=[groups[k] for k in sorted(groups)])
