# Options quote lab

Use this lab to examine European index premiums, implied forwards and volatility. The results describe snapshots. They cannot establish executable returns or settlement proceeds.

## Timed input

Append four columns to `options.csv`. This synthetic example produces a forward near 980 and an ATM IV near 28%.

```csv
date,expiry,symbol,spot,strike,side,lot,bid,ask,rate,quoted_at,observed_at,bid_size,ask_size
2025-03-03,2025-04-02,INDEX,1000,980,CE,25,31.17,31.27,0.06,2025-03-03T15:19:59+05:30,2025-03-03T15:20:00+05:30,50,25
2025-03-03,2025-04-02,INDEX,1000,980,PE,25,31.17,31.27,0.06,2025-03-03T15:19:59+05:30,2025-03-03T15:20:00+05:30,50,25
2025-03-03,2025-04-02,INDEX,1000,1000,CE,25,22.53,22.63,0.06,2025-03-03T15:19:59+05:30,2025-03-03T15:20:00+05:30,50,25
2025-03-03,2025-04-02,INDEX,1000,1000,PE,25,42.43,42.53,0.06,2025-03-03T15:19:59+05:30,2025-03-03T15:20:00+05:30,50,25
```

- Supply one snapshot per symbol, session and expiry. Use the exchange quote timestamp for `quoted_at` and the common capture timestamp for `observed_at`. Both need explicit offsets and must fall on the stated date in IST. A last trade time cannot establish quote freshness.
- Supply positive whole sizes in underlying units on each side. For a multiplier of 25, one displayed lot is 25 units. Validate lot sizes, strikes and contract specifications against the historical exchange records.
- Each quote must be at most 60 seconds old at capture. All quote times within that snapshot must be within two seconds of one another. Capture must precede or equal the report cutoff. These are lab assumptions. A recent timestamp cannot verify market depth, spot synchronization or a provider's clock.
- Include at least two distinct strikes with both sides at every strike. The model rejects inconsistent or incomplete timed snapshots before fitting volatility.

Older files can omit all four fields. All four may also be blank for a legacy snapshot in a longer history. These rows use spot with zero dividends, are labeled **unverified** and stay separate from timed observations when computing IV ranks, percentiles and quote changes. The built-in Upstox history of option snapshots lacks the required quote timestamps. Do not assign capture times to historical quotes.

## What the forward measures

For strike `K`, annual decimal rate `r` and time `T` in calendar days divided by 365, European put–call parity implies `F = K + exp(rT) × (call − put)`. Each strike provides a range of feasible forwards. Its lower bound uses the call bid and put ask. Its upper bound uses the call ask and put bid.

The lab intersects those ranges. If the positive common range is missing the snapshot fails. Otherwise it takes the median of the strike-level midpoints and constrains that estimate to the common range. Wide spreads can make this check weak. The interval, estimate, number of pairs and oldest quote age at capture are retained for inspection.

The timed ATM strike must be within 2% of the inferred forward. The model fits each premium midpoint using the discounted forward as the equivalent spot. Delta and gamma express sensitivity to actual spot assuming a constant forward-to-spot ratio. Vega measures a one-percentage-point change in annualized volatility. The displayed one-lot debit uses both asks.

## Expiry probabilities

For the selected long call, long put or long straddle, compare three hypothetical one-lot debits. The model holds the same forward and average ATM midpoint IV fixed across all three calculations. It changes the break-even prices for the selected legs.

| Basis | Premium per unit used for the break-even |
| --- | --- |
| Midpoint | Sum of each selected leg’s bid and ask midpoint |
| Asking price | Sum of the selected asks |
| Asking price plus fees | Sum of the selected asks plus total fees in rupees divided by lot size |

For a per-unit premium `p`, the model counts expiry prices above `strike + p` for a call and below `strike − p` for a put. The straddle includes both tails using the combined premium. A nonpositive lower break-even gives zero probability for that tail. Premiums and fees are subtracted without financing or rounding before the calculation. The risk-neutral lognormal probabilities do not estimate real-world win rates or the likelihood of a fill.

In the wide-spread test a 25-unit straddle costs ₹1,561.06 at midpoint and ₹1,811.06 at the asks. Modeled probability falls from 42.68% to 35.63%. Adding ₹25 in total fees lifts the one-lot cost to ₹1,836.06 and reduces the probability to 34.96%.

The report JSON records the long straddle’s `prob_mid`, `prob_ask` and `prob_cost` in percent, with the fee assumption in `prob_fees` (₹ per lot, zero by default). The legacy `prob` field retains its midpoint meaning. For older ask-only inputs without midpoints, `prob_mid` is null and `prob` falls back to the asking-price probability. The calculator uses the selected legs and fees for its local scenario. In Python, call `desk.expiry_probabilities(snapshot, strategy='put', fees=25)` to evaluate a single leg.

## Limits of the marks

The fixed-contract quote change uses both asks and the next observed bids at the identical strike, expiry and lot. For timed data each opening ask and subsequent bid must display at least one lot. These changes omit order timing, queues, fills, costs and exchange settlement. The JSON field `pnl_before_fees` preserves the existing file format. There is no mark for an unavailable pair and no substitution of a final quote for the [official settlement price](https://www.nseclearing.in/clearing-settlement/equity-derivatives/settlement-price).

Run `python3 -m unittest -v test_quotes` to reproduce forward, Greek, stale quote, parity and coverage checks.
