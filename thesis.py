"""Dated thesis evidence shared by the portfolio guard and company memo."""
from collections import defaultdict
from datetime import date
from urllib.parse import urlsplit

from engine import check, symbol

STATES = {'THESIS_BROKEN', 'THESIS_RESTORED'}
DISCLOSURES = STATES | {'PLEDGE', 'RELATED_PARTY', 'AUDITOR_CHANGE', 'CONTRACT_LOSS',
                        'CUSTOMER_LOSS', 'BACKLOG', 'REVENUE', 'COLLECTED', 'ALTERNATIVE'}
RISK_EVENTS = {'PROMOTION', 'PROMOTER_SALE', 'PLEDGE_RISE', 'ASM', 'GSM', 'AUDITOR_EXIT',
               'DEFAULT', 'THESIS_BROKEN', 'RESULT_MISS', 'CONTRACT_LOSS'}
WINDOW_DAYS = 30


def history(disclosures, events, asof, universe):
    """Keep the original sources even after a warning expires or is superseded."""
    end = date.fromisoformat(str(asof))
    by = defaultdict(list)
    for origin, rows in (('disclosures.csv', disclosures), ('risk_events.csv', events)):
        for row in rows:
            d = date.fromisoformat(row['available'])
            check(str(d) == row['available'], 'Use ISO availability dates')
            if d > end:
                continue
            s, kind, source = symbol(row['symbol']), row['kind'], row['source'].strip()
            item = dict(date=str(d), kind=kind, source=source, origin=origin, assumption='')
            if origin == 'risk_events.csv':
                check(kind in RISK_EVENTS and source, 'Unknown event or missing source')
                expired = (end - d).days > WINDOW_DAYS
                item.update(expired=expired, fact='Risk event outside review window' if expired
                            else 'Reported risk event')
            else:
                check(s in universe, 'Unknown memo symbol')
                u = urlsplit(source)
                check(u.scheme == 'https' and u.hostname and u.username is None and
                      not any(c.isspace() for c in source), 'Link the original HTTPS disclosure')
                check(kind in DISCLOSURES and row['fact'].strip(), 'Unknown disclosure or empty fact')
                if kind in STATES:
                    check(row['assumption'].strip(), 'Name the affected thesis assumption')
                item.update(fact=row['fact'], assumption=row['assumption'])
            by[s].append(item)
    for records in by.values():
        records.sort(key=lambda r: (r['date'], r['kind'], r['origin'], r['source']))
    return by


def resolve(records):
    """Resolve one issuer's chronological history, without assuming intraday order."""
    last = persistent = None
    last_disclosure = None
    for r in records:
        if r['kind'] not in STATES:
            continue
        if last and last['date'] == r['date']:
            check(last['kind'] == r['kind'], 'Conflicting thesis changes on the same day')
        if r['origin'] == 'disclosures.csv':
            check(last_disclosure != r['date'], 'Supply one thesis disclosure per symbol and day')
            last_disclosure = r['date']
            # Only a documented restoration can clear an earlier documented break.
            persistent = r if r['kind'] == 'THESIS_BROKEN' else None
        elif last and last['date'] == r['date'] and last['origin'] == 'disclosures.csv':
            continue  # Same-day corroboration. Keep the linked filing as the primary source.
        last = r
    if last is None:
        return dict(status='UNRECORDED', date=None, source=None, origin=None)
    if last.get('expired'):
        if persistent is None:
            return dict(last, status='EXPIRED')
        last = persistent
    return dict(last, status='RESTORED' if last['kind'] == 'THESIS_RESTORED' else 'BROKEN')
