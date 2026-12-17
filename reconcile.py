"""Compare daily NSE equity bars from two configured providers for the same tickers."""
import argparse, csv, json, io, sys
from pathlib import Path
from datetime import date,datetime
from inputs import IST,history,save
from upstox_data import history as other
from engine import check,market
from evidence import assess

def export(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=['date','symbol','open','close','volume'],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()

def compare(mapping,end,dest):
    now=datetime.now(IST)
    check(end<now.date() or (end==now.date() and now.hour>=17),'Need completed session')
    check(mapping and len(mapping)==len(set(mapping.values())),'Use unique instrument keys')
    primary=history(list(mapping),end)
    reference=other(mapping,end)
    days,book=market(primary,end)
    check(days[-1]==end and set(book)==set(mapping),'Incomplete OpenAlgo response')
    notes=assess(days,book,reference)
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/'bars.csv',export(primary))
    save(dest/'reference.csv',export(reference))
    save(dest/'checks.json',json.dumps(dict(instruments=mapping,asof=str(end),
         primary='OpenAlgo',reference='Upstox',issues=notes),indent=2))
    return notes

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mapping',type=Path)
    p.add_argument('session',type=date.fromisoformat)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    notes=compare(json.loads(args.mapping.read_text()),args.session,args.output)
    print(notes[:10] or 'Rows agree. Verify instruments and provider independence.')
    sys.exit(2 if notes else 0)
