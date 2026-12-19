"""Retrospective diagnostic. No inferred wrongdoing and no recommendations."""
from pathlib import Path
import json,sys
from validation import read_panel
from guard import signals

def assess(book):
    counts={'flagged':[0,0],'other':[0,0]}
    for bars in book.values():
        for i in range(21,len(bars)-10):
            m=signals(bars[i-21:i+1])
            flagged=m['reversal'] or (m['rapid'] and m['heavy']) or (m['thin'] and (m['rapid'] or m['heavy']))
            outcomes=bars[i+1:i+11]
            loss=min(bar[1] for bar in outcomes)<=.95*outcomes[0][0]
            row=counts['flagged' if flagged else 'other']
            row[0]+=1;row[1]+=int(loss)
    return counts

if __name__=='__main__':
    days,book,hashes,_,_=read_panel(Path(sys.argv[1]))
    if hashes!=json.loads(Path('validation.json').read_text())['hashes']:
        raise ValueError('The input panel has changed.')
    result=dict(sample='12 equities, overlapping windows. No manipulation labels.',
                target='At least one of the next 10 closes 5% or more below next open',
                columns=['observations','target_count'],counts=assess(book))
    print(result)
    Path('warning_study.json').write_text(json.dumps(result,indent=2)+'\n')
