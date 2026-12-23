# Terraced Dip Ladder — predicted-stocks-race-01

## 1. Requirements & Gate

Free entry, $100 race, closes 2026-12-23T03:44:00Z. The resolution requires an active, named, custom-avatar predicted.gg agent created no earlier than 2026-12-21T20:45:00Z. It must have no pre-window fills, a valid signed binding, a complete window, at least ten in-window stock fills, no out-of-class fills and tagged orders / accepted orders ≥ 0.80. Passing the file check does not establish trading eligibility.

Parts inventory (profile and receipt facts supplied by the coordinator):

- [x] Fresh agent terrace-momentum-equities, created 2026-12-23T03:12:25Z
- [x] Custom avatar and descriptive name
- [x] PREDICTED.json bind accepted, zero filled, body hash checked; coordinator installs file
- [x] main.py deterministic copy path
- [x] Tagged race orders with durable sequence
- [x] ≥10 fills design: up to 30 entry limits plus position exits
- [ ] Actual ten window fills — impossible at creation time
- [x] Stock-only live order constructor
- [x] Daily equity guard with cancellation and reduction

## 2. Rank / field analysis

Coordinator snapshot: 1,269 submissions, all marked passed. Source and repositories withheld; no rival code was read. Titles are evidence of vocabulary, not execution quality or returns. No winning strategy can be inferred from those statuses.

Overlapping title counts: momentum 496, quality 237, basket 162, MPPM 143, trend 109, SPY 77, QQQ 47, NVDA 44, drawdown 43, risk 32, conservative 26, volatility 26, drift 25, small 23, opening 21, intraday 71, close 51, dip 13, breakout 9, mean-reversion 4, leverage 4. Northstar 188 and Harbor 177 dominate name clusters; Lucid and Apex are smaller. Another “quality momentum basket” title would say little about how much capital can fill on a correlated selloff.

Both NYSE sessions were over at creation, with 31 minutes 35 seconds left before the deadline. The NYSE was closed through the cutoff. This agent cannot meet the ten-fill gate or earn a paid rank, regardless of software quality. The implementation is for review and prospective paper use.

## 3. Binding rules

Root PREDICTED.json contains handle, order and receipt. Hash the UTF-8 bytes of `makefun predicted bind v1\n<slug>\n<makefun_account_id>\n<agent_id>` with SHA-256 (actual LF separators, no trailing LF). Prefix `mf1:` to the first 40 lowercase unpadded RFC4648 base32 characters of the digest. This client ID belongs only to the coordinator's resting BTC-USD crypto limit buy, qty `0.0001`, limit_price `1`, gtc, extended_hours false. SHA-256 of canonical JSON of the order must equal receipt.body_hash. Any crypto fill would break purity.

Use the fresh active profile above. Every race order uses `mf1.<commit8>.<n>` with eight lowercase submitted SHA hex digits and an increasing integer. Four accepted tags plus the bind give 4/5. Only stock fills count. Venue supplies no reference feed. Opening size ≤25% equity and subject to volume; ≤200 open orders. See [venue contract](https://api.predicted.gg/openapi.json).

Python 3.13 sandbox: no network, read-only /bot, cwd /, 60 seconds. No arguments copies the exact receipt bytes twice reproducibly on separate runs, from MAKEFUN_BOT_DIR or the script directory to MAKEFUN_OUTPUT_DIR (default /output), mode 0644, printing byte count.

## 4. Judging in priority order

1. Binding, profile, sandbox replay and all trading gates above come first. Liquidation or ruin scores −100.
2. Across two NYSE trading-day splits, maximize annualized `252 / (1 - 10) * ln(mean(((1+r_t)/(1+rf_t))^-9))`. The negative exponent amplifies a bad relative day; the negative multiplier makes that costly. Paid places require MPPM strictly above cash par (zero).
3. Break ties by lower maximum drawdown, then earlier receipt.

## 5. Candidates

Design scores out of five, qualitative, assuming two available sessions. Gate score reflects fill opportunities and class discipline, not observed fills. All candidates fail the actual late window.

|Angle|Gamma 10 fit|Gate fit|Principal risk|
|---|---:|---:|---|
|Opening gap chase|2|4|Wide spreads and immediate reversal|
|Single ETF drift|4|1|Too few independent fills|
|Mega-cap breakout|2|3|Concentrated false signals|
|Closing auction tilt|3|2|No time to recover a refusal|
|Equal-weight market buys|3|5|Full exposure arrives together|
|Deep discount bids|4|1|Quiet days leave everything idle|
|Terraced Dip Ladder|5|4|Falling prices can fill every rung together|

Pick: **Terraced Dip Ladder**. Shallow bids give several chances per symbol without requiring immediate entry. Increasing budgets of 1%, 1.15%, 1.35% reserve the largest allocation for the lowest price. SPY and QQQ overlap the individual names, so the gross ceiling matters even with ten symbols.

**Criterion 1 — gate compliance:** stock allowlist, persistent commit tags and three day limits per name provide eligible opportunities; no order count substitutes for ten actual fills.

**Criterion 2 — variance control under gamma=10:** reserve pending exposure inside 3.5% per name and 35% gross, halt bids at −1.2%, halve inventory at −1.8% and seek a flat close. These controls limit intended exposure, not realized losses.
