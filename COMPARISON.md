# Does the committee improve the original screen?

Read the **paired forward comparison** in a checked scheduled report. The two columns follow identical new opportunities on the same dates. A declined opportunity stays in the committee sample as cash earning zero. The comparison measures the additional filter on top of the original desk screen, including its existing risk checks.

The three horizons count **10, 252 and 756 trading sessions**. They cover short-term timing and roughly one and three years of price performance. A positive return cannot establish that a particular business thesis came true. Check the original memo and later disclosures separately.

## How a case works

1. Freeze each unheld name that passed the original screen (`REVIEW`) at an unpaused close. Record its report ID, date, close, committee version, action, veto, breakout window, fee and order size. The dated report preserves the rationale. A later opinion cannot alter an earlier case.
2. For each horizon, reserve a separate slot worth 1% of that report’s initial capital. Select whole shares using the decision close including the per-side fee. Each symbol can have one open case per horizon. A new case can start at the previous case’s final close.
3. Use the next observed session’s opening price for the screen estimate. The committee column enters only for **RESEARCH** without a veto. If the size is zero or the opening cost exceeds the slot, both columns keep cash for the full observation. Count this as an unfilled case. There is no resizing or substitution.
4. Mark a filled case at the horizon’s closing price. Charge the frozen basis points on entry and on the closing mark. Fees in rupees equal shares × (opening price + closing mark) × bps / 10,000, rounded to paise. Net equals the gross price change less those fees. The closing mark is an estimate of value after costs, with no evidence of execution.
5. Add both outcomes to the same denominator. **Return** divides total net by the sum of completed slot budgets, including idle slots. **Entry exposure** divides gross entry value by that same sum. Neither is annualized. Positions across names and horizons can overlap. Avoid adding horizons together or treating the results as the return of a funded portfolio.

**Example.** With a ₹1,000 slot, ₹100 close and 20 bps fee, the decision sizes nine shares. At a ₹100 opening price and ₹90 final mark, the screen loses ₹90 plus ₹3.42 in fees. A veto leaves ₹93.42 of loss avoided. With a ₹120 final mark instead, the screen earns ₹180 less ₹3.96 in fees, so the veto forgoes ₹176.04. Each case uses ₹1,000 of reserved capital. Entry exposure is 90% for the screen and 0% after the veto.

**Veto attribution** reports the magnitudes of avoided net losses and forgone net gains separately. A **WAIT** decision also keeps cash, with its own count and signed screen result (`wait_net`). Committee net minus screen net equals losses avoided minus gains forgone minus `wait_net`. An unfilled order contributes zero to both columns.

## Keeping a reproducible history

Run `daily.py` or the cloud worker on successive trading days. Keep the dated reports in the same stream. The first checked run freezes that day’s decisions. Demo, ad hoc desktop, publication-only reconstruction and failed price checks do not seed the comparison. Use a separate archive for a new experiment. Changing settings affects new cases only.

The JSON `comparison` object holds per-horizon totals and skip reasons, one pending case per symbol and horizon, and the latest 100 completed details across horizons. A rolling history works when each new checked file still includes the previous checked report’s session. Intervening bars count toward maturity even when a report was missed. A missing symbol, missing overlap, changed prior close, or changed decision close, entry open or calendar alignment while still covered discards that pair. Inspect the skip counts for selection bias. An old price can no longer be checked once it rolls off the file.

This is an independent price comparison with a flat cost proxy. Daily bars cannot establish opening liquidity. The comparison omits shared cash and position limits, early exits, dividends, corporate action processing, market impact and detailed charges. Ensure prices remain on a consistent basis. The separate Decision Replay explores restricted trading and explicit accounting assumptions. Results can be distorted by universe changes, delistings, correlated observations and missed reports. Neither this comparison nor the warning diagnostic establishes loss protection.
