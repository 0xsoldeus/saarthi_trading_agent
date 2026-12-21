"""Point-in-time annual accounts. Keep source documents and ingestion logs separately."""
from datetime import date, datetime, time
from decimal import Decimal
from math import isfinite
import re

from engine import check, symbol
from inputs import IST


CORE = ('sales_cr', 'profit_cr', 'cfo_cr', 'capex_cr', 'debt_cr', 'equity_cr',
        'ebit_cr', 'shares_cr')
OPTIONAL = ('cash_cr', 'working_capital_cr', 'maintenance_capex_cr', 'expansion_capex_cr',
            'nim_pct', 'slippages_pct', 'gnpa_pct', 'nnpa_pct', 'credit_cost_pct',
            'capital_adequacy_pct', 'deposit_funding_pct')
HEADER = ','.join(('period_end', 'published_at', 'first_seen_at', 'revision_id',
                   'source_hash', 'symbol', 'sector', *CORE, 'source', *OPTIONAL))
MODES = {
    'live': 'Published and ingested by cutoff',
    'publication': 'Historical reconstruction · assume immediate receipt where ingestion logs are missing',
}


def cutoff(day):
    """Regular desk cutoff as an aware IST timestamp."""
    if isinstance(day, str):
        day = date.fromisoformat(day)
    return datetime.combine(day, time(17, 45), IST)


def _text(row, key):
    value = row.get(key)
    check(isinstance(value, str) and value.strip(), f'Missing filing {key}')
    return value.strip()


def _timestamp(row, key):
    raw = _text(row, key)
    check(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,6})?)?(Z|[+-]\d\d:[0-5]\d)', raw),
          f'Use an ISO timestamp with offset for {key}')
    return datetime.fromisoformat(raw).astimezone(IST)


def _accounts(row):
    values = {}
    for key in CORE + OPTIONAL:
        raw = row.get(key)
        if key in OPTIONAL and raw in (None, ''):
            continue
        check(isinstance(raw, (str, int, float)) and not isinstance(raw, bool),
              f'Missing filing {key}')
        v = float(raw)
        check(isfinite(v), f'Invalid filing {key}')
        if key in ('sales_cr', 'shares_cr'):
            check(v > 0, f'Expected positive {key}')
        elif key in ('capex_cr', 'debt_cr', 'cash_cr', 'maintenance_capex_cr', 'expansion_capex_cr'):
            check(v >= 0, f'Expected nonnegative {key}')
        elif key in ('slippages_pct', 'gnpa_pct', 'nnpa_pct', 'deposit_funding_pct'):
            check(0 <= v <= 100, f'Expected 0–100 for {key}')
        elif key in ('nim_pct', 'credit_cost_pct'):
            check(-100 <= v <= 100, f'Expected −100 to 100 for {key}')
        values[key] = v
    parts = [Decimal(str(values[k])) for k in ('maintenance_capex_cr', 'expansion_capex_cr')
             if k in values]
    difference = sum(parts) - Decimal(str(values['capex_cr']))
    tolerance = Decimal('0.01')
    check(difference <= tolerance and (len(parts) < 2 or difference >= -tolerance),
          'Reconcile maintenance and expansion capex with total capex')
    return values


def select(rows, cutoff, mode='live'):
    """Choose the latest published eligible revision for each issuer and period.

    Filter both clocks before checking conflicts. An older publication arriving late
    cannot displace a restatement already in hand. Input order never breaks a tie.
    """
    check(mode in MODES, 'Unknown filing availability mode')
    check(isinstance(cutoff, datetime) and cutoff.utcoffset() is not None,
          'Filing cutoff requires a timezone')
    latest, revisions, publications = {}, set(), set()
    for row in rows:
        published = _timestamp(row, 'published_at')
        if published > cutoff:
            continue
        assumed = mode == 'publication' and not row.get('first_seen_at')
        available = published if assumed else _timestamp(row, 'first_seen_at')
        if available > cutoff:
            continue
        check(available >= published, 'Filing receipt precedes publication')
        period = _text(row, 'period_end')
        day = date.fromisoformat(period)
        check(period == str(day) and day <= published.date(), 'Invalid filing period end')
        issuer = symbol(_text(row, 'symbol'))
        key = (issuer, period)
        revision = _text(row, 'revision_id')
        digest = _text(row, 'source_hash').lower()
        check(re.fullmatch('[0-9a-f]{64}', digest), 'Expected SHA-256 source_hash in hex')
        check((key, revision) not in revisions, 'Duplicate filing revision')
        check((key, published) not in publications, 'Ambiguous filing publication time')
        revisions.add((key, revision))
        publications.add((key, published))
        selected = dict(_accounts(row), symbol=issuer, sector=_text(row, 'sector'),
                        source=_text(row, 'source'), source_hash=digest, revision_id=revision,
                        period_end=period, date=period, published_at=published.isoformat(),
                        first_seen_at=None if assumed else available.isoformat(),
                        available_at=available.isoformat(),
                        availability_mode='publication' if assumed else 'live')
        if key not in latest or published > latest[key][0]:
            latest[key] = published, selected
    return [latest[k][1] for k in sorted(latest)]
