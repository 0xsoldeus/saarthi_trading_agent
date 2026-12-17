"""Build the static report from aggregate measurements."""
import json
from pathlib import Path
a=json.loads(Path('validation.json').read_text())
t=a['tests'];main,stress=t['Full']
def pct(x):return f'{x:+.3f}%'
rows=''
for name,tests in t.items():
    for r in tests:
        rows+=f"""<tr><td>{name}</td><td>{r['first']} → {r['last']}</td><td>{r['window']}</td><td>{r['bps']}</td>
        <td class="{'red' if r['net']<0 else 'green'}">{pct(r['net'])}</td><td>{pct(r['passive'])}</td>
        <td>{pct(r['scaled'])}</td><td>{r['mean_exposure']:.2f}%</td><td>{pct(r['drawdown_pct'])}</td><td>{r['closed']}</td></tr>"""
Path('Validation.html').write_text(f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Saarthi · Breakout study</title>
<style>body{{background:#f4f6f5;color:#16343a;font:16px/1.55 system-ui;margin:auto;max-width:1170px;padding:4vw}}header{{background:#102e34;color:white;padding:28px;border-radius:16px}}small{{letter-spacing:1.3px;color:#97e0c5}}h1,h2{{line-height:1.15}}h1{{font-size:clamp(26px,4vw,44px);max-width:900px}}section{{display:flex;gap:14px;flex-wrap:wrap;margin:20px 0}}article{{padding:18px;background:white;border-top:4px solid #098571;flex:1;min-width:200px}}b{{font-size:30px;display:block}}.red{{color:#ae4229}}.green,a{{color:#05715f}}div{{overflow:auto}}table{{border-collapse:collapse;white-space:nowrap;background:white;width:100%;font-size:14px}}th,td{{text-align:right;padding:10px;border-bottom:1px solid #e5ebea}}th{{background:#dae9e5}}td:first-child{{text-align:left}}aside{{padding:15px;background:#fff1d6}}p{{max-width:980px}}@media print{{body{{padding:0;font-size:12px}}table{{font-size:10px}}td,th{{padding:4px}}}}</style>
<header><small>SAARTHI &nbsp; / &nbsp; 0.4 &nbsp; / &nbsp; HISTORICAL TEST</small><h1>The 20-session breakout failed to beat cash after costs.</h1>
{a['rows']:,} observations · 12 Indian equities · {a['days']:,} dates · 50 warm-up sessions</header>
<section><article>Net return, 20 bps each side<b class=red>{pct(main['net'])}</b>₹1,00,000 → ₹99,517.67</article>
<article>Double costs<b class=red>{pct(stress['net'])}</b>₹1,00,000 → ₹98,482.17</article>
<article>Mean exposure<b>{main['mean_exposure']:.2f}%</b>Most capital stayed in cash</article>
<article>Passive 4% allocation<b class=green>{pct(main['passive'])}</b>Same 12 names, held throughout</article></section>
<aside>The later period earned {pct(t['Later'][0]['net'])} at the assumed cost and {pct(t['Later'][1]['net'])} at twice that cost. All tested later-period lookbacks lagged both passive comparisons. Keep this rule experimental.</aside>
<h2>Results by period and cost</h2><div><table><thead><tr><th>Period</th><th>Trading dates</th><th>Lookback</th><th>bps/side</th><th>Net</th><th>4% passive</th><th>Scaled*</th><th>Exposure</th><th>Worst DD</th><th>Closed</th></tr></thead>{rows}</table></div>
<p>Returns are cumulative percentages of initial cash. One basis point is 0.01%. DD is closing drawdown. Each row starts flat. Full carries positions across the early/later boundary. The later test uses past bars for indicator warm-up. It is retrospective and has no independently reserved holdout.</p>
<p>* The 4% benchmark buys equal fractional amounts at the first simulated open and sells at the last close. Scaled uses the strategy’s realized average invested percentage as the initial benchmark weight. This retrospective comparison uses information unavailable at inception. Neither benchmark tracks daily risk or whole-share constraints. Cash earns zero. Both pay the same assumed per-side fee.</p>
<h2>Why the small drawdown needs context</h2>
<p>Four slots capped at ₹1,000 apiece left little room for higher-priced shares. On {main['unaffordable']:,} qualifying symbol-days, a single share cost more than the slot. {main['cancelled']} reserved entries failed the opening cost check. Only {main['win_pct']}% of {main['closed']} closed trades were profitable after estimated costs. The 3% closing drawdown pause did not trigger. Historical drawdown does not bound future losses.</p>
<h2>Data and reproducibility</h2><p>Source · <a href="{a['source']}">Pinned NIFTY500_dataset archive</a>. First 12 numbered files, selected before viewing returns. {', '.join(a['hashes'])}. The original 2012–2021 panel contained {sum(a['invalid_pre2016'].values())} invalid rows before 2016, including 499 for HDFC. All names start January 2016. No missing-price imputation. The run used Open, Close and Volume as supplied, excluding Adj Close.</p>
<p>One archive, retrospective constituents, no independent calendar or corporate-action audit. Historical prices can reflect later splits. No dividends, taxes, queue modelling or actual broker fills. Fixed costs are illustrative. The test bypasses the second-source screen only in the isolated validation script. No membership, filing, contract, options or language-model signals are tested.</p>
<p>Reproduce with validation.py and matching local source files. validation.json includes normalized input hashes. The 10- and 40-session rows are sensitivity checks, not proposed replacements.</p></html>""",encoding='utf8')
