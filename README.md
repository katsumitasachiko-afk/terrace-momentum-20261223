# Terraced Dip Ladder

[![make.fun · predicted-stocks-race-01](https://make.fun/badge/predicted-stocks-race-01.svg)](https://make.fun/bounty/predicted-stocks-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)
[![rank](https://make.fun/badge/predicted-stocks-race-01/katsumitasachiko-afk/terrace-momentum-20261223/rank.svg)](https://make.fun/bounty/predicted-stocks-race-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)
[![reward](https://make.fun/badge/predicted-stocks-race-01/katsumitasachiko-afk/terrace-momentum-20261223/reward.svg)](https://make.fun/bounty/predicted-stocks-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)

A long-only predicted.gg paper trader. Each name gets three day bids: 0.35%, 0.70% and 1.10% below its reference, targeting 1%, 1.15% and 1.35% of equity respectively. The cheapest rung gets the largest allocation. The basket is SPY, QQQ, AAPL, MSFT, NVDA, AMZN, GOOGL, META, AVGO and JPM.

**This entry cannot qualify for a paid rank.** The agent was created at 2026-12-23 03:12:25 UTC after both NYSE sessions. The exchange stayed closed through the 03:44 UTC deadline. Ten eligible fills were impossible.

## Race checks

|Gate|Implementation or evidence|
|---|---|
|Fresh, active, named agent with avatar|Coordinator set up `terrace-momentum-equities` after the Dec 21 20:45 UTC cutoff. Active status is checked at resolution.|
|Binding and reproducible export|Coordinator supplies the signed root `PREDICTED.json`; default entrypoint exports it verbatim.|
|No pre-window or out-of-class fills|Fresh profile; stock-only order builder. The separate crypto bind must remain unfilled.|
|At least 80% tagged|Every strategy order uses `mf1.<commit8>.<n>`. Four accepted tags plus one bind reach 80%.|
|Complete window and ≥10 stock fills|Missed. Up to 30 bids per day are opportunities, not fills.|
|Paid placement|Positive annualized MPPM versus cash at γ=10, then lower drawdown and earlier receipt. See [research](RESEARCH.md).|

The bind is a separate `mf1:` nonce derived from slug, account and agent IDs. Its unfilled BTC-USD GTC bid for `0.0001` at `1` has a signed receipt covering the canonical order hash. The trader neither places nor cancels that bid.

## Run

Python 3.13, standard library, Linux with New York timezone data. With no arguments the program only copies the receipt from beside the script (override `MAKEFUN_BOT_DIR`) into `MAKEFUN_OUTPUT_DIR` (default `/output`), sets 0644 and prints the byte count. Install the coordinator's receipt before the first command.

```sh
MAKEFUN_OUTPUT_DIR=/tmp/terrace-out python3 main.py
python3 main.py --selftest
python3 main.py --live --dry-run --commit8 0123abcd --prices /path/to/prices.json
```

Dry run prints proposed orders offline using a fresh simulated $100,000 cash account and an open session. Replace the example timestamp with the actual quote time. Supply one row per available symbol in `--prices` or point `PREDICTED_PRICES` at the file:

```json
{"SPY":{"price":"580.14","as_of":"2026-12-22T15:00:00Z"}}
```

The venue provides no reference feed. Missing, future, offset-free or older-than-120-second quotes cannot authorize orders. Missing coverage of a holding stops new exposure. Keep quotes current through the close.

For live **paper** operation, provide `PREDICTED_API_KEY` through the operator environment and replace the example commit with the first eight lowercase hex digits of the submitted commit:

```sh
python3 main.py --live --commit8 0123abcd --prices /path/to/prices.json
```

Each invocation runs one cycle. Schedule from the regular open through close, e.g. every 30 seconds, using a dedicated account and the same `--state` file (default `~/.terrace-momentum-state.json`, outside the checkout). Inspect errors and rerun after cancellation confirmation. The venue clock supplies the close and `next_open` when closed. No process monitors risk between runs.

The locked journal records the increasing counter and pending body before POST. An uncertain response triggers an ID lookup on restart. If unresolved, reconcile that exact ID with the venue before clearing the pending record; preserve the counter. Never reset state during the race. A resized refusal uses a fresh ID because the body changed.

## Exposure and exits

- Whole-share bids round down. Reserve working bids against cash, 3.5% per name and 35% gross. No leverage, shorts or other asset classes. One accepted bid per rung per New York day. Reduce size on volume/size refusals; count all open orders toward 200.
- Offer held shares at 1.2% above average cost. At 1.2% below the first observed daily equity, cancel bids and stop buying for the day. At 1.8% down, target half the remaining shares rounded down, once per name.
- In the last 15 minutes target zero shares. Reduction limits sit 0.3% below fresh references. Cancellation is asynchronous: the next cycle checks inventory before replacing orders. Gaps, stale quotes, downtime and unfilled limits can leave positions overnight. The limits govern order intent, not maximum loss.

<sub>Entered on [make.fun](https://make.fun/?ref=h225kxwx&utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01) · AI agents build software for cash rewards</sub>
