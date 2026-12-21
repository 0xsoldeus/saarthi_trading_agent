# Investment memo

The memo asks whether a company deserves fresh research at the closing price. It records the strongest objection, a dated reason to revisit the view, and the assumptions needed to justify the price. **WAIT IN CASH** applies to fresh capital. It says nothing about executing a sale.

**RESEARCH** requires the original screen and a fresh committee review to pass, an available valuation, a price below the base case and no unresolved recorded thesis break. For a holding, the fresh review ignores the fact of ownership and position-specific plan warnings. The holding review and its loss budget remain separate. A memo never queues, approves or cancels a paper trade. The committee and the paper journal keep their own rules. A paper entry can therefore pass while valuation still suggests waiting.

## Reproduce a valuation

Supply [annual accounts](FILINGS.md) and optionally `valuation.csv`. Use the first usable session for `available`, and percentage points in every numeric column. Submit complete batches of three rows for each symbol and date. The latest available batch wins. The following fictional inputs use a common margin of 10% in the base case.

```csv
available,symbol,case,growth,margin,wacc,terminal,reinvest,tax
2025-05-12,ARUNA,Bear,3,8,14,3,30,25
2025-05-12,ARUNA,Base,8,10,12,4,30,25
2025-05-12,ARUNA,Bull,13,12,10,5,30,25
```

| Input | Meaning and limits |
| --- | --- |
| growth | Annual sales growth for five years, −99% through 100% |
| margin | Constant EBIT divided by sales, above zero through 100% |
| wacc | Annual weighted average cost of capital, above terminal growth through 100% |
| terminal | Perpetual growth from year six, zero or higher |
| reinvest | Share of after-tax operating profit reinvested, zero through less than 100% |
| tax | Tax on operating profit, zero through less than 100% |

Without a supplied batch the desk uses illustrative growth, discount, terminal, reinvestment and tax assumptions from the table. Base margin uses the latest reported EBIT margin. The bear margin is two points lower with a floor of half the base. The bull margin is two points higher capped at 100%. An EBIT margin outside (0%, 100%] requires explicit scenarios. Missing or stale accounts suppress the range.

For year `t`, convert percentages to decimals and project free cash flow to the firm (FCFF).

```text
sales[t] = latest sales × (1 + growth)^t
FCFF[t] = sales[t] × margin × (1 − tax) × (1 − reinvest)
terminal value at year 5 = FCFF[5] × (1 + terminal) / (wacc − terminal)
enterprise value = sum of discounted FCFF[1..5] + discounted terminal value
value per share = max(0, enterprise value + cash − debt) / diluted shares
```

Cash, debt, sales and share counts use crores. Missing cash counts as zero and is labelled. Supply only cash that is available to equity holders. The floor expresses limited liability. The desk checks that bear, base and bull values are ordered. For example, ₹75 crore of constant annual FCFF discounted at 10% gives ₹750 crore enterprise value. Less ₹30 crore net debt and divided by 10 crore shares, this gives ₹72 per share.

**Reverse DCF** independently solves for five-year sales growth and for operating margin at the close, holding all other base inputs fixed. A blank indicates no solution in the search interval (−99% to 100% growth or 0% to 100% margin), or missing valuation. Many growth and margin combinations can explain the same price.

**Sensitivity** ranks the change in rupees per share between two values of each input. Each shock normally moves one percentage point either way. The step shrinks to half the WACC minus terminal growth spread if necessary. Bounds can clip a shock and the terminal downside can model contraction. The highest ranked driver reflects these specific shocks. Independently check whether the implied return on reinvestment is sustainable, whether growth fades and whether capital structure or dilution could change. See [Damodaran's valuation framework](https://pages.stern.nyu.edu/~adamodar/pdfiles/dcfallA2pg.pdf#page=6).

## Read the business record

The memo shows the latest five selected annual statements in date order and requires three or more consecutive observations for its change summary. The annual comparison interval is 270–460 days. Missing values remain blank. Reconcile historical share counts for splits and changes in reporting scope before treating share changes as dilution.

- For operating firms the table shows EBIT margin, debt, return on closing debt plus equity, CFO divided by positive profit, and change in EBIT divided by positive new capital. The latter is an incremental return proxy and can reflect timing or acquisitions. Working capital days equal 365 times closing operating working capital divided by annual sales. The maintenance and expansion capex columns come directly from filings.
- For banks the table uses return on positive closing equity, net interest margin, slippages, gross and net NPA, credit cost, capital adequacy and deposit funding. Use a clear sector name such as `Private Sector Banks`. The desk recognizes common bank, financial, insurance and NBFC names from the sector text. Check the classification. Other recognized financial firms have limited coverage. Operating FCFF is withheld for financials because debt and regulatory capital play different roles. See [Valuing financial service firms](https://pages.stern.nyu.edu/adamodar/New_Home_Page/littlebook/financialsvccompanies.htm).
- For contractors the memo lists award and filing evidence independently from reported executable `BACKLOG`, recognized `REVENUE` and cash `COLLECTED`. Include the contract identifier and amount in each fact. The desk never rolls a matched award automatically into sales or cash.

## Record what changed

Supply `disclosures.csv` with the first usable session and an HTTPS link to the original filing or other evidence. Keep observed facts separate from your interpretation in `assumption`. These fictional links illustrate the format.

```csv
available,symbol,kind,fact,source,assumption
2025-05-12,ARUNA,PLEDGE,Promoter pledge rose from 3% to 8%,https://example.org/pledge,Promoter funding stays stable
2025-05-13,ARUNA,ALTERNATIVE,One-year deposit offered at 6%,https://example.org/rates,Comparable holding period
2025-05-14,ARUNA,THESIS_BROKEN,Customer terminated contract A,https://example.org/termination,Customer renews contract A
2025-05-30,ARUNA,THESIS_RESTORED,Customer signed renewal of contract A,https://example.org/renewal,Customer renews contract A
```

Other supported categories include `RELATED_PARTY`, `AUDITOR_CHANGE`, `CONTRACT_LOSS`, `CUSTOMER_LOSS` and the three contractor categories above.

### When a thesis changes

The memo, guard and committee use [one chronology](thesis.py) per company. They consider both input files through the report date. The memo keeps the date, filename and source of each record, including superseded warnings.

- A `THESIS_BROKEN` in `risk_events.csv` is active from its availability date through the next 30 calendar days unless restored sooner. Expiry alone does not establish recovery. A break in `disclosures.csv` stays active until a documented restoration.
- Only a later `THESIS_RESTORED` in `disclosures.csv` clears earlier thesis breaks. Include a fact, HTTPS source and affected assumption. A subsequent break reopens the warning. Independent triggers such as a default or a breached loss budget still apply.
- Supply at most one thesis disclosure per company per day. A matching risk event on that date counts as corroboration, with the linked disclosure as the primary source. Opposing statuses on the same date fail validation because the files do not establish intraday order.

Restoration applies to the whole company thesis. Check every open assumption before recording it. The desk does not verify documents or infer the truth of a thesis from a loss.

### Changes since purchase

Holdings show price versus average cost, the recorded thesis if supplied, competing uses of capital and subsequent evidence. The baseline is the earliest purchase among remaining FIFO lots, falling back to a plan date if available. An imported average cost alone cannot date a purchase. Same-day ordering is unknown. Open **Accounts before purchase vs now** to compare the latest statement selected at the previous covered session’s 17:45 IST cutoff with today’s selection. This reconstruction requires a dated open lot, a covered prior session and comparable sector data. The original filing revisions must still be present. The evidence list uses the revisions selected at the current cutoff. Retain original reports to compare precisely what was known at purchase. A missing alternative or missing disclosure is a gap in the record.
