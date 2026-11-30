#!/usr/bin/env python3
import sys
import os
import sqlite3
import json
from datetime import datetime, timezone
from collections import defaultdict

# Import the client shipped alongside this module.

from kalshi_real import KalshiRealTrader

def fetch_live_fills(trader, page_limit=20):
    fills = []
    outcome_side_by_id = {}  # SDK Fill model lacks outcome_side; stash it here
    cursor = None
    for _ in range(page_limit):
        response = (
            trader.portfolio.get_fills(limit=200, cursor=cursor)
            if cursor else trader.portfolio.get_fills(limit=200)
        )
        batch = response.fills or []
        if not batch:
            break

        # Fetch raw JSON to map fp and dollars string fields
        try:
            params = trader.portfolio._get_fills_serialize(
                ticker=None, order_id=None, min_ts=None, max_ts=None,
                limit=200, cursor=cursor, _request_auth=None, _content_type=None,
                _headers=None, _host_index=0
            )
            response_data = trader.api_client.call_api(*params)
            body = response_data.read()
            raw_dict = json.loads(body.decode('utf-8'))
            raw_fills = raw_dict.get('fills', [])
            raw_map = {f['fill_id']: f for f in raw_fills if 'fill_id' in f}

            for fill in batch:
                raw_fill = raw_map.get(fill.fill_id)
                if raw_fill:
                    count_fp = raw_fill.get('count_fp')
                    if count_fp is not None:
                        # SDK models count as int; Kalshi returns fractional (e.g. 35.0).
                        # Coerce so pydantic 2.x validation doesn't reject it.
                        fill.count = int(round(float(count_fp)))
                    # Kalshi V2's outcome_side is the canonical directional
                    # exposure. Legacy side/action can describe the shared
                    # YES book and turn a long NO into a misleading "sell".
                    # The Fill SDK model has no outcome_side attr, so stash it.
                    outcome_side_by_id[fill.fill_id] = (
                        raw_fill.get('outcome_side') or raw_fill.get('side') or ''
                    ).lower()
                    if outcome_side_by_id[fill.fill_id] == 'yes':
                        price_val = raw_fill.get('yes_price_dollars')
                    else:
                        price_val = raw_fill.get('no_price_dollars')
                    if price_val is not None:
                        fill.price = float(price_val)
                    # fee_cost_dollars is not on the SDK model and is unused
                    # downstream, so we intentionally skip it.
        except Exception as e:
            print(f"Failed to patch fills: {e}")

        fills.extend(batch)
        cursor = response.cursor
        if not cursor:
            break
    fills.sort(key=lambda x: x.created_time)
    return fills, outcome_side_by_id

def fetch_live_settlements(trader, page_limit=20):
    settlements = []
    cursor = None
    for _ in range(page_limit):
        response = (
            trader.portfolio.get_settlements(limit=200, cursor=cursor)
            if cursor else trader.portfolio.get_settlements(limit=200)
        )
        batch = response.settlements or []
        if not batch:
            break

        # Fetch raw JSON to map fp and dollars string fields
        try:
            params = trader.portfolio._get_settlements_serialize(
                limit=200, cursor=cursor, _request_auth=None, _content_type=None,
                _headers=None, _host_index=0
            )
            response_data = trader.api_client.call_api(*params)
            body = response_data.read()
            raw_dict = json.loads(body.decode('utf-8'))
            raw_settlements = raw_dict.get('settlements', [])
            raw_settlements_map = {s['ticker']: s for s in raw_settlements if 'ticker' in s}

            for s in batch:
                raw_s = raw_settlements_map.get(s.ticker)
                if raw_s:
                    yes_fp = raw_s.get('yes_count_fp')
                    if yes_fp is not None:
                        s.yes_count = int(round(float(yes_fp)))
                    no_fp = raw_s.get('no_count_fp')
                    if no_fp is not None:
                        s.no_count = int(round(float(no_fp)))
                    rev_fp = raw_s.get('revenue_fp')
                    if rev_fp is not None:
                        s.revenue = int(round(float(rev_fp)))
        except Exception as e:
            print(f"Failed to patch settlements: {e}")

        settlements.extend(batch)
        cursor = response.cursor
        if not cursor:
            break

    settlements = [s for s in settlements if s.settled_time]
    settlements.sort(key=lambda x: x.settled_time)
    return settlements

def build_settled_contract_records(fills, settlements, outcome_side_by_id=None):
    if outcome_side_by_id is None:
        outcome_side_by_id = {}
    inventory = defaultdict(lambda: {'yes': [], 'no': []})
    records = []

    for fill in fills:
        ticker = fill.ticker
        # This bot only opens positions.  For V2 fills, outcome_side is the
        # exposure acquired by the fill; action/side are legacy book details
        # and are not reliable for NO accounting.
        side = (outcome_side_by_id.get(fill.fill_id)
                or getattr(fill, 'outcome_side', None)
                or getattr(fill, 'side', None) or '').lower()
        count = float(fill.count or 0)
        price = float(fill.price or 0.0)
        if count <= 0 or side not in ('yes', 'no'):
            continue
        inventory[ticker][side].append([count, price, fill.created_time])

    for settlement in settlements:
        ticker = settlement.ticker
        settled_time = settlement.settled_time
        yes_count = float(settlement.yes_count or 0)
        no_count = float(settlement.no_count or 0)
        total_count = yes_count + no_count
        if total_count <= 0:
            continue
        total_revenue = float(settlement.revenue or 0) / 100.0

        for side, side_count in (('yes', yes_count), ('no', no_count)):
            need = side_count
            lots = inventory[ticker][side]
            while need > 0 and lots:
                lot_qty, lot_price, lot_time = lots[0]
                if lot_time and settled_time and lot_time > settled_time:
                    break
                take = min(need, lot_qty)
                proportion = (take / total_count) if total_count else 0
                revenue = total_revenue * proportion
                basis = lot_price * take
                pnl = revenue - basis
                entry_price_cents = int(round(lot_price * 100))
                records.append({
                    'ticker': ticker,
                    'side': side,
                    'entry_price_cents': entry_price_cents,
                    'count': take,
                    'basis': basis,
                    'revenue': revenue,
                    'pnl': pnl,
                    'entry_time': lot_time,
                    'settled_time': settled_time,
                })
                lot_qty -= take
                need -= take
                if lot_qty == 0:
                    lots.pop(0)
                else:
                    lots[0][0] = lot_qty

    records.sort(key=lambda r: r['settled_time'], reverse=True)
    return records

def sync_outcomes():
    db_path = os.path.expanduser(os.environ.get('KALSHI_HOME', '~/.kalshi') + '/trading.db')
    trader = KalshiRealTrader()

    print("Fetching live fills and settlements from Kalshi API...")
    fills, outcome_side_by_id = fetch_live_fills(trader)
    settlements = fetch_live_settlements(trader)

    print(f"Retrieved {len(fills)} fills and {len(settlements)} settlements.")

    records = build_settled_contract_records(fills, settlements, outcome_side_by_id)
    print(f"Built {len(records)} settled contract records from FIFO matching.")

    # Group records by ticker
    records_by_ticker = defaultdict(list)
    for r in records:
        records_by_ticker[r['ticker']].append(r)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get open trades
    cursor.execute("SELECT * FROM trades WHERE status = 'open'")
    open_trades = [dict(row) for row in cursor.fetchall()]

    print(f"Found {len(open_trades)} open trades in the database.")

    updated_count = 0
    for trade in open_trades:
        ticker = trade['market_ticker']
        side = trade['side'].lower()
        trade_id = trade['trade_id']

        if ticker not in records_by_ticker:
            # Let's see if it settled, but isn't in fills matching (e.g. S&P trades or manual entries)
            # Find in raw settlements
            matching_s = [s for s in settlements if s.ticker == ticker]
            if matching_s:
                s = matching_s[0]
                print(f"Found non-matched settlement for {ticker}")
                # Determine outcome
                # If s.revenue is present or yes/no count is present
                yes_count = int(s.yes_count or 0)
                no_count = int(s.no_count or 0)
                # Let's deduce outcome from ticker settlement value
                # Usually we can look at whether yes_count or no_count was credited
                # Let's build a record manually
                revenue = float(s.revenue or 0) / 100.0
                basis = trade['cost_usd']
                pnl = revenue - basis

                # Check result
                result = 'win' if pnl > 0 else 'loss'
                if abs(pnl) < 0.01:
                    result = 'breakeven'

                # Try to insert
                try:
                    conn.execute("""
                        INSERT INTO trade_outcomes (
                            trade_id, exit_time, exit_price, exit_reason,
                            gross_pnl_usd, fees_usd, net_pnl_usd, roi_percent,
                            actual_outcome, settlement_value, result
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        trade_id,
                        s.settled_time.isoformat() if s.settled_time else datetime.now(timezone.utc).isoformat(),
                        100.0 if result == 'win' else 0.0,
                        'settled',
                        pnl,
                        0.0,
                        pnl,
                        (pnl / basis * 100.0) if basis > 0 else 0.0,
                        'YES' if (yes_count > 0) else 'NO',
                        100 if yes_count > 0 else 0,
                        result
                    ))
                    conn.execute("UPDATE trades SET status = 'closed' WHERE trade_id = ?", (trade_id,))
                    print(f"  Trade {trade_id} ({ticker}): MANUAL SETTLED to {result}. Net PnL: ${pnl:.2f}")
                    updated_count += 1
                except Exception as e:
                    print(f"  Error inserting manual outcome for trade {trade_id}: {e}")
            continue

        # Ticker has matched FIFO records!
        ticker_records = records_by_ticker[ticker]
        # Match side
        matching_records = [r for r in ticker_records if r['side'] == side]
        if not matching_records:
            continue

        # Aggregate records for this trade (since multiple fills could match)
        total_basis = sum(r['basis'] for r in matching_records)
        total_revenue = sum(r['revenue'] for r in matching_records)
        total_pnl = total_revenue - total_basis
        settled_time = matching_records[0]['settled_time']

        result = 'win' if total_pnl > 0 else 'loss'
        if abs(total_pnl) < 0.01:
            result = 'breakeven'

        try:
            # We insert the aggregated outcome
            cursor.execute("""
                INSERT INTO trade_outcomes (
                    trade_id, exit_time, exit_price, exit_reason,
                    gross_pnl_usd, fees_usd, net_pnl_usd, roi_percent,
                    actual_outcome, settlement_value, result
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade_id,
                settled_time.isoformat() if settled_time else datetime.now(timezone.utc).isoformat(),
                100.0 if result == 'win' else 0.0,
                'settled',
                total_pnl, # gross
                0.0, # fees_usd (embedded in cost in trades table, or we can check)
                total_pnl, # net
                (total_pnl / total_basis * 100.0) if total_basis > 0 else 0.0,
                side.upper() if result == 'win' else ('NO' if side == 'yes' else 'YES'),
                100 if ((side == 'yes' and result == 'win') or (side == 'no' and result == 'loss')) else 0,
                result
            ))

            cursor.execute("UPDATE trades SET status = 'closed' WHERE trade_id = ?", (trade_id,))
            print(f"  Trade {trade_id} ({ticker}): FIFO SETTLED to {result}. Net PnL: ${total_pnl:.2f}")
            updated_count += 1
        except sqlite3.IntegrityError:
            print(f"  Trade {trade_id} ({ticker}) already has outcome record.")
        except Exception as e:
            print(f"  Error inserting outcome for trade {trade_id}: {e}")

    conn.commit()
    conn.close()

    print(f"Successfully synced and settled {updated_count} trades in the database.")

if __name__ == '__main__':
    sync_outcomes()
