# Decision Replay

Follow one equity from the prior close through the next opening attempt and the new 17:45 IST review. This is a separate accounting experiment. It never sends an order or changes your personal ledger, paper journal, price-only backtest or analyst history.

## Run the ten-session example

Open **Saarthi-Preview.html → Decision replay** to inspect each day. In the full desktop, use **Download example JSON** for the editable inputs. Select the file and choose **Run scenario**. The desktop accepts up to 60 sessions and 1 MB per file. The command line accepts up to 100 sessions. Save your result using **Export replay JSON** before running a new analysis or leaving the page.

In the synthetic practice report or offline preview, open **Decision Replay** and select any date to inspect its opening attempt, charges, filings and committee reasons. In the Python desktop, use **Download example JSON** and **Run scenario** to try your own data (up to 60 sessions, 1 MB). **Export replay JSON** saves the resulting report. Keep the original scenario separately so you can rerun it.

For the command-line version, run these commands from the repository root.

```bash
python3 replay.py
python3 replay.py --template > my-replay.json
python3 replay.py my-replay.json --json
python3 -m unittest -v test_replay
```

The first command prints one record per session. The second writes editable synthetic inputs. Choose a private, unused path before redirecting output. The third prints the full ledger, including the selected filing revisions and hashes, individual reviews, opening attempts, fees, basis and independent stress balances. Store private scenarios and outputs outside Git.

| Synthetic date in May 2025 | What to verify |
| --- | --- |
| 12 | The desk starts with ₹50,000 cash and 100 shares bought at ₹500. The 18:05 filing is absent at 17:45. |
| 13 | The filing enters the review. ₹475 consumes the ₹2,500 loss budget at the close. An exit is queued. Cash and shares stay unchanged. |
| 14 | The ₹450 opening print is unavailable to a seller. The exit remains queued. |
| 15 | The ₹440 opening attempt fills 100 shares. The gross loss is ₹6,000, or 240% of budget. After ₹74.58 of illustrative charges, the realized loss is ₹6,074.58. |
| 16 and 19 | A breakout clears the committee. The following session buys 100 shares at the raw ₹510 open using the new fee schedule. |
| 20 | A 2-for-1 split doubles the position to 200 shares. ₹512 becomes ₹256. NAV, cost basis and the P/E comparison are unchanged. |
| 21 and 22 | LUMEN becomes LUMENX. The revision published at 17:30 on the 21st arrives at 18:05. The negative operating cash figure first triggers forensic review on the 22nd. |
| 23 | A synthetic ₹1 per-share distribution adds ₹200 to cash. |

All names, statements, sessions, prices, restrictions, costs and peer inputs are invented. The example calendar uses weekdays and makes no claim about actual exchange sessions.

## Replace the inputs

Start from the generated JSON. Use plain numbers in rupees with at most two decimal places for cash and prices. Dates use `YYYY-MM-DD`. Supply every session in chronological order, including suspensions. The program does not independently verify trading calendars, quote provenance, filing content or exchange eligibility.

- `issuer` is a stable symbol for joining filings. `ticker` is the opening exchange symbol. Set `listed` to false to start before admission.
- `cash`, `shares` and `average_cost` describe one opening lot after the warm-up. Opening acquisition charges are assumed zero. `budget` is a positive rupee loss threshold. `entry_shares` is a fixed whole-share request for each subsequent entry. `participation_pct` is a percentage, so 0.1 means one tenth of one percent.
- `history` holds up to 500 ordered warm-up bars on a single share basis with `date`, `open`, `close` and `volume`. An opening position requires at least 50 bars. A fresh listing starts with no history or shares.
- `sessions` holds 1–100 ordered rows. Each priced row has the same fields as a warm-up bar plus `status` and, optionally, a `peers` object mapping peer symbols to that session's closes. The committee can abstain without adequate current, profitable peers.
- `filings` holds up to 200 records in the [point-in-time schema](FILINGS.md), including peer records. Use issuer shares on the period-end share basis and peer shares on a basis consistent with peer quotes. The default requires both publication and ingestion by 17:45 IST. For retrospective work, `--mode publication` explicitly assumes immediate receipt where ingestion logs are missing. The JSON ledger retains the source share counts.
- `costs` holds up to 100 unique `effective` dates. The latest schedule in force at execution supplies separate `BUY` and `SELL` terms. Replace every sample rate with the schedule applicable to the instrument, broker and date. Brokerage, exchange, STT and stamp rates are in basis points of turnover. GST is in basis points of brokerage plus exchange charges. The depository field is a tax-inclusive rupee amount per filled side that day. Each component rounds half up to paise. This simplified model excludes fee caps, slabs, other levies and taxes on gains.

### Session and action rules

| Input | Effect |
| --- | --- |
| `OPEN` | Both sides eligible for a modeled opening fill. |
| `BUY_BLOCKED`, `SELL_BLOCKED`, `RESTRICTED` | Deny purchases, sales or both, respectively. Supply observed bars. |
| `SUSPENDED` | Omit open, close and volume. No fill or new decision. An unpriced holding has null NAV. |
| `LIST`, `DELIST`, `DELISTED` | Admit with fresh history, remove and cancel outstanding orders, or remain unlisted. Omit bars after removal. Unresolved shares stay on the books with no valuation. Resolve them externally. |
| Optional `rename` | Change the ticker at the start of the day while retaining the issuer ID and lot. |
| Optional `split` | Whole-number forward split effective before the open. A value of 2 doubles overnight shares and outstanding order quantities. The replay scales historical prices, volumes and filed share counts for signals only as each split takes effect. Cumulative factors above 10,000 are rejected. |
| Optional `dividend` | Credit rupees per overnight share before the open. The model assumes the same ex-date and payment date on a priced session. Record the amount per pre-split share if both actions coincide. |

### How to read the ledger

The opening attempt uses the prior queued decision, raw open and a whole-share cap based on the **previous traded session's** split-adjusted volume. Current closing volume cannot influence the open. Daily bars cannot establish depth or queue priority. A separate path assumes every attempt fails and independently updates its own holdings, signals and NAV. This scenario can outperform the filled path.

A partially filled or blocked sale retries the remaining shares at the following opening attempt. A failed purchase or unfilled purchase remainder expires. A purchase that exceeds cash including fees is rejected. The first assumed fill, cumulative gross and net losses and completion flag follow each warning. While incomplete, realized figures cover only shares already sold. The first fill is a simulation assumption, never proof of an executable quote.

After the open the desk marks shares at the raw close, with paid costs included in cash and no reserve for hypothetical selling costs. Per-share total return includes the distribution and split. Trend and turnover calculations use split-adjusted history. A session without a quote adds no fabricated bar.

With at least 50 traded bars, the replay uses the desk's peer calculations, holding guard, 20-session breakout and twelve committee rules. This experiment uses a long-term plan with the supplied loss budget, no active trailing rule and no external events, contracts, options or macro series. Missing inputs can prompt abstentions. A flat account queues a purchase on RESEARCH. For this experiment alone, EXIT REVIEW queues a simulated sale. REVIEW or a veto alone leaves the existing holding in place. This single-issuer simulation has no multi-position allocation or portfolio drawdown rule. It does not address full-universe survivorship, rights issues, fractional shares, reverse splits, merger consideration, outstanding dividend receivables or actual delisting settlements.
