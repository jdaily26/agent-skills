# Set up Kalshi Weather Compounding

Use Python 3.10 or later on macOS or Linux with Bash, curl and network access. From this skill's folder:

```bash
export KALSHI_HOME="$HOME/.kalshi-weather"
bash scripts/install.sh
cd "$KALSHI_HOME"
```

Use a new directory for each account. The installer copies the program files and creates a virtual environment and configuration template. Set the same KALSHI_HOME in every shell or scheduled job that uses this installation.

## Configure an account

Use Kalshi's [authenticated request guide](https://docs.kalshi.com/getting_started/quick_start_authenticated_requests) to create an API key and complete any account or location checks required by the exchange. Store the RSA key in a private local file readable only by its owner. In config.json set the key ID, key path and matching API environment. Keep the private key out of chat, logs and repositories.

## Review a scan

```bash
./venv/bin/python auto_trader_v2.py --scan-only
```

The installed process needs account access for preflight and reconciliation. A scan can update local records. Review the settings in the fresh schema, including spending, loss and position limits, against the budget you intend to use. The example settings can expose a substantial share of a small balance.

## Live operation

After a successful scan, the following command explicitly enables real orders:

```bash
./venv/bin/python auto_trader_v2.py --live
```

The separate `--flush-pending` mode can also place real orders. Use `sync_outcomes.py` to reconcile fills and settlements. Check the exchange directly after ambiguous order responses. Creating `$KALSHI_HOME/PAUSE` blocks new trader execution at preflight. Review existing orders separately.

## Scheduling

The [example crontab](crontab.example) includes settlement sync, pending retries and live trader runs. Set its account directory, executable and timezone for the intended machine and review every line before enabling it. Keep the host online for scheduled runs. Logs, the SQLite ledger, calibration data and paper observations stay in the runtime directory.
