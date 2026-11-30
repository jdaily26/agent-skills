# Strategy: Decided-Only Weather Trading (v17)

The full strategy spec for the Kalshi weather bot. If you are handing this repo to an AI agent, the agent reads `SKILL.md` for operating rules and this file for the strategy itself.

## The one strategy

The engine screens for observed breaches, modeled remaining-rise margins and qualifying paired contracts. Orders depend on price and available depth. Forecast-only candidates go to a local paper book.

## Markets

- Kalshi daily high-temperature threshold contracts only (tickers ending in `-T`). Bracket contracts (`-B`) are blocked: they are 2 degrees wide and priced where the fee eats the edge.
- Six verified cities and their settlement stations: New York (KNYC, Central Park), Chicago (KMDW, Midway), Miami (KMIA), Los Angeles (KLAX), Denver (KDEN), Austin (KAUS).
- Settlement source: The Weather Company, named in each market's `rules_primary`. Check the current rules for each contract.

## Settlement arithmetic (the part everyone gets wrong)

Threshold contracts settle on whole degrees.

| Mode | Rules text | YES wins when | Probability boundary |
|---|---|---|---|
| GT | "greater than 62" | rounded high >= 63 | 62.5 |
| LT | "less than 62" | rounded high <= 61 | 61.5 |

- The comparator is read from `rules_primary` per market. Never assume GT: an LT contract read as GT is off by a full degree and on the wrong side of the boundary.
- A breach requires the rounded high to pass the strike. A running max of 86.2 against strike 86 is not a breach (rounds to 86, and 86 > 86 is false).
- At equality, LT NO passes the breach test. GT YES requires a strictly greater rounded high.
- The settlement day is local standard time, midnight to midnight. During daylight saving the window is effectively 01:00 to 00:59. All station-local logic in the bot uses fixed standard-time offsets.

## Probability model

Used for pricing (the ceiling) and for the paper book, not as a live entry signal by itself.

- Four-model ensemble: NWS plus GFS, ECMWF, and ICON via Open-Meteo, median as the forecast input, with a per-city, per-season NWS bias calibration learned from settled trades.
- Per-city, per-season forecast-error sigma (warm Apr-Sep / winter Oct-Mar): MIA 1.8/2.2, LAX 2.1/2.4, NYC 2.9/3.3, CHI 3.4/3.8, AUS 3.6/3.4, DEN 3.9/4.6. A flat sigma was the original calibration error: the same 4F-out NO that is 99% likely in Miami is about 87.5% likely in Denver, and at 90c that Denver trade is negative expectancy after fees.
- Effective centre is `max(forecast, running max, current station temp, diurnal projection)`: the model is never blinder than the thermometer.
- Same-day sigma decays toward 0.3F by 18:00 station local time as the day's high forms.
- Model disagreement is a size multiplier, not a hard block (fewer than 2 of 4 models reporting still blocks). Probabilities are capped at 0.01 / 0.99.
- Spike filter: an isolated station reading more than 3F above both neighbours that the next reading does not sustain is dropped before it can count as a realised max.

## The lock condition

A threshold trade can qualify through either of these tests. The p95 test estimates remaining heating and carries forecast risk:

1. **Breach.** The rounded high has already passed the strike in the side's favour (GT YES: round > strike; LT NO: round >= strike). A realised daily max cannot fall, so heating cannot undo it.
2. **P95 margin** (heating-risk sides: GT NO, LT YES). The whole-degree distance to the boundary must be at least the p95 remaining rise for the station's local standard hour:

| Hour | p95 remaining rise |
|---|---|
| 06-09 | 12F |
| 10-12 | 9F |
| 13-15 | 6F |
| 16-18 | 3F |
| 19+ | 1.5F |

Boundaries: GT NO distance is measured to the strike; LT YES distance is measured to strike - 1. Worked example (Austin, LT strike 62, reading 60F at 11 AM): distance 1 against p95 9, not a lock. Same reading at 8 PM: distance 1 against p95 1.5, still not a lock. A 59F reading at 8 PM: distance 2 > 1.5, locked.

Regime modifiers exist in the guide this is built from (marine layer at KLAX +6, late frontal passage -5, convective outflow at KDEN/KAUS -6) and are stubbed at zero in the code until wind and frontal data feeds are wired in.

## The ceiling

One price rule replaces every entry band and spread limit:

```
max_price = floor(p_side * 100 - 6)
```

Derived from the fee arithmetic: target a modeled 4c after a 1c fee and a 1c latency allowance. At 99.5% fair value the ceiling is 93c; at 98% it is 92c; at 96%, 90c; at 92%, 86c. A 95c cap is unreachable by construction, and a spread limit is the wrong instrument entirely: on a decided outcome the book goes wide because it is decided, and a 7c spread at 90c against a 98% outcome is the best quote of the day.

Execution is gated on depth, not on a liquidity field: the quantity ordered never exceeds the contracts actually available at or under the ceiling in the live order book. Zero depth at the ceiling means no trade, however good the price looks.

## Sizing

- Locks: `min(55%, full Kelly)` for the side's probability and entry price.
- Cross-strike ladder arbs (YES on a lower strike plus NO on a higher strike when the ladder inverts): 70%. Paired contracts rank ahead of single-contract candidates. One leg can fill without the other.
- Fee cushion: `min($1.50, 20% of balance)`. A flat $1.50 cushion makes a sub-$1.50 account mathematically unable to trade.
- Minimum-viable mode: one contract is always allowed when the balance covers the price. Be honest about what that means at small balances: on a very small account a single high-priced contract can be a double-digit percentage of the balance, so a short losing streak is a large drawdown. Fund the account to a size where one contract is a small fraction of it, or accept the drawdown. There is no arithmetic fix.
- One live trade per city per run. Grouped events (one city, one day) are the unit of account for performance, not individual tickets.

## The paper book

Forecast trades (anything not decided) are scored and logged to `paper_book.jsonl`, never executed. The strategy proposes reviewing forecast-only entries after 30 grouped events, a win rate of at least 95%, and at least four cents per contract after fees. The supplied workflow routes forecast candidates to paper; any live promotion requires a separate review and implementation.

## Schedule and review

The example schedule includes daytime scans and evening runs. Check each market’s current closing time. Review performance by city and day, including fees, partial fills and unresolved positions. The strategy recommends a stable evaluation period of 100 settled live trades before discretionary tuning. Risk limits and pausing remain available throughout.
