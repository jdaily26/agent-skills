---
name: kalshi-weather-compounding
description: Scan Kalshi daily high-temperature markets, compare observed highs and modeled heating margins, track paper candidates and operate an explicitly authorized weather-trading workflow.
---

# Kalshi Weather Compounding

Use the bundled Python scripts for daily high-temperature threshold markets. Start with [setup](SETUP.md) and the [strategy specification](STRATEGY.md). Installing the skill or asking for a market scan authorizes no orders.

## Configure and scan

1. Select a separate runtime folder for each account. Export KALSHI_HOME for the installer and all subsequent commands. Review the example settings and funding limits with the account holder before enabling trading.
2. Have the account holder configure their Kalshi key locally. Refer to the key by its path. Keep key material, account state, fills, logs and generated databases private.
3. Start with the scan-only command in SETUP.md. It reads markets and configured account data and can update the local ledger and paper book. Report the contract, station, rules, observed high, proposed side, modeled probability, price ceiling, available depth and uncertainty for any candidate.
4. Distinguish an observed breach from a modeled remaining-rise margin. The latter can still be exceeded. Use the exchange's actual contract rules and settlement result. Price estimates and historical frequencies cannot guarantee profit.
5. Submit orders only on an explicit live-trading request scoped to the account, budget and operating limits. Scheduling future live orders also requires authorization for the schedule. Respect the PAUSE file. If an order result is uncertain, reconcile exchange orders, fills and positions before retrying.
6. Keep manual trades separate in reports. Track outcomes net of fees, group by event, and assess paper results separately. Summarize the candidates, orders or fills that actually occurred and report errors that need attention.
