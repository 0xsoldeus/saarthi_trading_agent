"""Reproduce the historical HAL case. No network or credentials."""
from pathlib import Path
from datetime import datetime
from inputs import rows,save
from evidence import cases,reaction
import json
root=Path(__file__).resolve().parent
def study():
    manifest={}
    docs=rows(root/'example/contracts.csv',manifest)
    prices=rows(root/'example/prices.csv',manifest)
    result=[]
    for t in ('2025-03-28T15:30:00+05:30','2025-03-28T19:46:00+05:30','2025-03-28T23:59:59+05:30'):
        result.append(cases(docs,datetime.fromisoformat(t)))
    r=reaction(result[-1][0],prices)
    return dict(timeline=result,prices=r,files=manifest)
if __name__=='__main__':
    a=study()
    r=a['prices']
    save(root/'example/result.json',json.dumps(a,indent=2))
    from html import escape
    from urllib.parse import urlsplit
    def link(s):
        return escape(s,quote=True) if urlsplit(s).scheme=='https' else '#'
    d=a['timeline'][-1][0]['documents']
    save(root/'HAL-Study.html',f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Saarthi | HAL event study</title><style>
body{{max-width:900px;margin:4vw auto;padding:3vw;background:#f7f5ee;color:#143939;font:17px/1.55 system-ui}}
h1,h2{{font:clamp(28px,4vw,46px)/1.12 Georgia}}h2{{font-size:27px}}small{{letter-spacing:1px}}section{{display:flex;flex-wrap:wrap;gap:12px}}
article{{flex:1;min-width:220px;border-top:4px solid #047667;background:white;padding:18px}}b{{display:block;font-size:32px}}
a{{color:#075f59}}aside{{border-left:4px solid #a56523;padding:10px 20px;background:#fff4da}}
li{{margin-bottom:12px}}</style>
<small>SAARTHI &nbsp; / &nbsp; HISTORICAL CASE 01 &nbsp; / &nbsp; NSE · HAL</small>
<h1>What was left after the opening gap?</h1>
<p>HAL and the Ministry of Defence reported two contracts covering 156 Prachand helicopters. The combined value was approximately ₹62,700 crore excluding taxes. Both announcements describe the same business.</p>
<section><article>Prior close to next open<b>{r['gap_pct']:+.2f}%</b>₹{r['prior_close']:,.2f} → ₹{r['opening']:,.2f}</article>
<article style="border-color:#994630">Open to close on April 1<b style="color:#994630">{r['intraday_pct']:+.2f}%</b>₹{r['opening']:,.2f} → ₹{r['close']:,.2f}</article></section>
<h2>What the analyst knew · IST</h2><ol>
<li>March 28, 2025 at 15:30 · Neither document in this example was available at the close.</li>
<li>19:46 · The <a href="{link(d[0]['url'])}">ministry announcement</a> identifies HAL. The bot waits for the issuer.</li>
<li>End of day · <a href="{link(d[1]['url'])}">HAL’s filing</a> confirms the award. The example uses 23:59:59 as a conservative cutoff for the dated filing, not its actual publication time.</li>
<li>March 31 · <a href="https://nsearchives.nseindia.com/content/circulars/CMTR65587.pdf">NSE holiday</a>. April 1 was the next session.</li></ol>
<aside>A trader acting on these publications could not enter at the previous close. The April 1 open-to-close change was negative before costs. Neither move can be attributed solely to this announcement.</aside>
<h2>Evidence limits</h2><p>Two observations from <a href="https://www.equitypandit.com/historical-data/HAL">EquityPandit</a>. No second price source, quote-depth check, benchmark adjustment or guaranteed fill. The result describes one event and produces no trading signal.</p></html>""")
    print(r)
