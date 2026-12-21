# SAARTHI 1.1

**An end-of-day research desk for Indian equities, index options and personal portfolios.**

SAARTHI helps answer three questions after a trading session. Which companies deserve a closer look? What evidence challenges the investment thesis? Which existing holdings need attention? A 12-member investment committee records its reasoning, flags missing evidence and can veto new paper entries. You can inspect each decision in a browser and follow how the opinions perform over time.

The desktop runs locally with Python 3.11+ and the standard library. The optional cloud worker can publish scheduled reports and send aggregate alerts. **There is no live order interface.** A review can arrive after a loss. The historical price strategy lost 0.48% in the bundled study, and the full committee has no established return record.

[Investment memo](MEMO.md) · [Decision replay](REPLAY.md) · [Point-in-time filings](FILINGS.md) · [Portfolio stress](RISKBOOK.md) · [Committee comparison](COMPARISON.md) · [Options quotes](QUOTES.md)

[Quick start](#quick-start) · [Architecture](#architecture) · [Committee](#investment-committee) · [Data formats](#data-formats) · [Portfolio](#portfolio-reviews) · [Options](#options-lab) · [Results](#historical-results) · [Automation](#automation-and-cloud) · [Testing](#testing-and-reproduction)

## Quick start

### Choose an edition

Download the repository ZIP from **Code → Download ZIP** and extract it into a private, writable directory. Open HTML files locally. GitHub's file viewer shows their source.

| Goal | Entry point | What runs |
| --- | --- | --- |
| Trace an exit after a price gap | [replay.py](replay.py) or **Decision replay** | One simulated equity, timed evidence, restrictions, cost schedules, corporate actions and a no-fill stress case |
| Inspect a committee decision | [Saarthi-Preview.html](Saarthi-Preview.html) | Interactive frozen report with synthetic companies, accounts, prices and options |
| Try a breakout on your own prices | [Saarthi-Lite.html](Saarthi-Lite.html) | Browser-only CSV import and price simulation. Rerunning clears the saved committee and portfolio reviews |
| Keep a personal ledger | [Portfolio.html](Portfolio.html) | Local purchases, sales, plans, manually recorded closes and temporary CSV marks |
| Research your own universe | [Start.cmd](Start.cmd) or [launch.py](launch.py) | Full desk, data checks, committee, portfolio, scenario analysis and forward paper journal |
| Generate scheduled reports | [daily.py](daily.py) or [cloud/worker.py](cloud/worker.py) | Dated reports, analyst history, paired forward comparisons and optional paper advancement |
| Reproduce the original command-line research | [bot.py](bot.py) | Earlier price, event and options workflow. See [CLI.md](CLI.md) for its separate scope |

### Explore a decision in two minutes

1. Open **Saarthi-Preview.html → Investment memo**. Select **ARUNA**. Compare the ₹133.27 close to the three estimated values. With other base inputs fixed, the price implies 13.93% sales growth at a 12.07% EBIT margin, or a 15.29% margin at 8% growth. Read the sensitivity and dated pledge disclosure.
2. Select **HELIO**. A customer loss challenges the thesis even though the price exceeds average cost. Open **Portfolio** to see the shared customer exposure. For **DELTAR**, compare the contract award, executable work, recognized revenue and collections.
3. Open **Think tank** and select **GROVE** for an unresolved contract veto or **CIRRUS** for thin trading. Use **Opportunities** to return to the committee and **Risk centre** to inspect data issues.
4. Open **Decision replay**. Select 13–15 May to trace the ₹475 warning, rejected sale and ₹440 simulated fill. Inspect the unchanged NAV across the 20 May split and the restatement on 22 May. This exercise uses its own issuer and dates.
5. Open **Backtests** for the separate price-only experiment. Checked scheduled reports also show the paired forward comparison.

These issuers are fictional. The demonstration needs no account, network connection or model.

### Run the full desk

On Windows, double-click **Start.cmd** or run the following from the extracted directory.

```powershell
py -3 --version
py -3 launch.py
```

On Linux or macOS, run the following.

```bash
python3 --version
python3 launch.py
```

The launcher opens a browser on a random port at `127.0.0.1`. If the browser stays closed, copy the URL printed in the terminal. Keep the terminal open. Stop with **Ctrl+C**. Use one running copy and one editing tab.

1. Select **New analysis → Import CSV files**. Download the templates under **Data & settings**.
2. Choose the complete input set together. Begin with `bars.csv`, an independently obtained `reference.csv` and [`filings.csv`](FILINGS.md) or legacy `fundamentals.csv`. Include a session calendar if the built-in calendar does not cover the interval.
3. Set the last completed trading date and select **Start analysis**. For the current day, the Python analysis requires 17:00 IST or later. The report cutoff is 17:45 IST or the actual start time if earlier.
4. Check the report date and **Risk centre** before reading **Opportunities**. One price source permits diagnostics only. A failed refresh can leave the previous report visible.
5. Open **My investments** to record holdings. Reload the desk after edits. Use **Export JSON** for a private analysis snapshot and **Save portfolio.json** for a separate ledger backup.

For an upgrade, archive the previous installation and its private data first. Keep earlier paper experiments separate. The updated committee rules start a new version of the analyst scorecard. Archive old reports before changing versions. Restore the personal ledger only after backing up both copies.

### Trace the decision and the accounting

Run `python3 replay.py` to print the synthetic ten-session ledger. In the full desktop, **Decision replay → Download example JSON** gives you a scenario to edit and import. **Export replay JSON** includes the selected revisions and all twelve views at each priced review. The scenario never updates the live desk analysis, personal holdings or paper state.

The sale in this example loses ₹6,000 before charges, 240% of the ₹2,500 budget. Illustrative charges add ₹74.58. Daily opening prices cannot establish available liquidity. [Decision replay](REPLAY.md) caps fills using prior volume and also models zero fills. The dated cost and corporate-action logic applies to this one-equity experiment. The existing multi-equity price study and paper journal retain their original fill and flat-cost assumptions. Reconcile their price and share basis separately. No bundled universe establishes historical listing completeness.

### Interpret an investment memo

The [memo](MEMO.md) uses a five-year discounted cash flow model with separate growth and margin solves. Load your own assumptions in `valuation.csv`. Defaults are illustrative. **WAIT IN CASH** is a valid fresh-capital conclusion. The memo can disagree with a paper entry because the committee and paper simulation keep their existing roles. The memo neither queues orders nor instructs you to sell an existing position.

The history shows up to five statements, including capital returns, cash conversion and dilution. Bank checks use asset quality, funding and capital measures. The industrial DCF is withheld for financial issuers. Add dated governance facts, original HTTPS documents, thesis changes or a competing use of funds in `disclosures.csv`. A documented break remains active until a documented restoration. For dated open lots, compare the accounts available at the last covered session before purchase to the current revision. Average cost alone cannot establish a purchase date.

## Architecture

```mermaid
flowchart TD
    A["CSV and authorized data adapters"] --> B["Session and source checks"]
    B --> C["Equity and options calculations"]
    B --> D["Dated filings and contracts"]
    C --> E["Price-only replay"]
    C --> F["Current research screen"]
    D --> F
    G["Personal ledger"] --> H["Holding and disclosure checks"]
    F --> H
    H --> I["12-member committee"]
    I --> J["Research report"]
    I --> O["Company memo"]
    D --> O
    O --> J
    H --> Q["Portfolio stress in INR"]
    Q --> J
    J --> R["Paired forward comparison"]
    I --> K["New paper entry gate"]
    E --> J
    K --> L["Next-open simulation"]
    J --> M["Desktop or scheduled archive"]
    M --> N["Forward analyst history"]
```

The replay asks how a fixed price rule would have behaved. The current screen considers the evidence available at the report cutoff. The forward journal records prospective simulated decisions. Changing a filing today cannot establish what the committee would have known years ago.

### Source map

| Component | Implementation |
| --- | --- |
| Desktop and browser | [launch.py](launch.py) serves the local HTTP API. [desk.html](desk.html) renders thirteen views. [desk.py](desk.py) coordinates research, settings, valuation, lots and paper state. |
| Public data and imports | [inputs.py](inputs.py) reads files, hashes inputs and handles RSS and local OpenAlgo history. [upstox_data.py](upstox_data.py) reads broker history and captures option quotes. |
| Market research | [bot.py](bot.py) assembles the underlying report. [engine.py](engine.py) implements market validation, screening, replay, Black–Scholes calculations and straddle marks. |
| Evidence and holdings | [evidence.py](evidence.py) checks calendars, reference data and contracts. [guard.py](guard.py) reconstructs positions and applies dated warnings. [thesis.py](thesis.py) resolves dated thesis changes for the guard and memo. |
| Research and accounting | [filings.py](filings.py) selects revisions. [memo.py](memo.py) values issuers. [riskbook.py](riskbook.py) stresses shared exposures. [replay.py](replay.py) simulates one issuer. [comparison.py](comparison.py) tracks paired decisions. |
| Committee | [council.py](council.py) evaluates each symbol, applies vetoes and scores matured observations. [COMMITTEE.md](COMMITTEE.md) gives the decision rules. |
| Offline distribution | [build_preview.py](build_preview.py) embeds the sample report. [build_lite.py](build_lite.py) adds [lite.js](lite.js) for offline replays. [Portfolio.html](Portfolio.html) also serves as the desktop ledger. |
| Operations | [daily.py](daily.py) writes local reports. [cloud/](cloud/) contains the worker, Compose stack, monitoring, infrastructure and recovery scripts. |

## Investment committee

Ten specialists examine the same dated snapshot. The devil's advocate challenges their findings and the chief risk officer applies entry controls. These are deterministic rules with shared inputs. A count of positive views is not a probability of profit.

| Member | Method | What changes the decision |
| --- | --- | --- |
| 1. Value investor | Compare current P/E with the median of at least two other profitable, current sector peers | At least 20% below peers with positive free cash flow supports research. More than 20% above raises caution. |
| 2. Growth investor | Compare annual sales with the most recent annual observation 270–460 days earlier | Growth of at least 10% supports research. Falling sales raise caution. |
| 3. Forensic accountant | Use sector checks for financial firms and compare cash and leverage for operating firms | For operating firms, positive profit with nonpositive operating cash, or nonpositive equity, triggers a veto. Negative free cash flow or debt/equity above two raises caution. |
| 4. Macroeconomist | Read the supplied repo-rate change, valid for 45 days | Easing supports research and tightening raises caution. Sector-specific effects require judgment. |
| 5. Technical analyst | Compare the close and 10- and 50-session means | Close above the short mean above the long mean supports research. A close below the short mean raises caution. |
| 6. Institutional analyst | Read a dated quarterly ownership change, valid for 120 days | An increase supports research. A decrease raises caution. Check dilution separately. |
| 7. Trading and disclosure investigator | Combine unusual price, turnover and volume with dated events | A hard flag blocks entry. Review the underlying records before inferring misconduct. |
| 8. Options strategist | Use the nearest unexpired pair for the same symbol and day | Spread above 2%, put–call skew above five percentage points or IV rank above 80 raises caution. Index data cannot substitute for a stock's own chain. |
| 9. Government and corporate intelligence | Reconcile award and company filing records | Unresolved contract evidence blocks entry. A matched amount is not booked revenue. |
| 10. Market historian | Find earlier periods with the same side of the 50-session mean and direction of the 20-session move | Require ten completed, disjoint ten-session observations. Median above 1% supports research and below −1% raises caution. |
| 11. Devil's advocate | Collect conflicting views and display the recorded thesis failure condition or a ten-day price comparison | Prompts a human challenge. Free-text theses require human interpretation. |
| 12. Chief risk officer | Check specialist vetoes, incomplete core evidence, liquidity, holding reviews, contract issues and pauses | Can block a new paper entry regardless of the number of supporting views. |

**Reading the verdict.** A specialist can return **SUPPORT**, **MIXED**, **CAUTION**, **VETO** or **ABSTAIN**. Optional gaps remain visible. Missing valuation, growth or forensic evidence blocks new positions, including cases with too few peers. The final decision depends on whether the symbol is held.

| New opportunity | Existing holding |
| --- | --- |
| **RESEARCH** passed the original screen and committee gates. Paper settings still apply. | **MONITOR** means no current review trigger. |
| **WAIT** indicates caution or a failed original screen. | **REVIEW** means inspect the stated risk or missing information. |
| **AVOID** indicates an entry veto. | **EXIT REVIEW** prioritizes a guard alert for human assessment. |

The desk can show **HOLD BACK** in the underlying screen alongside a more specific committee verdict. Holdings without prices appear separately in Portfolio. A personal holding cannot generate an additional committee-approved entry.

### Optional local language model

The built-in question shortcuts work without a model. An optional Ollama request goes to `127.0.0.1:11434/api/generate` with the selected price, screen, numeric accounts, contract statuses, pause state and question. The three optional reviews reuse one installed model with different prompts. They have no vote, tools or order privileges. Verify that your own model service runs offline and omit sensitive information from questions.

## Data formats

Use UTF-8 CSV, ISO dates (`YYYY-MM-DD`), decimal points, plain numbers without thousands separators, and consistent uppercase symbols. Prices and charges use INR. Volumes are shares. Use publication dates and the first session when evidence could actually have been used. Historical revisions, splits, bonuses, dividends, mergers and symbol changes require reconciliation before import.

| Filename | Exact header |
| --- | --- |
| `bars.csv`, `reference.csv` | `date,symbol,open,close,volume` |
| `sessions.csv` | `date` |
| `benchmark.csv` | `date,close` |
| `fundamentals.csv` | `date,symbol,sector,sales_cr,profit_cr,cfo_cr,capex_cr,debt_cr,equity_cr,ebit_cr,shares_cr,source` |
| [`filings.csv`](FILINGS.md) | `period_end,published_at,first_seen_at,revision_id,source_hash,symbol,sector,sales_cr,profit_cr,cfo_cr,capex_cr,debt_cr,equity_cr,ebit_cr,shares_cr,source,cash_cr,working_capital_cr,maintenance_capex_cr,expansion_capex_cr,nim_pct,slippages_pct,gnpa_pct,nnpa_pct,credit_cost_pct,capital_adequacy_pct,deposit_funding_pct` |
| [`valuation.csv`](MEMO.md) | `available,symbol,case,growth,margin,wacc,terminal,reinvest,tax` |
| [`disclosures.csv`](MEMO.md) | `available,symbol,kind,fact,source,assumption` |
| [`exposures.csv`](RISKBOOK.md) | `available,symbol,kind,tag,active,source` |
| `holdings.csv` | `symbol,quantity,average_cost` |
| `trades.csv` | `date,symbol,side,quantity,price,charges` |
| `context.csv` | `available,symbol,metric,value,source` |
| `risk_events.csv` | `available,symbol,kind,source` |
| `events.csv` | `date,symbol,kind,title,source` |
| `contracts.csv` | `case_id,symbol,stage,available_at,crore,url` |
| `options.csv` | `date,expiry,symbol,spot,strike,side,lot,bid,ask,rate,quoted_at,observed_at,bid_size,ask_size` |
| `pkscreener.csv` | `date,Stock` |

Use **one** accounts format. [Timestamped filings](FILINGS.md) carry a period end, exchange publication time, first receipt time, revision ID and document digest. Columns after `source` are optional. Preserve older versions. The desktop can explicitly reconstruct missing receipt times from publication, labels that assumption and disables paper advancement for the reconstruction. Scheduled runs require logged receipts for timestamped filings. The legacy file uses the first usable session and cannot prove intraday availability. For all day-only inputs, move late information to its first usable session.

### Market data checks

- Supply at least 65 aligned sessions for every equity. Open, close and volume must be positive. Duplicate bars, future bars, gaps longer than seven calendar days and a last date different from the requested date fail validation.
- Reference data must cover every symbol and session. The price tolerance is approximately ₹0.05. Volume must match exactly. An overnight opening gap of 20% or more in either direction prompts an adjustment check. Never copy the primary file into the reference file to clear the check.
- The built-in calendar covers **2025–2026**. For other periods or special sessions, supply a complete sorted, unique `sessions.csv`. Cloud scheduling uses `cloud/runtime/data/calendar.csv` and needs coverage beyond the latest run.
- Benchmark closes must cover the same dates. PKScreener imports require a bare ticker and the report date. Matches are annotations. No PKScreener code runs inside SAARTHI.

### Annual statements and context

Use crore rupees for monetary statement fields, crore shares for diluted shares, positive capex spend and interest-bearing debt. The latest statement available at the cutoff is used. The desk treats accounts older than 455 days as stale.

| Measure | Calculation |
| --- | --- |
| Free cash flow | Operating cash flow − capex |
| P/E | Close × shares in crores ÷ positive profit in crores |
| Free cash flow yield | 100 × free cash flow ÷ (close × shares in crores) |
| Debt/equity | Debt ÷ positive equity |
| ROCE proxy | 100 × EBIT ÷ (ending debt + equity), when the denominator is positive |

These simplified comparisons can mislead for financial institutions or inconsistent reporting periods. The source field identifies the submitted evidence. The program does not authenticate the filing.

Example `context.csv` rows with invented values follow. Use basis points for the latest national rate change and percentage points for the issuer's ownership change.

```csv
available,symbol,metric,value,source
2025-02-03,INDIA,repo_change_bp,-25,Example policy decision
2025-02-04,ARUNA,institution_change_pp,1.3,Example shareholding filing
```

### Tender and disclosure evidence

A tender notice names an opportunity. Establishing a beneficiary requires more evidence. Group records by `case_id`, supply HTTPS document URLs and use timestamps with an explicit offset such as `2025-03-28T19:46:00+05:30`. Each case uses records available by the cutoff.

A **DOCUMENTS MATCH** result requires an award and a filing, distinct document URLs, a consistent company and a matching positive amount. Cancellation, amendment, conflict, missing evidence or questionable documents require separate review. Different URLs alone cannot prove independence. See the [HAL case study](HAL-Study.html) and [input records](example/contracts.csv) for a dated example.

Use `NOTICE`, `AWARD`, `FILING`, `RESULT`, `CANCELLED` or `UNVERIFIED` in the event inbox. Contract stages also support `AMENDMENT` and exclude `RESULT` and `UNVERIFIED`. Mapped events within three calendar days of the cutoff hold back new candidates. Trusted RSS 2.0 feeds can provide unverified headlines. The software does not crawl every tender portal, authenticate private-company claims or maintain a complete historical archive.

## Portfolio reviews

Open **My investments → Purchase** and record the date, symbol, shares, execution price and total fees. Choose **Swing** or **Long term**. Write why you bought, what would invalidate that thesis and when to revisit it. Enter a rupee loss budget for the position and a trailing decline percentage.

### Worked example

Suppose you buy 100 shares at ₹500 with a ₹2,500 position budget. Ignoring fees, cost is ₹50,000. Assume no other warning applies.

| Closing price | Open profit or loss | Budget consumed | Budget signal |
| --- | ---: | ---: | --- |
| ₹510 | +₹1,000 | 0% | Within budget |
| ₹490 | −₹1,000 | 40% | Within budget |
| ₹480 | −₹2,000 | 80% | Review |
| ₹475 | −₹2,500 | 100% | Exit review |
| ₹460 | −₹4,000 | 160% | Exit review, budget exceeded |

The calculation is `100 × max(0, −open P&L) / position budget`. Realized losses are excluded. The trailing review line uses the highest covered close since the latest purchase or plan, multiplied by `1 − trail/100`. Updating the plan resets the peak window. A swing position at or below that line receives an exit review. A long-term position receives a review unless another urgent condition applies.

A purchase adds a lot. A sale consumes the oldest available shares first (FIFO), with acquisition fees in cost and selling fees deducted from proceeds. Partial sales preserve remaining lots. Sales exceeding available shares are rejected. The imported trade book requires chronological `BUY` and `SELL` rows. If both holdings and trades are supplied, share counts must agree.

### Shared risks

**Portfolio → Portfolio stress** reprices the active book under a 10% overnight gap and a 20% sell-off with half the volume. The desk estimates exit time at 5% of median 20-session volume. Use `exposures.csv` to group tickers by customer or refinancing risk. Sector groups come from annual accounts. The [stress guide](RISKBOOK.md) explains group shocks, per-holding losses, missing marks and overlapping exposures.

### Where records live

| Workflow | Storage and update behavior |
| --- | --- |
| Standalone ledger | Browser storage tied to that browser and file location. Use **Save portfolio.json** after edits. Manual marks persist in the ledger. Temporary price CSVs need reapplying after refresh. |
| Desktop and local scheduled reports | `private/portfolio.json`. Close the desk before copying in an exported backup. The Python review uses market closes from the analysis. Manual marks cannot clear price verification. |
| Cloud | Transfer the ledger privately to `cloud/runtime/data/portfolio.json` before the session run. Replace it after changes. There is no automatic synchronization. |
| Imported holdings | The holdings and trade tables remain separate. A personal ledger takes priority in the review panel. Do not add the two displays together. |

Back up before replacing any ledger. Browser storage, desktop files, cached inputs and exported reports can contain unencrypted financial details. Unpriced positions are explicitly flagged. Corporate actions, dividends, more than one account, derivatives positions, capital-gains tax and ITR preparation require separate handling. See [PORTFOLIO.md](PORTFOLIO.md).

### Trading and disclosure warnings

The guard checks a rise of at least 30% over 20 sessions accompanied by volume at least three times the previous 20-session median. It also flags unusual activity in shares with mean turnover below ₹5 crore and failed breakouts that close back below the prior high after a decline of at least 3% from the breakout close.

The disclosure window includes the report date and the previous 30 calendar days. Use `risk_events.csv` with a publication date and source.

- `AUDITOR_EXIT`, `DEFAULT`, `THESIS_BROKEN` and `CONTRACT_LOSS` trigger urgent review for affected holdings.
- A [documented restoration](MEMO.md#when-a-thesis-changes) in `disclosures.csv` clears earlier thesis breaks from either file. Breaks in that file persist until restoration. Other alerts keep their own rules.
- `ASM` and `GSM` flag reported exchange surveillance. `PROMOTION` combined with unusual activity or promoter selling, and `PLEDGE_RISE` combined with `PROMOTER_SALE`, prompt additional investigation.
- `RESULT_MISS` supplies dated context. Review unresolved problems manually after the window expires.

A warning is a reason to examine evidence. Neither a flag nor its absence establishes whether manipulation occurred. [Case notes](risk_cases.json) are separate from the quantitative study.

## Swing research and simulation

The defaults are ₹100,000 initial capital, a 20-session breakout, 20 basis points per side and a 3% closing drawdown pause. The desk accepts ₹1,000 to ₹10 billion, 10-, 20- or 40-session windows, positive fees up to 200 basis points per side and a positive pause threshold up to 5%.

1. At the close, require a price strictly above the preceding window's highest close and above the current 50-session mean. Require 20-session average close × volume of at least ₹5 crore.
2. Rank qualifying symbols by descending distance above the 50-session mean, then ticker. Use one cash pool, at most four slots and 1% of **initial** capital per slot. That is a purchase allocation, not a loss guarantee.
3. Size whole shares as `floor(slot / (decision close × (1 + fee)))`, where `fee = bps / 10,000`. Simulate a fill at the following open. Cancel an unaffordable fill without replacing it using knowledge of that open.
4. A close below the current ten-session mean queues an exit. Mark holdings at closing prices less estimated selling costs. Compute drawdown against peak net asset value (NAV). A drawdown pause blocks further entries and attempts exits on the following open.

Cash earns zero. The stress run doubles costs. Neither run models order queues, partial fills, impact, locked circuits or a complete fee schedule. The desktop benchmark chart uses a fixed initial 4% allocation to the imported index and 96% cash. It does not match realized exposure.

**Walk-forward panel.** After a 50-session warm-up, the desk tests segments of up to 40 sessions and drops tails shorter than 20. It starts each segment flat. Early segments use the 20-session rule. Once the start index reaches 110, prior ending NAV selects among the three windows. These segment results are separate experiments.

**Forward journal.** Use **Portfolio → Record** on consecutive checked sessions. The previous close's queued decisions settle at the current open before today's close is assessed. New entries require both a screen match and committee clearance. A later veto cannot undo an earlier fill. Repeated dates do not advance the journal. Parameters lock on first use. Desktop, scheduled and cloud journals are separate.

## Options lab

This is a [quote lab](QUOTES.md). Timed data requires the four trailing timestamp and size fields, a common capture time, quotes no more than 60 seconds old and within two seconds of one another, and at least two paired strikes. The desk checks the intersection of put–call parity ranges before fitting IV on the inferred forward. The older ten-column format remains available as a separate, unverified diagnostic. There is no settlement or realized strategy P&L.

Use paired European index calls and puts, positive bid and ask quotes, the actual lot size and an annual decimal interest rate from 0 to 0.30. For example, 0.06 means 6%. Each symbol, observation date and expiry must share one spot, rate and lot. Expiry must follow the observation date.

| Output | Implementation and limits |
| --- | --- |
| Implied volatility (IV) | Fit midpoint premiums with calendar days divided by 365. Use the nearest pair within 2% of the inferred forward, or spot with zero dividends for untimed data. |
| Greeks | Add call and put delta, gamma and vega for a long at-the-money (ATM) straddle and multiply by lot size. Vega uses one volatility percentage point. |
| IV rank and percentile | Use 252 previous observations for the same symbol and days to expiry. Rank scales against the prior minimum and maximum and can leave the 0–100 range. Percentile counts strictly lower observations. Insufficient or flat history gives a blank. |
| Skew | Nearest 25-delta put IV minus call IV in percentage points. Each wing must be within five delta points. No interpolation. |
| [Expiry probabilities](QUOTES.md#expiry-probabilities) | Compare one-lot cost and risk-neutral probability of a positive expiry payoff for the selected legs at midpoint, ask and ask plus total fees. The chart and break-evens use ask plus fees. These estimates cannot predict real-world win rates. |
| Gamma proxy | Long-pair gamma × spot² × 0.01. This describes one lot. It cannot measure dealer positioning. |
| Straddle marks | Compare both opening asks with both bids on the next observed date at the same strike, expiry and lot. Timed marks also require displayed size for both legs. An unavailable comparable pair has no P&L. Overlapping observations are not a portfolio return series. |
| Variance comparison | Subtract annualized realized variance from opening IV squared in percentage-point units. Require an expiry-date spot from a still-live chain, at least six observations and no interval over four days. |

The desk retains up to 200 recent comparable marks and 200 variance comparisons. The engine does not settle expired positions, calculate SPAN margin, manage short-option risk or execute multi-leg trades. Missing observations can bias results.

## Historical results

The stored [validation data](validation.json) covers 12 selected equities, 1,482 aligned sessions and 17,784 rows beginning in January 2016. The full price-only test ran from 15 March 2016 through 31 December 2021 after warm-up. The following are cumulative portfolio outcomes, not annualized returns.

| Cost per side | Net return | Passive comparison | Worst drawdown | Closed trades | Winning trades |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20 bps | −0.4823% | +7.6221% | −1.326% | 294 | 34.01% |
| 40 bps | −1.5178% | +7.5758% | −2.229% | 296 | 30.41% |

The study comparison buys a fractional, equal-weight 4% sleeve of the same shares and charges the same per-side cost. Mean strategy exposure at 20 bps was only 1.3781%. The selected universe, low exposure, whole-share constraints and survivorship bias limit interpretation. See [Validation.html](Validation.html) for sensitivity tests.

**Warning diagnostic.** In [17,412 overlapping stock-day windows](warning_study.json), 77 price warnings preceded 21 qualifying declines. A decline meant at least one of the following ten closes was 5% or more below the next open. Another 3,158 qualifying windows went unflagged. Precision was 27.27% and recall was 0.66%. That result is too weak to justify relying on these flags for loss prevention. The data carries no manipulation labels.

### How the committee is evaluated

**Backtests → Screen vs committee** compares frozen unheld opportunities over 10, 252 and 756 sessions. Each arm reserves the same independent slot. The report separates entry exposure, estimated fees, net results, losses avoided, gains forgone and skipped cases. [Read the methodology](COMPARISON.md) before interpreting the figures. Price outcomes alone cannot establish that a business thesis held up. The first checked decisions on each date remain frozen across scheduled reruns.

**Analyst timing history** remains a separate ten-session diagnostic.

Checked scheduled reports freeze each security's views and compare its close ten sessions later. The next observation starts once the prior window matures. Missing symbols, missing starting dates or revised starting closes increment the skip count. The latest 100 directional misses are kept.

Support is scored against a positive close return. Caution and veto are scored against a flat or negative return. Mixed views and abstentions are excluded. A rally after a prudent risk veto still counts as a directional miss. Reports group results by analyst, stance and starting trend relative to the 50-session mean.

After 30 previously matured cases in a group, the estimate for the next batch is `(prior up outcomes + 1) / (prior cases + 2)`. The Brier score averages the squared difference between this estimate and the subsequent binary result. Lower is better. Demo and ad hoc interactive runs do not train a scorecard. The score does not change analyst weights or approve trades automatically.

## Automation and cloud

### Local scheduling

**Data & settings → Enable folder refresh** checks the data folder on weekdays after 17:15 IST while the browser stays awake. It can replace the last saved import. It does not advance the paper journal.

For unattended analysis, schedule Python from the repository root on completed trading days after 17:15 IST. Populate `data/` first. On Windows use Task Scheduler with the project directory as **Start in**.

```powershell
py -3 daily.py
```

Optional flags include `--broker` for OpenAlgo history plus Upstox reference data, `--feeds` for configured RSS and `--advance` for the separate daily paper journal. Inspect `private/daily-status.txt`, `private/briefings/` and `private/daily-journal.json`. Keep the dated JSON reports for scorecard continuity. A stale `private/daily.lock` should only be removed after confirming the previous process has stopped.

### Optional data connections

| Integration | Configuration |
| --- | --- |
| OpenAlgo | Set `OPENALGO_APIKEY` for the process. The history adapter contacts the local service at `127.0.0.1:5000/api/v1/history` for daily NSE bars. |
| Upstox | Set `UPSTOX_TOKEN` for local reads. Supply `data/mapping.json` mapping symbols to verified instrument keys. The client also supports NIFTY option snapshots. Check expiry, timestamp, multiplier and session independently. |
| RSS | Review [data/feeds.example.json](data/feeds.example.json) and edit `data/feeds.json`. Use only trusted, permitted sources. Cloud feeds also require allowed hostnames. |
| PKScreener | Import a dated normalized CSV. There is no bundled scanner or Telegram trading bot. |

Use authorized data and the least privileged credentials available. Authentication, provider access, data licenses, VM capacity and charges are external dependencies. The local demo requires none of them. No scheduler, broker login or paid subscription is created by running the desk.

### Try the worker locally

On Linux, run from a clean checkout without `PGHOST` or an existing runtime. This initializes a private demo configuration and uses SQLite.

```bash
python3 cloud/bootstrap.py
python3 -m cloud.worker once
python3 -m cloud.worker verify
```

Open `cloud/runtime/reports/latest.html`. Repeating the same mode and IST date returns the stored result. The worker chains report checksums with SHA-256. Verification detects inconsistent history, subject to the integrity of the database and host. It does not provide an externally anchored, immutable audit log.

### Hosted operation

[Cloud deployment and recovery](cloud/README.md) covers [Oracle Cloud Terraform](cloud/terraform/main.tf), [Docker Compose](cloud/compose.yaml), the SSH tunnel, backups and optional receivers. Review the plan and cost before provisioning anything. The template targets an Ampere A1 Flex instance. The Docker worker uses PostgreSQL 16 and psycopg. Keep one worker instance.

| Service | Responsibility |
| --- | --- |
| Python worker | Read `cloud/runtime/config.json`. Choose `demo`, `files` or `upstox`. On regular research sessions the worker becomes due at 17:45 IST. Optional NIFTY capture runs during 15:15–15:24 IST. |
| PostgreSQL | Store ordered report packets and paper state in transactions. Paper and research histories use separate session keys. |
| Prometheus | Scrape aggregate `saarthi_` metrics from `/metrics` on worker port 9108. The worker also serves `/health`. |
| Grafana | Seven dashboards cover market breadth, opportunities, options, paper positions, replay, system health and position reviews. Access port 3000 through an SSH tunnel. |
| Alertmanager | Route health, stale report, storage, pause, exit-review and missing-price alerts. The default receiver is local. Optional Telegram alerts carry aggregate counts. Read the private report for details. |

The worker normally polls every 30 seconds and retries failures after two minutes. It does not backfill missed sessions. Failed verification can leave yesterday's report in place. Confirm its date, mode and source before using it. Deploying monitoring alone does not obtain data, renew tokens or buy and sell shares.

## Security, recovery and troubleshooting

The desktop binds to localhost, checks the request host and origin, requires a per-process `X-Desk` token for API calls and limits POST bodies to 40,000,000 bytes. Do not expose it as a public multi-user service. Keep secrets, exported reports, Terraform state and personal holdings out of Git. Ignore rules do not protect files already tracked.

| Symptom | What to check |
| --- | --- |
| No candidates | Check the report date, manual pause, reference coverage, price gaps, sector peers and annual history. Missing core evidence can block an otherwise valid breakout. |
| No IV rank | Check for 252 earlier observations with identical days to expiry and a non-flat IV range. |
| Personal review differs from a manual mark | Reload the full analysis and check its cutoff, share count and source close. A standalone mark is independent of Python market data. |
| Paper advancement refused | Check consecutive sessions, unchanged parameters, the latest ledger revision and the pause file. Preserve the old journal before starting another experiment. |
| Cloud report appears stale | Check the calendar, credentials, independent reference, capture status and logs. A repeated completed date reuses the original report. |
| Need to pause | Use **Risk centre** or create `HALT` at the project root for local research. Cloud uses `cloud/runtime/data/HALT`. Pausing cannot change any actual broker holding. |

The [backup script](cloud/ops/backup) encrypts a PostgreSQL research-schema dump with an age recipient. Back up configuration, ledgers, source files and reports separately. Test recovery with [restore-test](cloud/ops/restore-test) before relying on a backup.

## Testing and reproduction

Run from the repository root. The core Python suite needs no paid services. Node.js is used for the additional JavaScript checks.

```bash
python3 -m unittest -v
node check_views.js
node check_lite.js
node check_portfolio.js
```

On Linux, `bash cloud/ops/check` combines these checks with shell syntax checks and an isolated demo worker run, duplicate run and chain verification. The JavaScript tests use a document stub. [Build-Windows.cmd](Build-Windows.cmd) requires PyInstaller for an optional Windows distribution.

The optional [browser check](browser_check.py) exercises the desktop and offline preview in Chromium. Run the following in a Python virtual environment. Skip the browser download if `chromium` is already on your PATH.

```bash
python3 -m pip install playwright
python3 -m playwright install chromium
python3 browser_check.py
```

To regenerate both offline views after changing the template, and reproduce the supplied contract example, use the following commands. These overwrite generated outputs.

```bash
python3 build_preview.py
python3 build_lite.py
python3 case_study.py
```

The historical archive is not bundled. If authorized, obtain the twelve numbered files 000–011 from the [pinned dataset](https://github.com/Ratnesh-bhosale/NIFTY500_dataset/tree/c2fe39b872488f87f9ea855d6ee79ae372fb4e75/Dataset). Preserve the original [hash manifest](validation.json) and compare it before replacing results. Run in a separate copy with the path changed to your dataset folder.

```bash
python3 warning_study.py /path/to/panel
python3 validation.py /path/to/panel
python3 study_report.py
node check_lite.js /path/to/panel
```

Passing tests verifies the exercised software behavior. It cannot establish profitability, source accuracy, delivery of real alerts or successful cloud provisioning. The [research plan](PLAN.md) records earlier goals. [RELEASE.md](RELEASE.md) and [CLI.md](CLI.md) describe earlier interfaces. Use the current source and the linked workflow guides for 1.1.

## License

[MIT](LICENSE) · Copyright 2026 Swarnava. Third-party market data, documents and services retain their own terms.
