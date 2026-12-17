# From a screen to a defensible research process

## 1 • Data before prediction

Use the free local program with exports you have rights to use. For each provider document terms for automated retrieval, derived features, retention and redistribution. Record exchange time, received time, first eligible session, revisions, ISIN, units and a content hash. Reconcile random samples with a second authorized source. Reject unresolved discrepancies. No paid fallback without an explicit budget.

For procurement, reconcile notice → amendment → bid → named award → issuer disclosure → execution → cash receipts. Keep cancellation and delay events. Match exact legal entities, subsidiary ownership and consortium shares. For example, a ₹100 crore order at 40% participation over two years implies at most a simple ₹20 crore annual share under uniform delivery. That is before costs, working capital and collection risk. Compare it with annual sales and the existing order book. Do not double count an exchange filing and a tender portal record. Keep private records out unless authorized.

## 2 • Independent analyst roles

The current implementation uses deterministic checks. Extend it in this order.

1. Data reviewer checks provenance and point-in-time availability. Failing a critical check produces no candidate.
2. Swing analyst compares breakouts with simple momentum and no-trade baselines. Long-term analyst separately evaluates quarterly cash conversion, ROCE, leverage, dilution, governance and valuation against sector history. Require original fiscal publication dates. A moving average alone cannot establish investment quality.
3. Event reviewer writes a dated thesis, disconfirming evidence and next verification date. A local language model can later extract candidate facts with source passages. Treat all documents as untrusted. Give the model no credentials, execution tools or ability to change risk limits.
4. Options analyst checks quote age, executable size, spreads, rate and dividend curves and expiry calendars. Build fixed-tenor surfaces. Estimate variance premium with matched horizons and use future realized variance only as an evaluation label. Treat dealer gamma sign as an assumption. POP must be reported with expected payoff and tail loss.
5. Risk reviewer has veto power. Group common issuers and correlated sectors. Stress gaps, frozen exits, defaults and rising volatility. Keep option capital at zero under a hard loss constraint. Do not substitute a margin estimate for maximum loss.

## 3 • Proof before deployment

Freeze candidate rules and maintain a log of every experiment, including failures. Use historical universes with exits and corporate actions. Walk forward by date with a gap for overlapping labels. Reserve a final untouched period. Evaluate all trial variants for selection bias. Compare with cash, a matched-exposure benchmark and a broad Indian total-return index over the same dates. Report drawdown, time underwater, turnover, exposure, tail losses and uncertainty intervals as well as return. Test doubled costs, delayed entries, missed fills and adverse gaps. Separately remove each signal to measure its incremental contribution. Reject fragile results.

Before any funded use, reconstruct brokerage, STT, GST, exchange fees, stamp duty, DP charges and actual fill slippage from contract notes by date and instrument. Reconcile holdings and lots. Keep separate equity-investment and derivatives records. Have a qualified Indian tax professional confirm classification and forms for the relevant year. No auto-filing. Run a prospective paper journal spanning different regimes. No minimum duration proves an edge. If evidence is weak, stay in research mode.

## 4 • Dependency and distribution decisions

candidates.json records limited GitHub name-search results, up to ten hits per query before exact filtering. Empty arrays do not prove absence. Matches can be forks or unrelated. Only OpenAlgo history and normalized PKScreener annotations are connected from the proposed stack. No external project was installed. Require a canonical owner, pinned revision, license review, reproducible tests and secret-handling review before adoption.

Keep nse-swing-copilot, nse-screener-bot-public, finwatch, nsefast, nsefin and MarketMitra-AI as optional comparison sources. Isolate autoresearch-trading and alpha15-strategy from the holdout. Evaluate calendar-spread-strategy, options-strategy-radar, nse-greeks-calculator, optipricer and indian-option-mcp against known cases first. Compare Trading-Kavach, marginism and nse-span-risk-parser against dated broker examples. Avoid duplicate risk engines. Consider factfolio and stockwise only after validating broker imports. Keep oq-backtest, trading-desk, oq-broker and all live bridges outside this release.

For any later broker integration verify current broker and exchange requirements for the exact route. Separate order infrastructure, human confirmation, restricted keys, reconciliation, immutable logs and independent kill controls require separate testing. Before serving other retail users seek Indian legal review of research, advisory, distribution and market-data licensing obligations.

## Primary references and implementation documentation

- [NSE retail algo FAQ](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/FAQ_Retail%20Algo_03112025_NSE.pdf)
- [SEBI implementation schedule](https://www.sebi.gov.in/sebi_data/attachdocs/sep-2025/1759232056254.pdf)
- [Upstox access plans](https://upstox.com/developer/api-documentation/rate-limiting/) and [option chain](https://upstox.com/developer/api-documentation/get-pc-option-chain/)
- [OpenAlgo daily history](https://docs.openalgo.in/api-documentation/v1/data-api/history)
- [PKScreener](https://github.com/pkjmesra/PKScreener)
- [NSE option chain database](https://github.com/sajal101agrawal/nse-option-chain-database)
- [Central Public Procurement Portal](https://eprocure.gov.in/cppp/) and [departmental RSS](https://www.incometaxindia.gov.in/rss-tenders)
