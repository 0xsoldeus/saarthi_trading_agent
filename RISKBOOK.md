# Portfolio stress in rupees

The desk marks the open shares in the active review at their latest covered closes. A personal ledger takes precedence over imported positions. Cash, derivatives, closed lots and other accounts are outside this calculation.

Three ₹50,000 holdings can share one customer. The customer cancellation scenario would mark each down by ₹12,500 and the book down by ₹37,500. A ₹2,500 review budget on each position would leave the scenario unchanged. A warning cannot guarantee a sale price.

## Identify common exposures

The desk takes each sector from the latest available annual accounts. Supply optional `exposures.csv` alongside the other inputs for customer and refinancing links. These examples use fictitious evidence.

```csv
available,symbol,kind,tag,active,source
2025-01-10,ARUNA,CUSTOMER,Grid authority,1,Example annual report p. 62
2025-01-14,HELIO,CUSTOMER,Grid authority,1,Example contract annex
2025-01-15,HELIO,REFINANCING,2026 refinancing,1,Example maturity schedule
2025-02-03,ARUNA,REFINANCING,2026 refinancing,1,Example borrowing note
2025-03-10,HELIO,REFINANCING,2026 refinancing,0,Example repayment filing
```

- Use the first report date when the evidence was usable by cutoff. For a release after the cutoff, use the next eligible session. These day-level annotations cannot establish intraday availability.
- Use `CUSTOMER` or `REFINANCING` and a consistent name for the shared exposure. Case and repeated whitespace are ignored when matching tags. The program cannot detect aliases or hidden relationships.
- Set `active` to `1` to identify a link or `0` to retire it. Each symbol, kind and tag can have one update per date. The latest update through the report date applies until replaced. Keep the history and source references.
- Verify the latest sector classification, each active link and any missing exposures. An absent tag leaves the relationship unknown. The report includes active source references in each group's `evidence` array.

## Interpret the scenarios

Each row below describes an independent hypothetical shock. Loss is the decline in rupees from current marked value before charges. The desk assumes long holdings and rounds each loss to paise before summing.

| Scenario | Affected holdings | Price decline | Assumed daily volume |
| --- | --- | ---: | ---: |
| Overnight gap | All | 10% | Normal |
| Sell-off | All | 20% | Half normal |
| Customer cancellation | One customer group | 25% | Normal |
| Sector decline | One sector | 15% | Normal |
| Refinancing pressure | One financing group | 15% | Normal |

A group scenario leaves the rest of the book unchanged. Each link flags the full holding for stress regardless of revenue share. Groups overlap. Adding group values or losses would double count positions. Group weights use total **priced** holdings as the denominator. With missing prices the desk lists the missing symbols, shows priced subtotals and leaves unknown amounts blank. Price verification warnings also apply to the stress results.

Normal daily volume is the median of the last 20 sessions, including the current close. Daily capacity is 5% of assumed volume rounded down to whole shares. Exit time is the number of sessions needed at that capacity, rounded up. For 500 shares with median volume of 1,000 shares, normal capacity is 50 shares per session and the exit takes 10 sessions. At half volume it takes 20 sessions. Parallel exits finish when the slowest holding finishes.

The desk leaves an exit time blank for a missing price, fewer than 20 sessions or capacity below one share. The full-book time is then unknown too. These scenarios assume unchanged liquidity within each case. They cannot account for suspensions, price bands, competing sellers, market impact or actual fills.

Run `python3 -m unittest -v test_riskbook` to reproduce the numerical checks.
