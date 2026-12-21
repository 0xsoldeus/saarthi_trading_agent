# Point-in-time annual accounts

Supply `filings.csv` alongside your price files. Each row contains one complete annual statement revision. Preserve earlier rows when an issuer corrects its accounts. Use the exchange dissemination timestamp for publication and your own ingestion log for first receipt. The [NSE financial results page](https://www.nseindia.com/companies-listing/corporate-filings-financial-results?symbol=MAHSCOOTER&tabIndex=equity) is an example of where to check publication records.

The desk accepts the older `fundamentals.csv` format separately. Its date means the first usable session. A date alone cannot establish publication, ingestion or revision history. Supply only one of the two files per analysis.

## Which revision reaches a report?

The desktop cutoff is 17:45 IST on the requested session, or the run time for an earlier same-day report. Timestamps at the exact cutoff count.

The desktop, daily scheduler and cloud worker apply this same cutoff to contract timestamps and RSS publication times. RSS headlines remain unverified. An item's publication time alone cannot prove when the feed first carried it. The original `bot.py` CLI retains its date-only RSS filter. For manually imported events, record the first session when each item could be used.

- **Live** requires both `published_at` and `first_seen_at` at or before the cutoff. Missing receipt logs on published records stop the import.
- **Publication reconstruction** allows a blank `first_seen_at` and assumes immediate receipt for that row. Known receipt times still apply. An assumed row retains a null receipt, records `availability_mode` as `publication` and uses publication as `available_at`. The report labels the reconstruction. Paper advancement is disabled for this mode.

Among eligible revisions for the same symbol and period, the latest **publication** wins. A delayed download of the original filing cannot displace a correction. Duplicate revision IDs and tied publication times for the same symbol and period fail validation. The latest period supplies the current accounts. Growth comparisons and the 455-day age check use period ends. A correction to an old period does not make the accounts current again.

### Two revisions of one year

The following synthetic CSV uses the required columns. The two example hashes cover the UTF-8 text in the source column without a trailing newline. For real documents, hash the original file bytes.

```csv
period_end,published_at,first_seen_at,revision_id,source_hash,symbol,sector,sales_cr,profit_cr,cfo_cr,capex_cr,debt_cr,equity_cr,ebit_cr,shares_cr,source
2025-03-31,2025-05-15T18:05:00+05:30,2025-05-15T18:06:00+05:30,r1,c09d21a37b7771144a540961c6c5710d856fdbc0ac0d298ec00602e9fca79e62,TEST,Industrial,240,18,24,8,45,95,33,5,Synthetic annual filing
2025-03-31,2025-05-16T17:35:00+05:30,2025-05-16T17:46:00+05:30,r2,61c97de7934d8c0acaa2e667e76a87cc8cf1fe88e779a50ae4cdf02e1f9d94ff,TEST,Industrial,240,-7,24,8,45,95,8,5,Synthetic correction
```

| Report at 17:45 IST | What the desk can use | Profit in ₹ crore |
| --- | --- | ---: |
| 15 May 2025 | Neither record. The first release is at 18:05. | — |
| 16 May 2025 | r1. The correction arrives one minute after cutoff. | 18 |
| 19 May 2025 | r2. The correction is now in hand. | −7 |

Replaying 16 May with both revisions still selects r1. The exported JSON includes the selected `revisions` and the cutoff. The input manifest hashes the entire CSV, so appending records can change the manifest and run ID. Keep original source documents, ingestion logs, all CSV versions and frozen reports. The desk checks the format of the supplied SHA-256 digest. It cannot authenticate the document, a backdated ingestion timestamp or a changed input row.

## Field guide

Use ISO dates and offset-aware timestamps such as `2025-05-15T18:05:00+05:30` or `2025-05-15T12:35:00Z`. The report normalizes timestamps to Indian Standard Time. Use a distinct revision identifier per symbol and period, a 64-character hexadecimal SHA-256 digest, and the filing URL or a traceable document identifier in `source`. Publication must follow or coincide with period end. Receipt must follow or coincide with publication.

Use consistent annual accounting periods and consolidation terms, crore rupees and crore diluted shares. Report positive sales and shares, and nonnegative debt and capex spend. The template appends optional fields in the order below. Blank optional entries mean unknown.

| Fields | Units and interpretation |
| --- | --- |
| `cash_cr`, `working_capital_cr` | ₹ crore. Cash must be nonnegative. Operating working capital may be negative. |
| `maintenance_capex_cr`, `expansion_capex_cr` | Nonnegative spend in ₹ crore. When both are supplied they must reconcile to total capex within ₹0.01 crore. |
| `nim_pct`, `slippages_pct`, `gnpa_pct`, `nnpa_pct` | Bank net interest margin, slippage ratio, gross and net nonperforming asset ratios. Use 3.5 for 3.5%. |
| `credit_cost_pct`, `capital_adequacy_pct`, `deposit_funding_pct` | Bank credit cost, capital adequacy ratio and share of funding from deposits, in percent. Use the same definitions across years. |

For direct Python use, `filings.select(rows, filings.cutoff('2025-05-16'))` returns one row per issuer and period, sorted by symbol and period end. Set `mode='publication'` only for labeled reconstruction. Run `python3 -m unittest -v test_filings` to check both timestamps, revisions and sector inputs.
