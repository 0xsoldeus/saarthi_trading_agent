# Saarthi 0.2 | Review data before acting

This release replaces the candidate gate in v0.1. It does not send orders, schedule jobs, monitor a real account or promise any return. No live broker connections were used during development. Broker, feed and cross-provider tests use simulated responses.

## Start offline on Windows

Extract the entire ZIP and open HAL-Study.html. To regenerate it run the following from the extracted folder with Python 3.11+ installed.

    py -3 case_study.py
    py -3 -m unittest -v
    py -3 bot.py --demo

The HAL illustration uses two hand-entered historical prices from one source. It is separate from the hypothetical portfolio. Do not use the two-row sample as a full market panel. example/result.json records what the system knew at three cutoffs. The HAL page is a fixed teaching example. Keep its inputs unchanged.

## Compare two authorized price histories

Configure a local OpenAlgo server linked to a broker OTHER than Upstox, plus an Upstox account. Use the official token flows. Supply OPENALGO_APIKEY and UPSTOX_TOKEN only through your process environment. Never send keys in a chat. Where possible use read-only credentials. Check that two feeds are independently sourced, use identical adjusted/unadjusted conventions and refer to the same securities. The software cannot confirm independence or instrument identity.

Use the mapping.json format in README.md with current verified IDs. Replace YYYY-MM-DD with a completed session. Use a fresh output directory every time.

    py -3 reconcile.py mapping.json YYYY-MM-DD checked
    py -3 bot.py --data checked --asof YYYY-MM-DD

If the first command fails, inspect the message. A mismatch report with code 2 can still be viewed by running the second command. The new directory holds primary bars, reference bars and checks.json. Keep these private. Hard structural errors such as unmatched extra reference keys can stop processing before export. For a zero-account workflow supply two authorized CSV exports manually as bars.csv and reference.csv using the same header, folders and dates. Keep the original files. Never duplicate a single source to pass the check.

Exit 0 means the program completed, including a possible risk halt. Read the status in reports/index.html. Exit 1 indicates an input or runtime failure. Exit 2 from the bot indicates that candidates are suppressed. The price-only replay is still computed for diagnosis, even on suspect data. Ignore those results until the checks pass. A missing reference, incomplete coverage, open or close difference over ₹0.05, any volume discrepancy, absolute overnight gap of at least 20%, or session exception triggers review. These are engineering thresholds. If both providers make the same mistake this may go undetected.

Calendar checks cover the observed range, excluding any missing first sessions before the first supplied bar. The 2025–26 NSE equity calendar is a static approximation with Budget and Muhurat sessions. Verify changes against current exchange notices. An optional sessions.csv with a single date column and sorted unique ISO trading dates overrides the built-in calendar. Supply the full panel interval. This override applies to bot.py. reconcile.py uses the built-in calendar. A special trading day is treated as one daily observation, without intraday hours. The demo bypasses calendar checks.

## Evidence workflow

Add contracts.csv alongside bars.csv. Copy the header from data, and see example/contracts.csv for a filled example. Manually review a primary government document and a company filing before assigning a shared case_id. Use exact legal entities and distinct URLs. Use an offset-aware timestamp when the document became available, not its effective date. Supply the total amount in ₹ crore on each AWARD and FILING row, with no grouping separators. Use consistent scope and tax basis. A stage of NOTICE cannot establish an award. CANCELLED or AMENDMENT blocks the case pending human review. Related updates should retain the same case ID. Unresolved cases block their tagged company until reviewed. A matched case still triggers review for the latest three sessions.

The system groups by manually curated case ID. It does not independently read or authenticate PDFs, verify beneficiaries, infer consortium shares, or estimate earnings. Two URLs do not ensure independence. Matching amounts never cause an automatic purchase. The generic RSS inbox is separate. Future evidence is omitted from the dated contract view. Historical daily views use end-of-day IST and current-day views use the run time. Contracts do not affect historical equity simulation. The example compares the next session's open with its close, before costs. No causal claims.

## References

- NSE annual schedules [2025](https://nsearchives.nseindia.com/content/circulars/CMTR65587.pdf) and [2026](https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf), [January election](https://archives.nseindia.com/content/circulars/CMTR72260.pdf), [Budget session](https://nsearchives.nseindia.com/content/circulars/CMTR72349.pdf)
- [Defence Ministry](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2116411), [HAL filing](https://nsearchives.nseindia.com/corporate/HAL_28032025201409_LCHorder_28032025.pdf), [historical prices](https://www.equitypandit.com/historical-data/HAL)
