# Investment committee · 1.1

Open **Saarthi-Preview.html → Think tank**. Select ARUNA to see a holding without a personal plan, GROVE to inspect unresolved contract evidence or CIRRUS to see a liquidity veto. All sample names and figures are invented.

For personal research, run **Start.cmd → New analysis → Import CSV files**. Select the files together. Start with bars, reference and [timestamped annual filings](FILINGS.md) or legacy fundamentals. Include several profitable companies in each sector and at least two annual statements per company. Supply the date each filing became public. Save dated disclosures in risk_events.csv and use contracts.csv for tenders. After changing My investments, reload the desktop and reopen Think tank. Keep all reports private. They can include your exit conditions and holdings.

## How to read a decision

The first ten rules examine the same as-of snapshot separately. The last two read their findings. They share inputs, so the number of supporting views cannot measure independent agreement. The three optional Ollama opinions have no vote. No API key is needed.

| Review | Evidence and decision |
| --- | --- |
| Value | Compare P/E to the median of at least two profitable, current peers. A 20% discount with positive free cash flow supports further research. A premium over 20% raises caution. This is relative pricing. |
| Growth | Sales growth of at least 10% supports research. A decline raises caution. The prior annual observation must be 270–460 days earlier. |
| Forensic | Positive profit with nonpositive operating cash flow or nonpositive equity blocks entry. Debt/equity above two or negative free cash flow raises caution. These checks apply to operating businesses. Financial businesses use the separate checks below. |
| Macro | The most recent supplied repo change gives a simple easing or tightening signal. Sector sensitivities can differ. |
| Technical | Requires close above the 10-session mean above the 50-session mean for support. Below the short mean raises caution. |
| Institutional | Change in reported institutional ownership. Positive supports, negative cautions. This can reflect share issuance. |
| Trading and disclosures | See [risk rules](PORTFOLIO.md). Flags demand investigation. They cannot identify manipulation. |
| Options | Nearest unexpired same-symbol pair on the report date. Spread above 2%, put minus call skew above 5 points or IV rank above 80 raises caution. Missing measures remain unavailable. |
| Contracts | Unresolved cases block entries. Even matching documents do not imply revenue. |
| History | Matches the current side of the 50-session mean and direction of the 20-session move. Requires ten completed, disjoint ten-session outcomes. Median above 1% supports, below −1% cautions. |
| Devil’s advocate | Lists opposing evidence and repeats the recorded invalidation condition for manual checking. It cannot interpret arbitrary thesis text. |
| Chief risk officer | Enforces pauses, specialist vetoes, missing value/growth/accounts checks, turnover, unresolved contract and holding reviews. The existing simulator applies a 1% capital slot, four positions at most and its drawdown pause. |

**Research** means an unheld name also passed the original screen. **Wait** reflects caution or a failed original screen. **Avoid** reflects a veto. Missing optional evidence stays visible as an abstention. Accounts older than 455 days are excluded. An open personal position is reviewed separately and cannot generate an additional entry. **Exit review** comes from the portfolio guard. No committee action sells shares. An unpriced holding appears in Portfolio without a committee assessment.

A veto blocks new paper signals at the decision close. Already queued fills use the next open. The next close cannot retroactively change that open. Start a fresh paper journal on upgrade and retain prior backups separately. Existing historical simulations, the standalone Portfolio page, Lite reruns and the original bot.py CLI do not run this committee.

## Sector checks

For banks the desk omits industrial debt, operating cash flow and FCFF tests. Nonpositive equity triggers a veto. The forensic reviewer abstains if any of NIM, slippages, gross and net NPA, credit cost, capital adequacy and deposit funding is missing. Lower NIM, capital adequacy or deposit funding, or a rise in any of the four credit risk measures, prompts caution when an annual comparison is available. Check the reported comparison count. These directions are screening assumptions and do not test regulatory compliance. Other recognized financial firms lack a dedicated model and receive a forensic abstention. A peer discount alone gives no financial issuer a supporting vote.

The [investment memo](MEMO.md) shows the fresh screen for held names without position-specific triggers. [Portfolio stress](RISKBOOK.md) shows the aggregate effect of shared exposures. An [active thesis break](MEMO.md#when-a-thesis-changes) from either evidence file blocks new entries and triggers an exit review for priced holdings. A drop in price alone cannot establish a broken thesis.

## Optional context.csv

Use dated evidence that was public by the analysis cutoff. Values below are invented. Replace the source with a document link or identifier. Supply a single latest reported quarter-to-quarter change per issuer and publication date. Use INDIA for the national rate. Inputs are user-supplied and unverified.

```csv
available,symbol,metric,value,source
2025-02-03,INDIA,repo_change_bp,-25,Example policy release
2025-02-04,ARUNA,institution_change_pp,1.3,Example shareholding filing
```

Rate changes expire after 45 days and ownership changes after 120. Future rows are ignored. Duplicate dated metrics, empty sources and impossible ranges are rejected. Quotes and filings must share a consistent split and bonus adjustment basis.

## Forward evidence

[Paired comparison](COMPARISON.md) tracks the screen and the additional committee filter over 10, 252 and 756 sessions. The separate analyst timing diagnostic below starts a new series at committee version 1.1.

Scheduled daily runs use prior dated reports in private/briefings. Cloud runs use the previous stored report in the same paper or research stream. Keep one consistent universe and one run per session. Use separate folders for new experiments. Demo, unverified and ad hoc desktop runs cannot build a scorecard.

For each security freeze the views at a close and wait ten trading sessions. Compare that close with the tenth subsequent close. Then start the next observation. Missing symbols, missing start dates or changed starting prices discard the pending case and increment the skipped count. Persisted reports retain the latest 100 directional misses.

Support is tested against a positive return. Caution and veto are tested against a flat or negative return. Mixed and abstaining views are excluded. A rally after a veto is a directional miss even when the veto was prudent. These diagnostics do not measure actual execution, fraud, tax, dividends, fees or slippage.

Results are grouped by reviewer, stance and whether the stock started above or at its 50-session mean versus below. After 30 prior results per group, estimate the next up rate as (up + 1)/(count + 2). The displayed Brier score averages squared probability errors only on subsequent cases. Lower is better. Symbols can move together. There is no independently validated weighting, automatic retraining or proven trading edge. The old 12-stock study measured different rules.
