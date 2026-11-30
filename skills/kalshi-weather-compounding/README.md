# Kalshi Weather Compounding

Scan Kalshi daily high-temperature markets using station observations, forecasts, contract rules and order-book depth. The package includes an order client, settlement sync, post-trade analysis, a SQLite schema and an optional cron schedule.

The scanner distinguishes an observed threshold crossing from a statistical estimate of the remaining temperature rise. Both depend on source quality and the contract's settlement rules. A modeled margin can fail. The paired-contract strategy also carries partial-fill risk.

## Install

From the installed skill folder, follow the [setup guide](SETUP.md). The trader defaults to a scan. The explicit live and pending-order modes can place real-money orders. Installing the package does not start a scheduler.

[Agent instructions](SKILL.md) · [Strategy, sizing and paper evaluation](STRATEGY.md) · [MIT license](LICENSE)
