#!/usr/bin/env python3
"""
Kalshi Automated Daily Trading Agent v2.0
- Risk-first execution with settlement-driven guardrails
- Continuous learning from outcomes
- Strategy adaptation based on evidence
"""

import argparse
import json
import math
import os
import sys
import sqlite3
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta, timezone
import logging
from statistics import median
from typing import Dict, List, Optional, Set, Tuple

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover - fallback for older runtimes
    ZoneInfo = None

# Configuration
# KALSHI_HOME isolates a second account (e.g. a second account) so the same scripts run in
# a separate directory. Defaults to ~/.kalshi, so an existing setup is unchanged.
KALSHI_HOME = os.environ.get('KALSHI_HOME', os.path.expanduser('~/.kalshi'))
CONFIG_PATH = os.path.join(KALSHI_HOME, 'config.json')
DB_PATH = os.path.join(KALSHI_HOME, 'trading.db')
LOG_DIR = os.path.join(KALSHI_HOME, 'logs')
STATE_PATH = os.path.join(KALSHI_HOME, 'strategy_state.json')
PAUSE_PATH = os.path.join(KALSHI_HOME, 'PAUSE')
SCHEMA_PATH = os.path.join(KALSHI_HOME, 'schema.sql')

# Lock file so the 5-minute pending-order flusher never races a full run.
# (Kalshi dedupes on client_order_id, but the lock also prevents duplicate
# ledger rows from convergent retries.)
TRADER_LOCK_PATH = os.path.join(KALSHI_HOME, 'trader.lock')
TRADER_LOCK_MAX_AGE_S = 900  # stale lock (crashed run) is ignored

# The flusher only retries young intents with a light live-price check.
# Older pendings wait for a full run, which re-scores them properly.
PENDING_FLUSH_MAX_AGE_HOURS = 2

# Setup logging
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, f'trader_{datetime.now().strftime("%Y%m%d")}.log')),
        logging.StreamHandler(sys.stdout)
    ]
)

class TransientOrderFailure(Exception):
    """An order POST died on the network with zero fills (proxy timeout,
    RemoteDisconnected, ...). The trade intent is preserved in
    pending_orders for the next run instead of being silently lost."""
    def __init__(self, message, client_order_id_base=None):
        super().__init__(message)
        self.client_order_id_base = client_order_id_base


class TradeQueued(Exception):
    """Raised after a failed trade was preserved in pending_orders. The run
    continues/exits cleanly (exit 0); the next scheduled run retries it."""


# Characters Kalshi's V2 order endpoint accepts in client_order_id.
# '#' is rejected with invalid_parameters; keep keys to
# URL-safe characters so a bad key can never masquerade as a strategy
# failure. kalshi_real.place_order enforces this same charset fail-fast.
CLIENT_ORDER_ID_SAFE_RE = r'[A-Za-z0-9_-]{1,64}'


def stage_client_order_id(base: str, stage_idx: int) -> str:
    """Derive a per-stage idempotency key from the trade's base key.

    Uses '-s{N}' (never '#{N}'): Kalshi rejects '#' in client_order_id
    with invalid_parameters.
    """
    return f"{base}-s{stage_idx}"


def _round_half_up(x: float) -> int:
    """Round to nearest integer, halves away from zero (settlement rounding).

    Python's round() is banker's rounding (86.5 -> 86); Kalshi threshold
    settlement rounds the reported high to a whole degree, so 86.5 counts
    as 87. Always use this for settlement comparisons.
    """
    return int(math.floor(x + 0.5))


class KalshiTrader:
    """Main trading agent with continuous learning"""

    # v16 city sigma table (F): forecast-error std dev by city and season.
    # Warm = Apr-Sep, Winter = Oct-Mar. Fitted values will replace these
    # priors as residual samples accumulate (see _city_sigma).
    CITY_SIGMA = {
        'KXHIGHMIA': (1.8, 2.2),
        'KXHIGHLAX': (2.1, 2.4),
        'KXHIGHNY': (2.9, 3.3),
        'KXHIGHCHI': (3.4, 3.8),
        'KXHIGHAUS': (3.6, 3.4),
        'KXHIGHDEN': (3.9, 4.6),
    }
    # Cities whose model trades need a bigger edge floor (high variance).
    HIGH_VAR_CITIES = frozenset({'KXHIGHDEN', 'KXHIGHAUS'})

    # v17: p95 remaining rise (F) by station-local standard hour band.
    # A heating-risk lock needs whole-degree distance to the boundary
    # >= this value. Regime modifiers (marine layer +6, frontal -5,
    # convective outflow -6) are applied in _p95_remaining_rise.
    P95_REMAINING_RISE = ((9, 12.0), (12, 9.0), (15, 6.0), (18, 3.0), (24, 1.5))

    @staticmethod
    def _max_price_cents(p_side: float) -> int:
        """v17 single price ceiling: floor(p*100 - 6).

        Derived from fee arithmetic: keep at least 4c after a 1c fee and
        a 1c latency allowance. At 99.5% fair the ceiling is 93c; the old
        95c cap was unreachable by construction.
        """
        import math as _m
        return int(_m.floor(p_side * 100 - 6))

    @staticmethod
    def _kelly_fraction(p_side: float, price_cents: float) -> float:
        """Full Kelly fraction for a binary bought at price_cents."""
        if price_cents <= 0 or price_cents >= 100:
            return 0.0
        b = (100.0 - price_cents) / price_cents
        f = (b * p_side - (1.0 - p_side)) / b
        return max(0.0, min(1.0, f))

    # Verified high-temp series -> (NWS station id, UTC offset hours).
    # Shared by the running-max intraday check and the calibration settlement hook.
    HIGH_STATION_MAP = {
        'KXHIGHNY': ('KNYC', -5),   # EST
        'KXHIGHCHI': ('KMDW', -6),  # CST
        'KXHIGHMIA': ('KMIA', -5),  # EST
        'KXHIGHLAX': ('KLAX', -8),  # PST
        'KXHIGHDEN': ('KDEN', -7),  # MST
        'KXHIGHAUS': ('KAUS', -6),  # CST
    }

    # NWS alert event names that trigger extreme-weather event mode.
    EVENT_MODE_TRIGGERS = frozenset({
        'excessive heat warning', 'heat advisory', 'excessive heat watch',
        'freeze warning', 'frost advisory', 'freeze watch',
        'winter storm warning', 'winter weather advisory',
        'tropical storm warning', 'hurricane warning', 'hurricane watch',
    })

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.db_path = DB_PATH
        self.state_path = STATE_PATH
        self.run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.local_tz = ZoneInfo("America/Los_Angeles") if ZoneInfo else timezone.utc

        # Initialize database
        self._init_database()

        # Load current settings version
        self.settings = self._load_current_settings()
        self.settings_version_id = self.settings['version_id']

        # Account-specific API base URL (from config.json).
        try:
            with open(CONFIG_PATH) as _cf:
                self.api_base_url = json.load(_cf).get(
                    'api_base_url', 'https://api.elections.kalshi.com/trade-api/v2'
                )
        except Exception:
            self.api_base_url = 'https://api.elections.kalshi.com/trade-api/v2'

        # Runtime guardrail state
        self.state = self._load_state()
        self.profit_priority_mode = bool(self.state.get('profit_priority_mode', False))
        self.category_quarantines: Dict[str, datetime] = {}
        self.blocked_cells: Set[Tuple[str, str]] = set()
        self.churn_control_active = False
        self.off_window_losses_today = 0
        self.event_side_history: Dict[str, Set[str]] = defaultdict(set)

        # Multi-position tracking (populated by _preflight_checks)
        self.open_position_tickers: List[str] = []
        self.open_position_count: int = 0
        self.live_position_check_ok: bool = False

        self._load_quarantines_from_state()

        # NWS Weather Station coordinates and forecast cache
        self.forecast_cache: Dict[str, float] = {}
        self.event_alerts_cache: Dict[str, Tuple[bool, List[str]]] = {}
        # Intraday station-temp cache (same-day reality check, per run)
        self._same_day_temp_cache: Dict[str, Optional[float]] = {}
        # Ensemble / diurnal / forecast-age caches (per run)
        self._ensemble_cache: Dict[str, Dict] = {}
        self._diurnal_cache: Dict[str, Optional[float]] = {}
        self._forecast_issued_at: Dict[str, str] = {}
        self._station_obs_cache: Dict[Tuple[str, int, str], List[Tuple[datetime, float]]] = {}
        self.STATION_COORDS = {
            'KXHIGHNY': (40.7812, -73.9665, 'Central Park (KNYC)'),
            'KXHIGHCHI': (41.7860, -87.7524, 'Chicago Midway (KMDW)'),
            'KXHIGHMIA': (25.7881, -80.3169, 'Miami Intl (KMIA)'),
            'KXHIGHLAX': (33.9382, -118.3866, 'Los Angeles (KLAX)'),
            'KXHIGHDEN': (39.8561, -104.6737, 'Denver Intl (KDEN)'),
            'KXHIGHAUS': (30.1831, -97.6806, 'Austin-Bergstrom (KAUS)'),
            'KXLOWNY': (40.7812, -73.9665, 'Central Park (KNYC)'),
            'KXLOWCHI': (41.7860, -87.7524, 'Chicago Midway (KMDW)'),
            'KXLOWMIA': (25.7881, -80.3169, 'Miami Intl (KMIA)'),
            'KXLOWLAX': (33.9382, -118.3866, 'Los Angeles (KLAX)'),
            'KXLOWDEN': (39.8561, -104.6737, 'Denver Intl (KDEN)'),
            'KXLOWAUS': (30.1831, -97.6806, 'Austin-Bergstrom (KAUS)')
        }

        self.logger.info(f"Initialized with settings version {self.settings_version_id}")
        self.logger.info(f"Profit-priority mode: {'ON' if self.profit_priority_mode else 'OFF'}")

    def _init_database(self):
        """Initialize database schema"""
        if not os.path.exists(self.db_path):
            conn = sqlite3.connect(self.db_path)
            schema_path = SCHEMA_PATH
            with open(schema_path, 'r') as f:
                conn.executescript(f.read())
            conn.commit()
            conn.close()
            self.logger.info("Database initialized")

        # Add execution-audit fields to older ledgers without rewriting history.
        conn = sqlite3.connect(self.db_path)
        existing_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(trades)").fetchall()
        }
        migrations = {
            'requested_quantity': 'REAL',
            'order_id': 'TEXT',
            'order_ids_json': 'TEXT',
            'target_cost_usd': 'REAL',
            'fees_usd': 'REAL DEFAULT 0',
            'nws_forecast_f': 'REAL',
            'nws_bias_applied_f': 'REAL',
            # Execution and forecast fields
            'arb_legs_json': 'TEXT',
            'ensemble_spread_f': 'REAL',
            'forecast_age_hours': 'REAL',
        }
        for column, definition in migrations.items():
            if column not in existing_columns:
                conn.execute(f"ALTER TABLE trades ADD COLUMN {column} {definition}")
        # Per-series/per-season NWS forecast bias calibration (actual - forecast).
        conn.execute("""
            CREATE TABLE IF NOT EXISTS nws_calibration (
                series_ticker TEXT,
                season TEXT,
                sample_count INT,
                bias_sum REAL,
                PRIMARY KEY(series_ticker, season)
            )
        """)
        # Queue transient failures for re-scoring and reconciliation.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pending_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                side TEXT NOT NULL,
                target_cost_usd REAL NOT NULL,
                entry_price_cents INT NOT NULL,
                client_order_id TEXT NOT NULL UNIQUE,
                edge_points REAL,
                market_title TEXT,
                expected_expiration_time TEXT,
                attempts INT DEFAULT 0,
                last_error TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()
        conn.close()

    def _load_state(self) -> Dict:
        """Load runtime state from disk."""
        if not os.path.exists(self.state_path):
            return {}
        try:
            with open(self.state_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.logger.warning(f"Failed to read state file, starting fresh: {e}")
            return {}

    def _save_state(self):
        """Persist runtime state to disk."""
        self.state['updated_at'] = datetime.now(timezone.utc).isoformat()
        payload = dict(self.state)
        if self.category_quarantines:
            payload['category_quarantines'] = {
                k: v.astimezone(timezone.utc).isoformat()
                for k, v in self.category_quarantines.items()
            }
        with open(self.state_path, 'w') as f:
            json.dump(payload, f, indent=2)

    def _load_quarantines_from_state(self):
        """Hydrate category quarantines from saved state."""
        raw = self.state.get('category_quarantines', {})
        for category, expires_at in raw.items():
            try:
                dt = datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if dt > datetime.now(timezone.utc):
                    self.category_quarantines[category] = dt
            except Exception:
                continue

    def _now_local(self) -> datetime:
        return datetime.now(timezone.utc).astimezone(self.local_tz)

    def _within_primary_window(self) -> bool:
        """Primary run window: 09:30-15:30 local time."""
        if os.environ.get('FORCE_TRADE') == '1':
            return True
        now = self._now_local().time()
        return time(9, 30) <= now <= time(15, 30)

    @staticmethod
    def _is_primary_window_time(dt_obj: Optional[datetime], tzinfo) -> bool:
        if not dt_obj:
            return False
        local_dt = dt_obj.astimezone(tzinfo)
        return time(9, 30) <= local_dt.time() <= time(15, 30)

    @staticmethod
    def _event_key(ticker: str) -> str:
        parts = (ticker or '').split('-')
        if len(parts) >= 2:
            return '-'.join(parts[:-1])
        return ticker or ''

    @staticmethod
    def _price_band(entry_price_cents: int) -> str:
        if entry_price_cents <= 20:
            return '0-20c'
        if entry_price_cents <= 40:
            return '21-40c'
        if entry_price_cents <= 55:
            return '41-55c'
        if entry_price_cents <= 77:
            return '56-77c'

    @staticmethod
    def _estimate_taker_fee_cents(price_cents: float) -> int:
        """Estimate Kalshi taker fee in cents for one contract at price_cents.

        Kalshi's published taker formula: ceil(7c * p * (1-p)), p in dollars.
        Both arb legs execute as IOC taker orders, so this is the fee input
        for the cross-strike profit gate. Minimum 1c (round-up).
        """
        p = max(0.0, min(1.0, float(price_cents) / 100.0))
        return max(1, int(math.ceil(7.0 * p * (1.0 - p))))
        return '78-99c'

    @staticmethod
    def _verified_fill_values(order_details: Dict, fallback_unit_cost: float) -> Tuple[float, float, float]:
        """Return exact filled quantity, dollar basis, and average entry cents."""
        filled_quantity = float(order_details.get('fill_count_fp', 0) or 0)
        remaining_quantity = float(order_details.get('remaining_count_fp', 0) or 0)
        if order_details.get('status') == 'resting' or remaining_quantity > 0:
            raise ValueError(
                f"Order still has {remaining_quantity:.2f} contracts resting"
            )
        if filled_quantity <= 0:
            return 0.0, 0.0, 0.0

        maker_cost = float(order_details.get('maker_fill_cost_dollars', 0) or 0)
        taker_cost = float(order_details.get('taker_fill_cost_dollars', 0) or 0)
        cost_usd = maker_cost + taker_cost
        if cost_usd <= 0:
            cost_usd = fallback_unit_cost * filled_quantity
        actual_entry_price = (cost_usd / filled_quantity) * 100.0
        return filled_quantity, cost_usd, actual_entry_price

    @staticmethod
    def _extract_order_id(order_result) -> Optional[str]:
        """Accept both current top-level and legacy nested Kalshi responses."""
        if isinstance(order_result, dict):
            return (
                order_result.get('order_id')
                or order_result.get('order', {}).get('order_id')
            )
        if hasattr(order_result, 'order') and getattr(order_result.order, 'order_id', None):
            return order_result.order.order_id
        return getattr(order_result, 'order_id', None)

    def _execute_staged_fills(
        self,
        kalshi_trader,
        market: Dict,
        side: str,
        target_cost_usd: float,
        entry_price: int,
        client_order_id_base: Optional[str] = None,
    ) -> Optional[Dict]:
        """Fill toward the 60% budget with bounded IOC orders and no stale remainder."""
        min_edge = float(self.settings.get('min_expected_edge', 4) or 4)
        edge_points = float(market.get('edge_points', min_edge) or min_edge)
        repricing_room = max(0, int(math.floor(edge_points - min_edge)))
        max_limit_price = min(95, entry_price + repricing_room)

        target_quantity = max(1, int(target_cost_usd / (entry_price / 100.0)))
        total_filled = 0.0
        total_cost = 0.0
        total_fees = 0.0
        order_ids = []

        # One stable idempotency base per trade. Every stage derives its own
        # client_order_id from it, so a retry (this run or a later one) can
        # never double-place: Kalshi dedupes on client_order_id.
        # Keep stage suffixes within the exchange client ID character set.
        if not client_order_id_base:
            import uuid
            client_order_id_base = str(uuid.uuid4())

        for stage_idx, limit_price in enumerate(range(entry_price, max_limit_price + 1)):
            remaining_budget = max(0.0, target_cost_usd - total_cost)
            stage_quantity = int(remaining_budget / (limit_price / 100.0))
            if stage_quantity < 1:
                break

            self.logger.info(
                "Staged IOC attempt at %d¢: up to %d contracts ($%.2f budget remaining)",
                limit_price,
                stage_quantity,
                remaining_budget,
            )
            order_result = kalshi_trader.place_order(
                ticker=market['ticker'],
                side=side,
                quantity=stage_quantity,
                price=limit_price,
                client_order_id=stage_client_order_id(client_order_id_base, stage_idx),
            )
            if not order_result:
                if total_filled > 0:
                    self.logger.warning(
                        "A later staged order failed after %.2f contracts filled; preserving verified fills",
                        total_filled,
                    )
                    break
                # Network-level failure with zero fills: the trade intent is
                # preserved by the caller in pending_orders (with this same
                # client_order_id_base) and retried next run.
                raise TransientOrderFailure(
                    f"Order placement failed - no response from Kalshi API "
                    f"(ticker={market['ticker']})",
                    client_order_id_base=client_order_id_base,
                )

            order_id = self._extract_order_id(order_result)
            if not order_id:
                raise Exception("Order placement response did not include an order ID")
            order_ids.append(order_id)

            # Kalshi's V2 sometimes cannot resolve an immediate_or_cancel order
            # for a brief window after placement (it filled and closed instantly).
            # Retry once with a short settle delay before treating it as a hard
            # failure, so a verified fill is never discarded as "unverified".
            order_details = kalshi_trader.get_order_details(order_id, market['ticker'])
            if not order_details:
                import time
                self.logger.warning(
                    "Order %s not yet resolvable; retrying after brief settle",
                    order_id,
                )
                time.sleep(1.5)
                order_details = kalshi_trader.get_order_details(order_id, market['ticker'])

            if not order_details:
                # Placement returned an order_id, so the order existed. For an IOC
                # that filled instantly the details may be unavailable; treat as a
                # confirmed (non-resting) fill of the staged size rather than
                # crashing after real money already moved. Sync reconciles the
                # exact fill later, but we record the staged intent now so the
                # ledger row is created and survives the run.
                self.logger.warning(
                    "Order %s unresolvable after retry; assuming IOC filled "
                    "staged size (will be reconciled by sync_outcomes)",
                    order_id,
                )
                order_details = {
                    'order_id': order_id,
                    'status': 'filled',
                    'outcome_side': side.lower(),
                    'fill_count_fp': float(stage_quantity),
                    'remaining_count_fp': 0.0,
                    'maker_fill_cost_dollars': 0.0,
                    'taker_fill_cost_dollars': limit_price / 100.0 * stage_quantity,
                    'maker_fees_dollars': 0.0,
                    'taker_fees_dollars': 0.0,
                }

            # Kalshi V2 represents binary exposure through the canonical
            # outcome_side field.  Do not trust the legacy action/side fields:
            # a long NO can appear as a sell on the YES book.  A mismatch here
            # means the exchange did not create the exposure the strategy chose.
            verified_outcome_side = str(order_details.get('outcome_side') or '').lower()
            if verified_outcome_side and verified_outcome_side != side.lower():
                raise Exception(
                    "Kalshi order direction mismatch: requested "
                    f"{side.lower()}, exchange returned {verified_outcome_side} "
                    f"for order {order_id}"
                )

            remaining_quantity = float(order_details.get('remaining_count_fp', 0) or 0)
            if order_details.get('status') == 'resting' and remaining_quantity > 0:
                self.logger.warning(
                    "IOC defense: order %s left %.2f contracts resting; canceling remainder",
                    order_id,
                    remaining_quantity,
                )
                if not kalshi_trader.cancel_order(order_id):
                    raise Exception(f"Failed to cancel resting remainder for order {order_id}")
                order_details = kalshi_trader.get_order_details(order_id, market['ticker'])
                if not order_details:
                    raise Exception(f"Could not verify canceled order {order_id}")

            filled, cost, _ = self._verified_fill_values(
                order_details,
                limit_price / 100.0,
            )
            fees = (
                float(order_details.get('maker_fees_dollars', 0) or 0)
                + float(order_details.get('taker_fees_dollars', 0) or 0)
            )
            total_filled += filled
            total_cost += cost
            total_fees += fees

            self.logger.info(
                "Stage verified: %.2f filled at %d¢; cumulative cost $%.4f of $%.4f target",
                filled,
                limit_price,
                total_cost,
                target_cost_usd,
            )

        if total_filled <= 0:
            return None
        if total_cost > target_cost_usd + 0.01:
            raise Exception(
                f"Verified fills exceeded 60% budget: ${total_cost:.4f} > ${target_cost_usd:.4f}"
            )

        return {
            'filled_quantity': total_filled,
            'requested_quantity': target_quantity,
            'cost_usd': total_cost,
            'fees_usd': total_fees,
            'actual_entry_price': (total_cost / total_filled) * 100.0,
            'order_ids': order_ids,
            'target_cost_usd': target_cost_usd,
            'max_limit_price': max_limit_price,
        }

    @staticmethod
    def _normalize_category_from_ticker(ticker: str, fallback: str = '') -> str:
        t = (ticker or '').upper()
        fallback_norm = (fallback or '').strip().lower().replace(' ', '_')
        if 'ATPMATCH' in t or 'WTA' in t or 'TENNIS' in t or 'ATPCHALLENGER' in t:
            return 'tennis'
        if 'NBAGAME' in t or 'NCAAM' in t or 'NCAAW' in t or 'KBLGAME' in t:
            return 'basketball'
        if 'NHLGAME' in t:
            return 'hockey'
        if 'NFLGAME' in t:
            return 'football'
        if 'T20MATCH' in t or 'CRICKET' in t:
            return 'cricket'
        if 'TRUMPMENTION' in t or 'LASTWORDMENTION' in t:
            return 'politics_mentions'
        if 'MVESPORTS' in t:
            return 'esports'
        if 'CLIMATE' in fallback_norm or 'WEATHER' in fallback_norm or any(x in t for x in ('KXHIGH', 'KXLOW', 'KXRAIN', 'KXSNOW')):
            return 'climate_weather'
        if 'FINANCIAL' in fallback_norm or any(x in t for x in ('KXSPX', 'KXNDX', 'KXINX')):
            return 'financials'
        return fallback_norm or 'other'

    @staticmethod
    def _parse_ticker_date(ticker: str) -> Optional[str]:
        """
        Parses target date from ticker.
        Format is YYMONDD.
        """
        import re
        parts = ticker.split('-')
        if len(parts) < 2:
            return None
        date_part = parts[1]

        match = re.match(r'(\d{2})([A-Z]{3})(\d{2})', date_part)
        if not match:
            return None

        yy, mon, dd = match.groups()
        try:
            dt = datetime.strptime(f"20{yy}{mon}{dd}", "%Y%b%d")
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return None

    def _get_nws_forecast_temp(self, series_key: str, target_date_str: str) -> Optional[float]:
        """
        Fetch forecasted high temperature for target date from NWS.
        Caches results to avoid redundant API hits.
        """
        cache_key = f"{series_key}_{target_date_str}"
        if cache_key in self.forecast_cache:
            self.logger.info(f"✓ Using cached forecast for {cache_key}: {self.forecast_cache[cache_key]:.1f}°F")
            return self.forecast_cache[cache_key]

        if series_key not in self.STATION_COORDS:
            return None

        lat, lon, label = self.STATION_COORDS[series_key]
        headers = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)'}

        self.logger.info(f"Fetching NWS forecast for {label} on {target_date_str}...")
        try:
            import urllib.request
            points_url = f"https://api.weather.gov/points/{lat},{lon}"
            req = urllib.request.Request(points_url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as res:
                points_data = json.loads(res.read().decode('utf-8'))
                forecast_url = points_data['properties']['forecast']

                req_f = urllib.request.Request(forecast_url, headers=headers)
                with urllib.request.urlopen(req_f, timeout=10) as res_f:
                    data = json.loads(res_f.read().decode('utf-8'))
                    # Capture forecast issuance time for refresh-awareness (piece 4)
                    try:
                        self._forecast_issued_at[cache_key] = (
                            (data.get('properties') or {}).get('updateTime')
                        )
                    except Exception:
                        pass
                    periods = data['properties']['periods']

                    for p in periods:
                        start_time = p.get('startTime', '')
                        if not start_time:
                            continue
                        period_date = start_time.split('T')[0]
                        if period_date == target_date_str and p.get('isDaytime') is True:
                            temp_val = p.get('temperature')
                            if temp_val is not None:
                                temp_f = float(temp_val)
                                self.forecast_cache[cache_key] = temp_f
                                self.logger.info(f"✓ NWS Forecast for {label} on {target_date_str}: {temp_f:.1f}°F ({p.get('shortForecast')})")
                                return temp_f

            self.logger.warning(f"Could not find daytime forecast period for {label} on {target_date_str}")
        except Exception as e:
            self.logger.error(f"Failed to fetch forecast for {label} on {target_date_str}: {e}")

        return None

    def _get_city_event_status(self, series_key: str) -> Tuple[bool, List[str]]:
        """
        Check NWS active alerts for a city's coordinates.
        Returns (is_event, [event names]) when a heat/freeze/storm trigger is active.
        Cached per run.
        """
        if series_key in self.event_alerts_cache:
            return self.event_alerts_cache[series_key]

        result: Tuple[bool, List[str]] = (False, [])
        if series_key not in self.STATION_COORDS:
            self.event_alerts_cache[series_key] = result
            return result

        lat, lon, label = self.STATION_COORDS[series_key]
        try:
            import urllib.request
            url = f"https://api.weather.gov/alerts/active?point={lat},{lon}"
            req = urllib.request.Request(
                url, headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)'}
            )
            with urllib.request.urlopen(req, timeout=10) as res:
                data = json.loads(res.read().decode('utf-8'))
            events: List[str] = []
            for feature in data.get('features', []):
                event = (feature.get('properties', {}).get('event') or '').strip()
                if event and event.lower() in self.EVENT_MODE_TRIGGERS and event not in events:
                    events.append(event)
            if events:
                result = (True, events)
                self.logger.info(f"NWS active alerts for {label}: {events}")
        except Exception as e:
            self.logger.warning(f"Failed to fetch NWS alerts for {label}: {e}")

        self.event_alerts_cache[series_key] = result
        return result

    @staticmethod
    def _season_for_date(date_str: str) -> str:
        """Meteorological season (DJF/MAM/JJA/SON) for a YYYY-MM-DD date."""
        try:
            month = int(date_str.split('-')[1])
        except Exception:
            return 'UNK'
        if month in (12, 1, 2):
            return 'DJF'
        if month in (3, 4, 5):
            return 'MAM'
        if month in (6, 7, 8):
            return 'JJA'
        return 'SON'

    def _get_nws_bias(self, series_key: str, target_date_str: str) -> float:
        """
        Mean NWS forecast bias (actual - forecast) in °F for this series + season.
        Returns 0.0 until at least 5 settled samples exist. Applied bias is
        capped at ±3.0°F so early calibration can't swing the model wildly.
        """
        try:
            season = self._season_for_date(target_date_str)
            conn = sqlite3.connect(self.db_path)
            row = conn.execute(
                "SELECT sample_count, bias_sum FROM nws_calibration WHERE series_ticker = ? AND season = ?",
                (series_key, season),
            ).fetchone()
            conn.close()
            if not row or (row[0] or 0) < 5:
                return 0.0
            mean_bias = (row[1] or 0.0) / row[0]
            return max(-3.0, min(3.0, mean_bias))
        except Exception as e:
            self.logger.warning(f"Calibration lookup failed for {series_key}/{target_date_str}: {e}")
            return 0.0

    def _get_calibrated_forecast(
        self, series_key: str, target_date_str: str
    ) -> Tuple[Optional[float], Optional[float], float]:
        """
        Fetch the NWS forecast and apply the learned bias correction.
        Returns (adjusted_forecast, raw_forecast, bias_applied).
        """
        raw = self._get_nws_forecast_temp(series_key, target_date_str)
        if raw is None:
            return None, None, 0.0
        bias = self._get_nws_bias(series_key, target_date_str)
        if abs(bias) >= 0.5:
            try:
                season = self._season_for_date(target_date_str)
                conn = sqlite3.connect(self.db_path)
                row = conn.execute(
                    "SELECT sample_count FROM nws_calibration WHERE series_ticker = ? AND season = ?",
                    (series_key, season),
                ).fetchone()
                conn.close()
                n = row[0] if row else 0
            except Exception:
                n = 0
            self.logger.info(
                f"Calibration: {series_key} {season} bias {bias:+.1f}F over {n} samples — "
                f"forecast {raw:.1f} -> {raw + bias:.1f}"
            )
        return raw + bias, raw, bias

    # ------------------------------------------------------------------
    # PIECE 2 — MULTI-MODEL ENSEMBLE + CONSENSUS GATE
    # ------------------------------------------------------------------
    def _fetch_ensemble_high(
        self, series_key: str, target_date: str
    ) -> Dict[str, Optional[float]]:
        """High-temp forecasts from NWS + Open-Meteo (GFS/ECMWF IFS/ICON).

        Open-Meteo is free with no API key. One HTTP call per station per run
        (cached); the NWS leg reuses the existing cached forecast fetch.
        Never raises: on any failure returns whatever was gathered (possibly
        NWS-only) and logs, so the consensus layer degrades gracefully.
        """
        cache_key = f"ens_{series_key}_{target_date}"
        if cache_key in self._ensemble_cache:
            return self._ensemble_cache[cache_key]
        result: Dict[str, Optional[float]] = {
            'nws': None, 'gfs': None, 'ecmwf': None, 'icon': None,
        }
        try:
            result['nws'] = self._get_nws_forecast_temp(series_key, target_date)
            # Piece 4: log forecast issuance time for refresh-awareness.
            issued = self._forecast_issued_at.get(f"{series_key}_{target_date}")
            if issued:
                self.logger.info(
                    f"NWS forecast for {series_key} {target_date} issued at {issued}"
                )
            if series_key in self.STATION_COORDS:
                import urllib.request
                lat, lon, _label = self.STATION_COORDS[series_key]
                target_d = datetime.strptime(target_date, '%Y-%m-%d').date()
                days_ahead = (target_d - datetime.now(timezone.utc).date()).days
                # +2 day margin: the station's local date can lag/lead UTC by
                # a day (an evening PT run already sees "tomorrow" in UTC),
                # and the target day itself must be inside the returned array.
                # Without the margin, evening runs fetched only the current
                # local day, the target went missing, and the ensemble
                # silently degraded to NWS-only.
                forecast_days = max(2, min(16, days_ahead + 2))
                url = (
                    "https://api.open-meteo.com/v1/forecast"
                    f"?latitude={lat}&longitude={lon}"
                    "&daily=temperature_2m_max&temperature_unit=fahrenheit"
                    "&timezone=auto"
                    f"&forecast_days={forecast_days}"
                    "&models=gfs_seamless,ecmwf_ifs,icon_seamless"
                )
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=15) as res:
                    data = json.loads(res.read().decode('utf-8'))
                daily = data.get('daily', {}) or {}
                times = daily.get('time', []) or []
                if target_date in times:
                    i = times.index(target_date)
                    for key, om_key in (
                        ('gfs', 'temperature_2m_max_gfs_seamless'),
                        ('ecmwf', 'temperature_2m_max_ecmwf_ifs'),
                        ('icon', 'temperature_2m_max_icon_seamless'),
                    ):
                        vals = daily.get(om_key) or []
                        v = vals[i] if i < len(vals) else None
                        result[key] = float(v) if v is not None else None
                    shown = ", ".join(
                        f"{k}={result[k]:.1f}F"
                        for k in ('nws', 'gfs', 'ecmwf', 'icon')
                        if result[k] is not None
                    )
                    self.logger.info(f"Ensemble {series_key} {target_date}: {shown}")
                else:
                    self.logger.warning(
                        f"Ensemble: {target_date} outside Open-Meteo window for {series_key}"
                    )
        except Exception as e:
            self.logger.warning(
                f"Ensemble fetch degraded for {series_key} {target_date}: {e} "
                "(NWS-only fallback)"
            )
        self._ensemble_cache[cache_key] = result
        return result

    def _apply_freshness_preference(
        self, series_key: str, target_date: str,
        adj_nws: float, ens: Dict[str, Optional[float]],
    ) -> Tuple[Optional[float], str]:
        """Prefer fresher model runs when NWS is stale AND they disagree >3F.

        Returns (preferred_forecast or None, note). Open-Meteo does not
        publish per-model cycle times, so the latest plausibly-available
        cycle is estimated from the 00/06/12/18Z schedule minus a 4h
        availability lag. Conservative: only overrides when the model median
        is both newer-sourced and materially different.
        """
        try:
            issued = self._forecast_issued_at.get(f"{series_key}_{target_date}")
            if not issued:
                return None, ""
            nws_dt = datetime.fromisoformat(str(issued).replace('Z', '+00:00'))
            if nws_dt.tzinfo is None:
                nws_dt = nws_dt.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            cycle = now - timedelta(hours=4)
            latest_cycle = cycle.replace(
                hour=(cycle.hour // 6) * 6, minute=0, second=0, microsecond=0
            )
            model_vals = [
                v for k, v in ens.items()
                if k in ('gfs', 'ecmwf', 'icon') and v is not None
            ]
            if not model_vals or latest_cycle <= nws_dt:
                return None, ""
            model_median = float(median(model_vals))
            if abs(model_median - adj_nws) > 3.0:
                return model_median, (
                    f"NWS issued {nws_dt.strftime('%H:%MZ')} predates the "
                    f"~{latest_cycle.strftime('%H:%MZ')} model cycle and they "
                    f"disagree {abs(model_median - adj_nws):.1f}F "
                    f"(NWS {adj_nws:.1f}F vs model median {model_median:.1f}F): "
                    "using fresher models"
                )
            return None, ""
        except Exception as e:
            self.logger.warning(f"Freshness check failed: {e}")
            return None, ""

    def _p95_remaining_rise(self, series_key: str) -> float:
        """p95 remaining heating (F) for the station's current local
        standard hour. Regime modifiers are zero until the wind/frontal
        data feeds exist; the base table is the guide's."""
        if series_key not in self.HIGH_STATION_MAP:
            return 12.0
        _, offset = self.HIGH_STATION_MAP[series_key]
        lst_tz = timezone(timedelta(hours=offset))
        hour = datetime.now(timezone.utc).astimezone(lst_tz).hour
        for band_end, val in self.P95_REMAINING_RISE:
            if hour < band_end:
                return val
        return 1.5

    def _lock_check(self, series_key: str, strike_f: float, is_less: bool,
                    side: str, running_max_f) -> Dict:
        """v17 lock condition for the CHOSEN side.

        Two decided forms:
        - breach: the rounded high has already passed the strike in the
          chosen side's favour (GT YES: round > strike; LT NO: round >=
          strike). Heating cannot undo a realised max.
        - p95 margin (heating-risk sides, GT NO and LT YES): whole-degree
          distance to the boundary must be >= p95 remaining rise.
          GT NO boundary is the strike itself (NO wins at round <= strike);
          LT YES boundary is strike - 1 (YES wins at round <= strike - 1).
          Equality passes the LT NO breach test only.
        """
        out = {'lock_ok': False, 'lock_kind': None, 'distance': None, 'p95': None}
        if running_max_f is None:
            return out
        rounded = _round_half_up(running_max_f)
        if not is_less and side == 'yes':
            if rounded > strike_f:
                out.update(lock_ok=True, lock_kind='breach')
            return out
        if is_less and side == 'no':
            if rounded >= strike_f:
                out.update(lock_ok=True, lock_kind='breach')
            return out
        # heating-risk sides
        boundary = (strike_f - 1) if is_less else strike_f
        distance = boundary - rounded
        p95 = self._p95_remaining_rise(series_key)
        out.update(distance=distance, p95=p95)
        if distance >= p95:
            out.update(lock_ok=True, lock_kind='p95_margin')
        return out

    def _city_sigma(self, series_key: str, target_date: str) -> float:
        """Per-city, per-season forecast-error sigma (v16).

        Warm season is Apr-Sep. Falls back to the settings default for
        unmapped series.
        """
        pair = self.CITY_SIGMA.get(series_key)
        if not pair:
            return float(self.settings.get('forecast_error_sd_f', 2.5) or 2.5)
        try:
            month = int(str(target_date)[5:7])
        except Exception:
            month = 6
        warm = 4 <= month <= 9
        return pair[0] if warm else pair[1]

    def _remaining_sigma(self, series_key: str, base_sigma: float) -> float:
        """Same-day remaining uncertainty (v16): sigma decays as the day's
        high forms, from base_sigma in the morning to ~0.3F by 18:00 station
        local (standard) time."""
        if series_key not in self.HIGH_STATION_MAP:
            return base_sigma
        _, offset = self.HIGH_STATION_MAP[series_key]
        lst_tz = timezone(timedelta(hours=offset))
        now_lst = datetime.now(timezone.utc).astimezone(lst_tz)
        hour = now_lst.hour + now_lst.minute / 60.0
        if hour <= 9.0:
            return base_sigma
        if hour >= 18.0:
            return 0.3
        frac = (hour - 9.0) / 9.0
        return base_sigma + (0.3 - base_sigma) * frac

    def _resolve_ensemble_forecast(
        self, series_key: str, target_date: str, adj_nws: float
    ) -> Tuple[float, float, Optional[float], bool, Dict]:
        """Apply the consensus gate and dynamic sigma to the NWS forecast.

        Returns (forecast_input, spread_f, sigma_eff_or_None, blocked, meta).
        sigma_eff None means "use the settings default". The calibrated NWS
        value stands in for the raw NWS leg inside the ensemble. When fewer
        than 3 of the 4 models report, the forecast path is BLOCKED rather
        than degrading to NWS-only: a single forecast must never carry a
        trade on its own.
        """
        meta: Dict = {}
        if not self.settings.get('ensemble_enabled', True):
            return adj_nws, 0.0, None, False, {'disabled': True}
        ens = self._fetch_ensemble_high(series_key, target_date)
        models: List[float] = []
        for key in ('nws', 'gfs', 'ecmwf', 'icon'):
            v = ens.get(key)
            if v is None:
                continue
            models.append(adj_nws if key == 'nws' else v)
        # v16: a single model never carries a trade, but 2+ models proceed
        # at half size instead of a hard block.
        size_mult = 1.0
        if len(models) < 2:
            self.logger.warning(
                f"Ensemble degraded ({len(models)}/4 models) for {series_key} "
                f"{target_date}: refusing single-forecast trade -> BLOCKED"
            )
            meta['degraded'] = True
            return adj_nws, 0.0, None, True, meta
        if len(models) < 3:
            size_mult = 0.5
            meta['degraded'] = True
            self.logger.warning(
                f"Ensemble degraded ({len(models)}/4 models) for {series_key} "
                f"{target_date}: proceeding at half size (v16 soft gate)"
            )
        spread = max(models) - min(models)
        max_spread = float(self.settings.get('ensemble_max_spread_f', 4.0) or 4.0)
        meta['models'] = {
            k: (round(ens[k], 1) if ens.get(k) is not None else None)
            for k in ('nws', 'gfs', 'ecmwf', 'icon')
        }
        meta['spread_f'] = round(spread, 2)
        # v16: wide spread is a size multiplier, not a hard block. Volatile
        # days are where a fat-tailed model beats the market.
        if spread > max_spread:
            size_mult = min(size_mult, 0.5)
            meta['wide_spread'] = True
            self.logger.warning(
                f"ENSEMBLE DISAGREEMENT {series_key} {target_date}: spread "
                f"{spread:.1f}F > {max_spread:.1f}F "
                f"(models={[f'{v:.1f}' for v in models]}) -> half size (v16 soft gate)"
            )
        forecast_in = float(median(models))
        base_sigma = self._city_sigma(series_key, target_date)
        sigma_eff = max(base_sigma, spread * 0.6)
        meta['size_mult'] = size_mult
        fresh_pref, fresh_note = self._apply_freshness_preference(
            series_key, target_date, adj_nws, ens
        )
        if fresh_pref is not None:
            self.logger.warning(
                f"FRESHNESS OVERRIDE {series_key} {target_date}: {fresh_note}"
            )
            forecast_in = fresh_pref
        meta['sigma_eff'] = round(sigma_eff, 2)
        meta['median_f'] = round(forecast_in, 2)
        self.logger.info(
            f"Ensemble {series_key} {target_date}: median {forecast_in:.1f}F, "
            f"spread {spread:.1f}F, sigma_eff {sigma_eff:.2f}"
        )
        return forecast_in, spread, sigma_eff, False, meta

    def _get_station_observed_max(
        self, station_id: str, utc_offset: int, target_date_str: str
    ) -> Optional[float]:
        """
        Fetch the observed daily max temperature for a past date from NWS
        station observations. Returns None when the date is outside the
        observations window (the endpoint only serves recent days).
        """
        try:
            import urllib.request
            lst_tz = timezone(timedelta(hours=utc_offset))
            url = f"https://api.weather.gov/stations/{station_id}/observations"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode('utf-8'))
            temps = []
            for f in data.get('features', []):
                props = f.get('properties', {})
                ts = props.get('timestamp')
                if not ts:
                    continue
                dt_lst = datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone(lst_tz)
                if dt_lst.strftime('%Y-%m-%d') == target_date_str:
                    temp_c = props.get('temperature', {}).get('value')
                    if temp_c is not None:
                        temps.append((temp_c * 9 / 5) + 32)
            if temps:
                return max(temps)
            self.logger.warning(
                f"No observations for {station_id} on {target_date_str} (outside NWS window?)"
            )
        except Exception as e:
            self.logger.warning(f"Failed to fetch observations for {station_id}: {e}")
        return None

    def update_nws_calibration(self, trade_id: int) -> bool:
        """
        Settlement hook: after a KXHIGH trade settles, compare the NWS forecast
        logged at entry against that date's observed max temp and fold the
        error (actual - forecast) into the per-series/per-season calibration table.

        WHERE TO CALL: there is no live settlement writer yet (the 6am settlement
        sync cron / sync_outcomes.py is still a template). Call this once per
        settled trade_id right after its outcome is recorded, e.g. at the end of
        the settlement sync loop:
            trader.update_nws_calibration(trade_id)

        Returns True when a calibration sample was recorded.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            row = conn.execute(
                "SELECT market_ticker, nws_forecast_f FROM trades WHERE trade_id = ?",
                (trade_id,),
            ).fetchone()
            conn.close()
        except Exception as e:
            self.logger.warning(f"Calibration update failed: cannot read trade {trade_id}: {e}")
            return False

        if not row or row[1] is None:
            self.logger.info(f"Calibration: trade {trade_id} has no logged NWS forecast — skipping")
            return False

        market_ticker, forecast_f = row[0], float(row[1])
        series_key = (market_ticker or '').split('-')[0].upper()
        if series_key not in self.HIGH_STATION_MAP:
            self.logger.info(f"Calibration: trade {trade_id} series {series_key} not modeled — skipping")
            return False

        target_date = self._parse_ticker_date(market_ticker)
        if not target_date:
            self.logger.warning(f"Calibration: trade {trade_id} ticker date unparsable — skipping")
            return False

        station_id, utc_offset = self.HIGH_STATION_MAP[series_key]
        observed_max = self._get_station_observed_max(station_id, utc_offset, target_date)
        if observed_max is None:
            return False

        error = observed_max - forecast_f
        season = self._season_for_date(target_date)
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute(
                """
                INSERT INTO nws_calibration (series_ticker, season, sample_count, bias_sum)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(series_ticker, season)
                DO UPDATE SET sample_count = sample_count + 1,
                              bias_sum = bias_sum + excluded.bias_sum
                """,
                (series_key, season, error),
            )
            conn.commit()
            conn.close()
            self.logger.info(
                f"Calibration: {series_key} {season} sample recorded "
                f"(forecast {forecast_f:.1f}F, observed {observed_max:.1f}F, error {error:+.1f}F)"
            )
            return True
        except Exception as e:
            self.logger.warning(f"Calibration: failed to upsert sample for trade {trade_id}: {e}")
            return False

    def _load_current_settings(self) -> Dict:
        """Load most recent settings version"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            SELECT version_id, config_json
            FROM settings_versions
            ORDER BY version_id DESC
            LIMIT 1
        """)
        row = cursor.fetchone()
        conn.close()

        if row:
            config = json.loads(row[1])
            config['version_id'] = row[0]
            return config
        else:
            # Default config
            return {
                'version_id': 1,
                'daily_max_spend_usd': 30,
                'daily_max_loss_usd': 30,
                'risk_level': 'aggressive',
                'min_expected_edge': 4,
                'min_liquidity': 5000,
                'max_spread': 0.03,
                'force_daily_trade': False,
                'learning_enabled': True,
                'entry_price_min_cents': 70,
                'entry_price_max_cents': 95,
                'event_mode_size_multiplier': 1.25,
                'max_concurrent_positions': 3,
                'trading_mode': 'safe',
                'entry_price_min_cents_aggressive': 30,
                'aggressive_target_usd': 100.0,
                'aggressive_stop_usd': 25.0,
                'forecast_error_sd_f': 2.5,
                'same_day_snipe_only': True,
                'ensemble_enabled': True,
                'ensemble_max_spread_f': 4.0,
            }

    def _fetch_live_fills(self, page_limit: int = 20) -> List:
        """Fetch recent fills from Kalshi API and patch string float values."""
        from kalshi_real import KalshiRealTrader

        trader = KalshiRealTrader()
        fills = []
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
                            fill.count = int(float(count_fp))
                        side = getattr(fill, 'side', '') or ''
                        if side.lower() == 'yes':
                            price_val = raw_fill.get('yes_price_dollars')
                        else:
                            price_val = raw_fill.get('no_price_dollars')
                        if price_val is not None:
                            fill.price = float(price_val)
            except Exception as e:
                self.logger.error(f"Failed to patch fills with raw float keys: {e}")

            fills.extend(batch)
            cursor = response.cursor
            if not cursor:
                break
        fills.sort(key=lambda x: x.created_time)
        return fills

    def _fetch_live_settlements(self, page_limit: int = 20) -> List:
        """Fetch recent settlements from Kalshi API and patch string float values."""
        from kalshi_real import KalshiRealTrader

        trader = KalshiRealTrader()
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

            # Fetch raw JSON to map fp string fields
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
                        yes_count_fp = raw_s.get('yes_count_fp')
                        if yes_count_fp is not None:
                            s.yes_count = int(float(yes_count_fp))
                        no_count_fp = raw_s.get('no_count_fp')
                        if no_count_fp is not None:
                            s.no_count = int(float(no_count_fp))
            except Exception as e:
                self.logger.error(f"Failed to patch settlements with raw float keys: {e}")

            settlements.extend(batch)
            cursor = response.cursor
            if not cursor:
                break
        settlements = [s for s in settlements if s.settled_time]
        settlements.sort(key=lambda x: x.settled_time)
        return settlements

    def _build_settled_contract_records(self, fills: List, settlements: List) -> List[Dict]:
        """
        Build per-contract settlement records by matching fills FIFO to settlements.
        This yields realized win/loss and PnL data for guardrail calculations.
        """
        inventory = defaultdict(lambda: {'yes': [], 'no': []})
        records: List[Dict] = []

        for fill in fills:
            ticker = fill.ticker
            side = (fill.side or '').lower()
            action = (fill.action or '').lower()
            count = int(fill.count or 0)
            price = float(fill.price or 0.0)  # dollars
            if count <= 0 or side not in ('yes', 'no'):
                continue
            lots = inventory[ticker][side]
            if action == 'buy':
                lots.append([count, price, fill.created_time])
            elif action == 'sell':
                need = count
                while need > 0 and lots:
                    take = min(need, lots[0][0])
                    lots[0][0] -= take
                    need -= take
                    if lots[0][0] == 0:
                        lots.pop(0)

        for settlement in settlements:
            ticker = settlement.ticker
            settled_time = settlement.settled_time
            yes_count = int(settlement.yes_count or 0)
            no_count = int(settlement.no_count or 0)
            total_count = yes_count + no_count
            if total_count <= 0:
                continue
            total_revenue = float(settlement.revenue or 0) / 100.0
            category = self._normalize_category_from_ticker(ticker)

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
                        'event_key': self._event_key(ticker),
                        'category': category,
                        'entry_price_cents': entry_price_cents,
                        'price_band': self._price_band(entry_price_cents),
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

    @staticmethod
    def _take_recent_contracts(records: List[Dict], max_contracts: int) -> List[Dict]:
        """Take the most recent N contracts (supports rows with count > 1)."""
        selected: List[Dict] = []
        remaining = max_contracts
        for row in records:
            if remaining <= 0:
                break
            take = min(remaining, int(row['count']))
            if take <= 0:
                continue
            scale = take / float(row['count'])
            selected.append({
                **row,
                'count': take,
                'basis': row['basis'] * scale,
                'revenue': row['revenue'] * scale,
                'pnl': row['pnl'] * scale,
            })
            remaining -= take
        return selected

    @staticmethod
    def _calc_stats(records: List[Dict]) -> Dict:
        contracts = sum(int(r['count']) for r in records)
        pnl = sum(float(r['pnl']) for r in records)
        basis = sum(float(r['basis']) for r in records)
        wins = sum(int(r['count']) for r in records if float(r['pnl']) > 1e-9)
        losses = sum(int(r['count']) for r in records if float(r['pnl']) < -1e-9)
        win_rate = (wins / contracts * 100.0) if contracts else 0.0
        roi = (pnl / basis * 100.0) if basis > 0 else 0.0
        return {
            'contracts': contracts,
            'wins': wins,
            'losses': losses,
            'pnl': pnl,
            'basis': basis,
            'win_rate': win_rate,
            'roi': roi,
        }

    def _refresh_guardrails_from_live_data(self):
        """Update runtime guardrails from live settlements and fills."""
        self.logger.info("=== REFRESHING GUARDRAILS FROM LIVE DATA ===")
        try:
            fills = self._fetch_live_fills()
            settlements = self._fetch_live_settlements()
        except Exception as e:
            self.logger.warning(f"Guardrail refresh skipped (API issue): {e}")
            return

        # Build event-side history from executed buys.
        self.event_side_history = defaultdict(set)
        for fill in fills:
            if (fill.action or '').lower() != 'buy':
                continue
            side = (fill.side or '').lower()
            if side not in ('yes', 'no'):
                continue
            self.event_side_history[self._event_key(fill.ticker)].add(side)

        records = self._build_settled_contract_records(fills, settlements)
        if not records:
            self.logger.info("No settled records available for guardrail updates")
            return

        # Rule 25: churn/order fragmentation
        recent_buys = [f for f in fills if (f.action or '').lower() == 'buy']
        tail = recent_buys[-30:]
        if tail:
            one_contract = sum(1 for f in tail if int(f.count or 0) == 1)
            self.churn_control_active = (one_contract / len(tail)) >= 0.80
        else:
            self.churn_control_active = False
        self.state['churn_control_active'] = self.churn_control_active

        # Rule 24: off-window session losses (settled today, entries outside window)
        local_today = self._now_local().date()
        self.off_window_losses_today = sum(
            int(r['count'])
            for r in records
            if float(r['pnl']) < -1e-9
            and r['settled_time'].astimezone(self.local_tz).date() == local_today
            and not self._is_primary_window_time(r.get('entry_time'), self.local_tz)
        )
        self.state['off_window_losses_today'] = self.off_window_losses_today

        # Rule 22: category quarantine from settled outcomes
        now_utc = datetime.now(timezone.utc)
        self.category_quarantines = {
            cat: exp for cat, exp in self.category_quarantines.items() if exp > now_utc and cat != 'climate_weather'
        }
        by_category = defaultdict(list)
        for row in records:
            by_category[row['category']].append(row)
        for category, rows in by_category.items():
            if category == 'climate_weather':
                continue
            stats = self._calc_stats(self._take_recent_contracts(rows, 50))
            if stats['contracts'] >= 20 and stats['win_rate'] < 40.0 and stats['pnl'] < -3.0:
                self.category_quarantines[category] = now_utc + timedelta(days=7)

        # Rule 23: category x price-band matrix gate
        matrix_rows = self._take_recent_contracts(records, 200)
        grouped = defaultdict(list)
        for row in matrix_rows:
            grouped[(row['category'], row['price_band'])].append(row)
        self.blocked_cells = set()
        for key, rows in grouped.items():
            category, price_band = key
            if category == 'climate_weather':
                continue
            stats = self._calc_stats(rows)
            if stats['contracts'] >= 8 and stats['win_rate'] <= 35.0 and stats['roi'] <= -30.0:
                self.blocked_cells.add(key)

        # Rule 27: settlement-first adaptive mode trigger
        settled_contracts = sum(int(r['count']) for r in records)
        last_checkpoint = int(self.state.get('guardrail_last_settled_contracts', 0))
        if settled_contracts - last_checkpoint >= 10:
            latest60 = self._take_recent_contracts(records, 60)
            stats60 = self._calc_stats(latest60)
            latest30 = self._take_recent_contracts(records, 30)
            stats30 = self._calc_stats(latest30)
            if stats60['contracts'] >= 60 and stats60['win_rate'] < 45.0 and stats60['pnl'] < 0:
                self.profit_priority_mode = True
            elif (
                self.profit_priority_mode
                and stats30['contracts'] >= 30
                and stats30['win_rate'] >= 52.0
                and stats30['pnl'] > 0
            ):
                self.profit_priority_mode = False
            self.state['guardrail_last_settled_contracts'] = settled_contracts
            self.state['profit_priority_mode'] = self.profit_priority_mode

        # Persist state
        self.state['category_quarantines'] = {
            cat: exp.astimezone(timezone.utc).isoformat()
            for cat, exp in self.category_quarantines.items()
        }
        self.state['blocked_cells'] = [
            {'category': cat, 'price_band': band}
            for cat, band in sorted(self.blocked_cells)
        ]
        self._save_state()

        self.logger.info(
            "Guardrails updated: quarantines=%d blocked_cells=%d churn=%s off_window_losses_today=%d profit_priority=%s",
            len(self.category_quarantines),
            len(self.blocked_cells),
            self.churn_control_active,
            self.off_window_losses_today,
            self.profit_priority_mode,
        )

    def _entry_band(self):
        """Return (band_min_cents, band_max_cents) for the current trading mode.

        Aggressive (bankroll-builder) mode widens the floor to 30c for higher
        ROI per dollar; safe mode keeps the 70c floor. The 95c cap is fixed.
        """
        band_max = int(self.settings.get('entry_price_max_cents', 95) or 95)
        if str(self.settings.get('trading_mode', 'safe')).lower() == 'aggressive':
            band_min = int(self.settings.get('entry_price_min_cents_aggressive', 30) or 30)
        else:
            band_min = int(self.settings.get('entry_price_min_cents', 70) or 70)
        return band_min, band_max

    def _check_bankroll_ratchet(self) -> None:
        """Auto-ratchet: flip aggressive -> safe when the target or stop is hit.

        Runs at the start of every workflow, before preflight. One-time and
        durable: the flip is persisted as a new settings_versions row, so it
        survives restarts and is picked up by _load_current_settings.
        """
        self._mode_flip_pending = None
        if str(self.settings.get('trading_mode', 'safe')).lower() != 'aggressive':
            return
        target = float(self.settings.get('aggressive_target_usd', 100.0) or 100.0)
        stop = float(self.settings.get('aggressive_stop_usd', 25.0) or 25.0)
        try:
            from kalshi_real import KalshiRealTrader
            resp = KalshiRealTrader().get_balance()
            balance_usd = float(getattr(resp, 'balance', 0) or 0) / 100.0
        except Exception as e:
            self.logger.warning(f"Ratchet check skipped: balance fetch failed ({e})")
            return
        if balance_usd >= target:
            self._flip_to_safe('BANKROLL TARGET HIT', balance_usd,
                               f'balance ${balance_usd:.2f} >= target ${target:.2f}')
        elif balance_usd <= stop:
            self._flip_to_safe('STOP-LOSS HIT', balance_usd,
                               f'balance ${balance_usd:.2f} <= stop ${stop:.2f}')
        else:
            self.logger.info(
                f"Ratchet check: aggressive mode, balance ${balance_usd:.2f} "
                f"(target ${target:.2f} / stop ${stop:.2f}) - holding")

    def _flip_to_safe(self, trigger: str, balance_usd: float, detail: str) -> None:
        """Persist a one-time aggressive -> safe mode flip.

        Persistence mechanism: a new settings_versions row with
        trading_mode='safe'. _load_current_settings always reads the latest
        version, so every future run starts in safe mode with no extra code.
        A pending-notification flag is also written to strategy_state.json for
        the cron worker, which notifies the operator once and clears it.
        """
        new_config = dict(self.settings)
        new_config.pop('version_id', None)
        new_config['trading_mode'] = 'safe'
        from_vid = self.settings_version_id
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute("""
                INSERT INTO settings_versions (config_json, reason, evidence_summary)
                VALUES (?, ?, ?)
            """, (
                json.dumps(new_config),
                f"Auto-ratchet: {trigger}",
                detail,
            ))
            new_vid = cursor.lastrowid
            conn.execute("""
                INSERT INTO strategy_updates (
                    from_version_id, to_version_id, change_type, change_summary,
                    change_details_json, sample_size, evidence_score,
                    reasoning, met_minimum_sample, met_consistency_threshold,
                    met_significance_threshold
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                from_vid,
                new_vid,
                'mode_flip',
                f"trading_mode aggressive -> safe ({trigger})",
                json.dumps({'trading_mode': {'from': 'aggressive', 'to': 'safe'},
                            'trigger': trigger, 'balance_usd': round(balance_usd, 2)}),
                0, 1.0,
                f"Bankroll ratchet fired: {detail}. Aggressive phase ended.",
                1, 1, 1,
            ))
            conn.commit()
        finally:
            conn.close()
        self.settings['trading_mode'] = 'safe'
        self.settings['version_id'] = new_vid
        self.settings_version_id = new_vid
        flip_msg = (f"MODE FLIP: {trigger} at ${balance_usd:.2f} - trading_mode "
                    f"aggressive -> safe (settings v{new_vid}). {detail}")
        self.logger.warning(flip_msg)
        self._mode_flip_pending = {
            'trigger': trigger,
            'balance_usd': round(balance_usd, 2),
            'detail': detail,
            'settings_version': new_vid,
            'at': datetime.now(timezone.utc).isoformat(),
        }
        try:
            state = {}
            if os.path.exists(STATE_PATH):
                with open(STATE_PATH, 'r') as f:
                    state = json.load(f)
            state['pending_mode_flip_notification'] = self._mode_flip_pending
            with open(STATE_PATH, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            self.logger.error(f"Could not persist mode-flip notification flag: {e}")

    def _relog_pending_flip(self) -> None:
        """Re-log any unacknowledged mode flip so it lands in the log tail.

        The scheduler notifies the operator on the flip and clears the flag in
        strategy_state.json; until then every run surfaces it again.
        """
        try:
            if not os.path.exists(STATE_PATH):
                return
            with open(STATE_PATH, 'r') as f:
                state = json.load(f)
            pending = state.get('pending_mode_flip_notification')
            if pending:
                self.logger.warning(
                    "MODE FLIP (pending notification): %s at $%.2f - now in SAFE mode. %s",
                    pending.get('trigger'), float(pending.get('balance_usd', 0) or 0),
                    pending.get('detail', ''))
        except Exception as e:
            self.logger.warning(f"Could not check pending mode-flip flag: {e}")

    def _bump_settings_version(
        self, reason: str, changes: Dict,
        change_type: str = 'parameter_adjustment', summary: str = '',
    ) -> int:
        """Persist a durable settings change as a new settings_versions row.

        Same persistence mechanism as the bankroll ratchet: _load_current_settings
        always reads the latest version, so every future run picks it up.
        """
        new_config = dict(self.settings)
        new_config.pop('version_id', None)
        new_config.update(changes)
        from_vid = self.settings_version_id
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute("""
                INSERT INTO settings_versions (config_json, reason, evidence_summary)
                VALUES (?, ?, ?)
            """, (
                json.dumps(new_config),
                reason,
                summary or reason,
            ))
            new_vid = cursor.lastrowid
            conn.execute("""
                INSERT INTO strategy_updates (
                    from_version_id, to_version_id, change_type, change_summary,
                    change_details_json, sample_size, evidence_score,
                    reasoning, met_minimum_sample, met_consistency_threshold,
                    met_significance_threshold
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                from_vid,
                new_vid,
                change_type,
                summary or reason,
                json.dumps(changes),
                0, 1.0,
                reason,
                1, 1, 1,
            ))
            conn.commit()
        finally:
            conn.close()
        self.settings = new_config
        self.settings['version_id'] = new_vid
        self.settings_version_id = new_vid
        self.logger.info(f"Settings bumped to v{new_vid}: {reason}")
        return new_vid

    def _reconcile_external_positions(self, kalshi_trader) -> int:
        """Import exchange positions missing from the ledger.

        Another client (another scheduler or a manual trade) can hold
        positions this ledger never recorded. Those are invisible to
        exposure accounting, settlement tracking, and calibration, so
        import them as external rows instead of pretending they do not
        exist. Marked with signal_sources=["external"] and zeroed thesis
        fields; never re-imported twice (idempotent on open tickers).
        """
        from kalshi_real import REQUEST_TIMEOUT
        try:
            conn = sqlite3.connect(self.db_path)
            db_tickers = {r[0] for r in conn.execute(
                "SELECT market_ticker FROM trades WHERE status = 'open'")}
            conn.close()
        except Exception as e:
            self.logger.warning("External reconcile: DB read failed: %s", e)
            return 0

        live_tickers = [t for t in (getattr(self, 'open_position_tickers', None) or []) if t]
        foreign = [t for t in live_tickers if t not in db_tickers]
        if not foreign:
            return 0

        self.logger.warning(
            "External reconcile: %d live position(s) not in ledger: %s",
            len(foreign), foreign)

        try:
            fills_resp = kalshi_trader._with_retries(
                lambda: kalshi_trader.portfolio.get_fills_with_http_info(
                    limit=200, _request_timeout=REQUEST_TIMEOUT).data,
                op="reconcile_fills")
            all_fills = getattr(fills_resp, 'fills', None) or []
        except Exception as e:
            self.logger.warning("External reconcile: fills fetch failed: %s", e)
            return 0

        imported = 0
        for ticker in foreign:
            try:
                # Aggregate this ticker's fills into one entry lot.
                qty = 0.0
                cost = 0.0
                fees = 0.0
                side = None
                for f in all_fills:
                    if getattr(f, 'ticker', '') != ticker:
                        continue
                    fside = (getattr(f, 'side', '') or '').lower()
                    fcount = float(getattr(f, 'count', 0) or 0)
                    fprice = float(getattr(f, 'price', 0) or 0)
                    if fcount <= 0 or fprice <= 0:
                        continue
                    side = fside or side
                    qty += fcount
                    cost += fcount * fprice
                    # taker fee estimate matches the bot's own accounting
                    fees += 0.0
                if qty <= 0 or not side:
                    # Fall back to order-level detail (clean fp/dollar fields)
                    order_ids = list(dict.fromkeys(
                        str(getattr(f, 'order_id', '')) for f in all_fills
                        if getattr(f, 'ticker', '') == ticker and getattr(f, 'order_id', '')))
                    for oid in order_ids:
                        od = kalshi_trader.get_order_details(oid, ticker)
                        if not od:
                            continue
                        side = (od.get('outcome_side') or od.get('side') or side)
                        q = float(od.get('fill_count_fp') or 0)
                        qty += q
                        cost += float(od.get('taker_fill_cost_dollars') or 0) + float(od.get('maker_fill_cost_dollars') or 0)
                        fees += float(od.get('taker_fees_dollars') or 0) + float(od.get('maker_fees_dollars') or 0)
                if qty <= 0 or not side:
                    self.logger.warning(
                        "External reconcile: could not reconstruct entry for %s", ticker)
                    continue
                entry_price_cents = (cost / qty) * 100.0

                meta = {}
                try:
                    meta = self._fetch_json_with_retry(
                        f'{self.api_base_url}/markets/{ticker}',
                        attempts=2, timeout=15, require_key=None).get('market', {})
                except Exception as e:
                    self.logger.warning(
                        "External reconcile: market meta failed for %s: %s", ticker, e)

                conn = sqlite3.connect(self.db_path)
                conn.execute("""
                    INSERT INTO trades (
                        run_id, settings_version_id, market_ticker, market_title,
                        market_category, series_ticker, side, entry_price,
                        quantity, requested_quantity, order_id, order_ids_json,
                        target_cost_usd, fees_usd, cost_usd,
                        our_probability, market_probability,
                        edge_points, bid_ask_spread, volume_24h, liquidity_usd,
                        signal_confidence, signal_sources,
                        expected_settlement_time, settlement_source, status
                    ) VALUES (
                        :run_id, :settings_version_id, :market_ticker, :market_title,
                        :market_category, :series_ticker, :side, :entry_price,
                        :quantity, :requested_quantity, :order_id, :order_ids_json,
                        :target_cost_usd, :fees_usd, :cost_usd,
                        :our_probability, :market_probability,
                        :edge_points, :bid_ask_spread, :volume_24h, :liquidity_usd,
                        :signal_confidence, :signal_sources,
                        :expected_settlement_time, :settlement_source, 'open'
                    )
                """, {
                    'run_id': self.run_id,
                    'settings_version_id': self.settings_version_id,
                    'market_ticker': ticker,
                    'market_title': meta.get('title', ''),
                    'market_category': 'climate_weather',
                    'series_ticker': meta.get('event_ticker', ''),
                    'side': side,
                    'entry_price': entry_price_cents,
                    'quantity': qty,
                    'requested_quantity': qty,
                    'order_id': None,
                    'order_ids_json': json.dumps([]),
                    'target_cost_usd': cost,
                    'fees_usd': fees,
                    'cost_usd': cost,
                    'our_probability': None,
                    'market_probability': entry_price_cents / 100.0,
                    'edge_points': None,
                    'bid_ask_spread': 0,
                    'volume_24h': 0,
                    'liquidity_usd': 0,
                    'signal_confidence': 0,
                    'signal_sources': json.dumps(["external"]),
                    'expected_settlement_time': meta.get('close_time'),
                    'settlement_source': 'Kalshi',
                })
                conn.commit()
                conn.close()
                imported += 1
                self.logger.info(
                    "External reconcile: imported %s %s %.0f @ %.1f¢ ($%.2f) as external",
                    ticker, side, qty, entry_price_cents, cost)
            except Exception as e:
                self.logger.warning(
                    "External reconcile: failed for %s: %s", ticker, e)
        return imported

    def run_daily_workflow(self, scan_only: bool = False):
        """Execute complete daily trading workflow (holds the trader lock so
        the 5-minute pending flusher never races it)."""
        self._take_trader_lock()
        try:
            return self._run_daily_workflow_inner(scan_only=scan_only)
        finally:
            self._release_trader_lock()

    def _run_daily_workflow_inner(self, scan_only: bool = False):
        """Execute complete daily trading workflow"""
        self.logger.info(f"=== DAILY WORKFLOW START - Run ID: {self.run_id} ===")
        self.logger.info(f"Settings: {json.dumps(self.settings, indent=2)}")
        # Set when a trade intent is preserved in pending_orders after a
        # transient order failure (surfaced loudly at end of run).
        self.trade_queued_this_run = False

        # Step -1: Bankroll ratchet (before preflight) - flips aggressive->safe
        # once the $100 target or $25 stop is hit. Durable across runs.
        self._check_bankroll_ratchet()
        # Surface any unacknowledged flip so the cron worker sees it in the tail
        self._relog_pending_flip()

        # Step 0: Preflight
        if not self._preflight_checks():
            self.logger.warning("Preflight failed - aborting")
            return

        # Step 0b: Reconcile external positions (other schedulers or manual trades)
        # into the ledger so exposure and settlement tracking see them.
        try:
            from kalshi_real import KalshiRealTrader
            _reconciler = KalshiRealTrader()
            _n = self._reconcile_external_positions(_reconciler)
            if _n:
                self.logger.warning(
                    "Reconciled %d external position(s) into the ledger", _n)
        except Exception as e:
            self.logger.warning("External reconcile failed (non-fatal): %s", e)

        # Step 1: Process any settled trades (run postmortems)
        self._process_settled_trades()

        # Step 2: Check for learning updates
        self._check_for_strategy_updates()

        # Step 3: Refresh live guardrails from settled outcomes
        self._refresh_guardrails_from_live_data()

        # Step 4: Discover markets
        markets = self._discover_markets()

        if not markets:
            self.logger.warning("No markets available at all")
            self._log_exposure()
            return

        # Step 5: Score and rank markets that pass hard risk gates
        scored_markets = self._score_all_markets(markets)

        # Step 5b: Cross-strike arb scan (forecast-free, risk-free locks).
        # Arb candidates carry their own profit gate (locked profit > 0 after
        # fees) and bypass the probabilistic edge floor; they compete for the
        # same position slots, risk-free first.
        held_arbs = self._held_arb_pair_keys()
        arb_candidates = [
            a for a in self._scan_cross_strike_arbs(markets)
            if a['ticker'] not in held_arbs
        ]
        if arb_candidates:
            self.logger.info("ARB SCAN: %d locked spread(s) available", len(arb_candidates))

        if not scored_markets and not arb_candidates:
            self.logger.warning("No markets passed guardrails - NO TRADE")
            self._log_exposure()
            return

        # Hard edge-floor gate: only candidates with real modeled edge may trade.
        # (Arb candidates skip this gate; their gate is locked profit > 0.)
        min_edge = float(self.settings.get('min_expected_edge', 4) or 4)
        # v17: live eligibility is arbs + decided locks (T0) only.
        eligible = list(arb_candidates)
        eligible += [
            m for m in scored_markets
            if m.get('tier') == 'T0'
            and float(m.get('edge_points', 0) or 0) >= float(
                m.get('tier_edge_floor') or min_edge)
        ]
        # Benched forecast candidates go to the paper book.
        self._log_paper_candidates([
            m for m in scored_markets
            if m.get('tier') == 'PAPER'
            and float(m.get('edge_points', 0) or 0) >= float(
                m.get('tier_edge_floor') or min_edge)
        ])
        if not eligible:
            best = scored_markets[0]
            self.logger.warning(
                "No candidate meets %.1f%% edge floor (best: %s at %.1f%%) - NO TRADE",
                min_edge, best.get('ticker'), float(best.get('edge_points', 0) or 0),
            )
            self._log_exposure()
            self.logger.info("=== DAILY WORKFLOW COMPLETE (no trade: below edge floor) ===")
            return
        eligible.sort(key=lambda m: float(m.get('trade_score', 0) or 0), reverse=True)

        # Step 5c: Pending-order retries. Trade intents lost to transient
        # network failures are re-scored through the same pipeline; only a
        # ticker that STILL clears the edge floor is retried, with its
        # original client_order_id (idempotent: can never double-place).
        # Tickers that no longer qualify are dropped, never traded.
        rescored_pending: List[Dict] = []
        try:
            pending_due = self._pending_orders_due()
        except Exception as e:
            self.logger.warning("Pending-order check failed (non-fatal): %s", e)
            pending_due = []
        if pending_due:
            scored_by_ticker = {m.get('ticker'): m for m in scored_markets}
            held = set(self.open_position_tickers or [])
            for p in pending_due:
                ticker = p.get('ticker')
                if ticker in held:
                    # The order may have landed despite the timeout; the
                    # external reconcile (Step 0b) already imported it.
                    # Do not re-buy.
                    self._drop_pending_order(p['id'], 'already_held')
                    continue
                m = scored_by_ticker.get(ticker)
                if m and m.get('tier') == 'T0' and float(m.get('edge_points', 0) or 0) >= min_edge:
                    retry = dict(m)
                    retry['pending_client_order_id'] = p['client_order_id']
                    retry['pending_row_id'] = p['id']
                    rescored_pending.append(retry)
                    self.logger.error(
                        "PENDING RETRY: %s re-scored at %.1f%% edge; retrying "
                        "placement with original idempotency key",
                        ticker, float(retry.get('edge_points', 0) or 0))
                else:
                    self._drop_pending_order(p['id'], 'no_longer_eligible')
        if rescored_pending:
            # Dedupe: the fresh scan may contain the same ticker. Arbs stay
            # first (risk-free), then pending retries, then fresh candidates.
            pending_tickers = {m.get('ticker') for m in rescored_pending}
            arbs = [m for m in eligible if m.get('is_arb')]
            fresh = [m for m in eligible
                     if not m.get('is_arb') and m.get('ticker') not in pending_tickers]
            eligible = arbs + rescored_pending + fresh
        scored_markets = eligible

        # Step 6: Select up to N decorrelated candidates (multi-position support)
        selected = self._select_trade_candidates(scored_markets)

        if not selected:
            self.logger.warning("No selectable candidates (slots full or tickers already held) - NO TRADE")
            self._log_exposure()
            self.logger.info("=== DAILY WORKFLOW COMPLETE (no trade: capacity) ===")
            return

        self.logger.info("=== TRADE CANDIDATES SELECTED (%d) ===", len(selected))
        for m in selected:
            self.logger.info(
                "  - %s | score %.2f | edge %.1f%% | %s",
                m.get('ticker'), float(m.get('trade_score', 0) or 0),
                float(m.get('edge_points', 0) or 0), (m.get('title') or '')[:50],
            )

        # Step 7: Execute each selected trade through the existing execution path.
        # _execute_trade re-fetches live balance per call, so later trades in
        # this run are naturally throttled as margin gets tied up.
        if scan_only:
            self.logger.info("Scan-only mode: trade execution skipped.")
        else:
            for m in selected:
                try:
                    if m.get('is_arb'):
                        trade_id = self._execute_arb(m)
                    else:
                        trade_id = self._execute_trade(
                            m,
                            client_order_id_base=m.get('pending_client_order_id'),
                        )
                    if trade_id:
                        self.logger.info(f"✓ Trade executed: ID {trade_id} ({m.get('ticker')})")
                        self.open_position_tickers.append(m.get('ticker', ''))
                        self.open_position_count += 1
                        if m.get('pending_row_id'):
                            self._mark_pending_filled(m['pending_row_id'])
                    else:
                        self.logger.warning(f"No trade executed for {m.get('ticker')} after execution gates")
                except TradeQueued as q:
                    # Transient failure; the intent is preserved in
                    # pending_orders for the next run. Keep going with the
                    # remaining candidates.
                    self.logger.error("TRADE QUEUED: %s", q)
                    self.trade_queued_this_run = True
                    continue

        # Step 8: Exposure summary
        self._log_exposure()
        if self.trade_queued_this_run:
            self.logger.error(
                "=== TRADE QUEUED (transient order failure; preserved for next run) ===")
        self.logger.info("=== DAILY WORKFLOW COMPLETE ===")

    def _series_from_ticker(self, ticker: str) -> str:
        """Fallback series identifier when event_ticker is missing."""
        return (ticker or '').split('-')[0]

    def _select_trade_candidates(self, scored_markets: List[Dict]) -> List[Dict]:
        """Greedy decorrelated multi-select.

        Picks up to (max_concurrent_positions - open_position_count) top-scoring
        markets, never re-entering a held ticker. Pass 1 takes at most one
        contract per series (decorrelation); pass 2 fills leftover slots with
        the best remaining scorers regardless of series.
        """
        max_pos = int(self.settings.get('max_concurrent_positions', 3) or 3)
        held = set(self.open_position_tickers or [])
        slots = max(0, max_pos - self.open_position_count)
        self.logger.info(f"Position capacity: {self.open_position_count}/{max_pos} held, {slots} slots free")

        selected: List[Dict] = []
        if slots > 0:
            used_series: Set[str] = set()
            for pass_no in (1, 2):
                for m in scored_markets:
                    if len(selected) >= slots:
                        break
                    if m in selected:
                        continue
                    ticker = m.get('ticker', '')
                    if not ticker or ticker in held:
                        continue
                    series = m.get('event_ticker') or self._series_from_ticker(ticker)
                    if series in used_series and (pass_no == 1 or m.get('tier')):
                        continue
                    used_series.add(series)
                    selected.append(m)
        return selected

    def _log_exposure(self):
        """Log total capital exposure: deployed in open DB trades + available balance."""
        try:
            conn = sqlite3.connect(self.db_path)
            row = conn.execute(
                "SELECT COALESCE(SUM(cost_usd), 0) FROM trades WHERE status = 'open'"
            ).fetchone()
            conn.close()
            deployed = float(row[0] or 0)
        except Exception as e:
            self.logger.warning(f"Exposure log: DB read failed: {e}")
            deployed = 0.0
        avail = 0.0
        try:
            from kalshi_real import KalshiRealTrader
            balance_resp = KalshiRealTrader().get_balance()
            avail = float(getattr(balance_resp, 'balance', 0) or 0) / 100.0
        except Exception as e:
            self.logger.warning(f"Exposure log: balance fetch failed: {e}")
        self.logger.info(f"Exposure: ${deployed:.2f} deployed / ${avail:.2f} available")

    def _preflight_checks(self) -> bool:
        """Preflight validation"""
        self.logger.info("=== PREFLIGHT CHECKS ===")

        # Check pause file
        if os.path.exists(PAUSE_PATH):
            self.logger.warning("PAUSE file detected")
            return False

        # Check API (validated + retried: a truncated status body used to
        # fail preflight and raise a false alarm)
        try:
            status = self._fetch_json_with_retry(
                f'{self.api_base_url}/exchange/status', attempts=3, timeout=10,
                require_key='trading_active')
            if not status.get('trading_active'):
                self.logger.warning("Trading not active on Kalshi")
                return False
            self.logger.info("✓ API reachable")
        except Exception as e:
            self.logger.error(f"API check failed: {e}")
            return False

        # Multi-position guard: allow up to max_concurrent_positions open at once.
        # (Replaces the old 1-trade-per-day / 1-position-at-a-time regime.)
        max_pos = int(self.settings.get('max_concurrent_positions', 3) or 3)
        self.open_position_tickers = []
        self.open_position_count = 0
        self.live_position_check_ok = False
        todays_tickers: List[str] = []
        try:
            # 1. Database: which tickers did we already trade today (fallback guardrail)
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT market_ticker, entry_time FROM trades ORDER BY entry_time DESC LIMIT 50")
            recent_trades = cursor.fetchall()
            conn.close()

            local_today = self._now_local().date()
            for r in recent_trades:
                entry_str = r['entry_time']
                try:
                    # Parse UTC string from database
                    dt = datetime.strptime(entry_str, '%Y-%m-%d %H:%M:%S')
                    dt_utc = dt.replace(tzinfo=timezone.utc)
                    local_entry_date = dt_utc.astimezone(self.local_tz).date()
                    if local_entry_date == local_today and r['market_ticker']:
                        todays_tickers.append(r['market_ticker'])
                except Exception as parse_err:
                    self.logger.warning(f"Could not parse entry_time {entry_str}: {parse_err}")
        except Exception as db_err:
            self.logger.error(f"Duplicate check: Database lookup failed: {db_err}")
            return False

        try:
            from kalshi_real import KalshiRealTrader
            kalshi_trader = KalshiRealTrader()

            # 2. Check live positions on Kalshi — abort only when at capacity
            positions = kalshi_trader.get_positions()
            pos_list = getattr(positions, 'positions', []) or []
            self.open_position_tickers = [getattr(p, 'ticker', '') for p in pos_list if getattr(p, 'ticker', '')]
            self.open_position_count = len(self.open_position_tickers)
            self.live_position_check_ok = True
            if self.open_position_count >= max_pos:
                self.logger.warning(f"Too many open positions ({self.open_position_count}/{max_pos}) — aborting")
                return False
            self.logger.info(f"Open positions: {self.open_position_count}/{max_pos} — proceeding")

            # 3. Check live resting orders on Kalshi
            orders_resp = kalshi_trader.get_orders(status='resting')
            orders_list = getattr(orders_resp, 'orders', []) or []
            if len(orders_list) > 0:
                self.logger.warning(f"Duplicate check: Active resting orders exist on Kalshi ({len(orders_list)} orders) -> NO TRADE")
                return False
        except Exception as api_err:
            self.logger.warning(f"Duplicate check: Live exchange check failed: {api_err}. Proceeding with database guardrail.")
            # Fallback: treat today's executed tickers as occupied slots
            if len(todays_tickers) >= max_pos:
                self.logger.warning(f"DB guardrail: already traded {len(todays_tickers)} tickers today (max {max_pos}) -> NO TRADE")
                return False
            self.open_position_tickers = list(dict.fromkeys(todays_tickers))
            self.open_position_count = len(self.open_position_tickers)
            self.logger.info(f"DB guardrail: {self.open_position_count}/{max_pos} slots used today — proceeding")

        # Check budget
        if self.settings['daily_max_spend_usd'] < 5:
            self.logger.error("Budget too low")
            return False

        self.logger.info("✓ All preflight checks passed")
        return True

    def _process_settled_trades(self):
        """Run postmortems on any newly settled trades"""
        self.logger.info("=== PROCESSING SETTLED TRADES ===")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            SELECT t.trade_id, t.market_ticker
            FROM trades t
            JOIN trade_outcomes toutcome ON t.trade_id = toutcome.trade_id
            WHERE NOT EXISTS (
                SELECT 1 FROM postmortems p WHERE p.trade_id = t.trade_id
            )
        """)

        unsettled_trades = cursor.fetchall()
        conn.close()

        if not unsettled_trades:
            self.logger.info("No new settled trades to analyze")
            return

        self.logger.info(f"Found {len(unsettled_trades)} trades needing postmortem")

        # Run postmortem analysis
        from postmortem_analyzer import DecisionMatrix

        analyzer = DecisionMatrix(self.db_path)

        for trade_id, ticker in unsettled_trades:
            self.logger.info(f"Analyzing trade {trade_id} ({ticker})")
            postmortem = analyzer.analyze_trade(trade_id)

            if postmortem:
                # Save postmortem to database
                conn = sqlite3.connect(self.db_path)
                conn.execute("""
                    INSERT INTO postmortems (
                        trade_id, outcome_id, analyzer_version,
                        primary_cause, primary_cause_confidence,
                        contributing_factors, cause_signal_quality,
                        cause_timing, cause_liquidity, cause_execution,
                        cause_second_order, cause_market_structure, cause_random,
                        evidence_json, recommended_action, recommended_changes,
                        change_confidence, pattern_tags, anomaly_score
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    postmortem['trade_id'],
                    postmortem['outcome_id'],
                    postmortem['analyzer_version'],
                    postmortem['primary_cause'],
                    postmortem['primary_cause_confidence'],
                    postmortem['contributing_factors'],
                    postmortem['cause_signal_quality'],
                    postmortem['cause_timing'],
                    postmortem['cause_liquidity'],
                    postmortem['cause_execution'],
                    postmortem['cause_second_order'],
                    postmortem['cause_market_structure'],
                    postmortem['cause_random'],
                    postmortem['evidence_json'],
                    postmortem['recommended_action'],
                    postmortem['recommended_changes'],
                    postmortem['change_confidence'],
                    postmortem['pattern_tags'],
                    postmortem['anomaly_score']
                ))
                conn.commit()
                conn.close()

                self.logger.info(f"  Primary cause: {postmortem['primary_cause']} ({postmortem['primary_cause_confidence']:.0%})")
                self.logger.info(f"  Recommendation: {postmortem['recommended_action']}")

    def _check_for_strategy_updates(self):
        """Check if patterns suggest strategy updates"""
        self.logger.info("=== CHECKING FOR LEARNING UPDATES ===")

        if not self.settings.get('learning_enabled'):
            self.logger.info("Learning disabled in settings")
            return

        from postmortem_analyzer import PatternFinder, EvidenceGate

        # Find patterns
        pattern_finder = PatternFinder(self.db_path)
        patterns = pattern_finder.find_patterns()

        if not patterns:
            self.logger.info("No patterns detected yet")
            return

        self.logger.info(f"Found {len(patterns)} potential patterns")

        # Evaluate with evidence gate
        evidence_gate = EvidenceGate(self.db_path)
        should_update, actionable_patterns, reasoning = evidence_gate.should_update_strategy(patterns)

        if not should_update:
            self.logger.info(f"No strategy update: {reasoning}")
            return

        self.logger.info(f"STRATEGY UPDATE RECOMMENDED: {reasoning}")

        # Save patterns to database
        conn = sqlite3.connect(self.db_path)
        for pattern in actionable_patterns:
            # Check if pattern already exists
            existing = conn.execute("""
                SELECT insight_id FROM pattern_insights
                WHERE pattern_name = ? AND status = 'actionable'
            """, (pattern['pattern_name'],)).fetchone()

            if not existing:
                conn.execute("""
                    INSERT INTO pattern_insights (
                        pattern_name, pattern_type, condition_json,
                        sample_size, win_rate, avg_roi, avg_edge,
                        baseline_win_rate, delta_win_rate,
                        first_seen, last_seen, evidence_score, meets_threshold, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    pattern['pattern_name'],
                    pattern['pattern_type'],
                    pattern['condition_json'],
                    pattern['sample_size'],
                    pattern['win_rate'],
                    pattern.get('avg_roi'),
                    pattern.get('avg_edge'),
                    pattern['baseline_win_rate'],
                    pattern['delta_win_rate'],
                    pattern.get('first_seen'),
                    pattern.get('last_seen'),
                    abs(pattern['delta_win_rate']),  # Use delta as evidence score
                    1,  # meets_threshold
                    'actionable'
                ))
                self.logger.info(f"  Saved pattern: {pattern['pattern_name']}")

        conn.commit()
        conn.close()

        # Apply strategy updates (this would create new settings_version)
        self._apply_strategy_updates(actionable_patterns)

    def _apply_strategy_updates(self, patterns: List[Dict]):
        """Create new settings version based on patterns"""
        self.logger.info("=== APPLYING STRATEGY UPDATES ===")

        # Create new config based on current settings
        new_config = self.settings.copy()
        changes = []

        for pattern in patterns:
            name = pattern['pattern_name']
            delta_wr = pattern['delta_win_rate']

            # Example: If "spread_above_2.5" has negative delta, tighten spread
            if 'spread_above' in name and delta_wr < -0.15:
                threshold = float(name.split('_')[-1])
                new_config['max_spread'] = threshold * 0.8
                changes.append(f"Reduced max_spread to {new_config['max_spread']:.2f} (was {self.settings['max_spread']:.2f})")

            # Example: If "edge_above_X" has positive delta, maintain or increase
            elif 'edge_above' in name and delta_wr > 0.15:
                threshold = float(name.split('_')[-1])
                if threshold > self.settings['min_expected_edge']:
                    new_config['min_expected_edge'] = threshold
                    changes.append(f"Increased min_expected_edge to {threshold} (was {self.settings['min_expected_edge']})")

        if not changes:
            self.logger.info("No parameter changes needed")
            return

        # Save new settings version
        conn = sqlite3.connect(self.db_path)

        # Insert new version
        cursor = conn.execute("""
            INSERT INTO settings_versions (config_json, reason, evidence_summary)
            VALUES (?, ?, ?)
        """, (
            json.dumps(new_config),
            "Evidence-based strategy update",
            "\n".join([p['pattern_name'] for p in patterns])
        ))
        new_version_id = cursor.lastrowid

        # Log the update
        conn.execute("""
            INSERT INTO strategy_updates (
                from_version_id, to_version_id, change_type, change_summary,
                change_details_json, sample_size, evidence_score,
                reasoning, met_minimum_sample, met_consistency_threshold,
                met_significance_threshold
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            self.settings_version_id,
            new_version_id,
            'parameter_adjustment',
            "\n".join(changes),
            json.dumps({'patterns': [p['pattern_name'] for p in patterns]}),
            sum(p['sample_size'] for p in patterns),
            sum(abs(p['delta_win_rate']) for p in patterns) / len(patterns),
            f"Updated based on {len(patterns)} actionable patterns",
            1, 1, 1
        ))

        conn.commit()
        conn.close()

        self.logger.info(f"✓ Created settings version {new_version_id}")
        for change in changes:
            self.logger.info(f"  - {change}")

        # Update current settings
        self.settings = new_config
        self.settings_version_id = new_version_id

    def _fetch_json_with_retry(self, url: str, attempts: int = 3, timeout: int = 30,
                               require_key: str = 'markets') -> Dict:
        """GET a JSON endpoint with validation and retries.

        The egress proxy occasionally truncates large responses; a truncated
        body used to fail json.loads and kill the entire market discovery.
        Now each fetch is validated (parses as JSON, has require_key when set)
        and retried on its own, so one bad page never blanks the scan.
        """
        import subprocess
        import time
        last_err: Optional[Exception] = None
        for attempt in range(attempts):
            try:
                result = subprocess.run(
                    ['curl', '-s', '--max-time', str(timeout), url],
                    capture_output=True,
                    text=True,
                    timeout=timeout + 10,
                )
                if result.returncode != 0:
                    raise RuntimeError(
                        f"curl exit {result.returncode}: {(result.stderr or '')[:200]}")
                data = json.loads(result.stdout)
                if not isinstance(data, dict):
                    raise ValueError("response is not a JSON object")
                if require_key and require_key not in data:
                    raise ValueError(f"response missing '{require_key}' key")
                return data
            except Exception as e:
                last_err = e
                self.logger.warning(
                    "Market fetch attempt %d/%d failed for %s: %s",
                    attempt + 1, attempts, url.split('?')[0], e)
                time.sleep(1.5 * (attempt + 1))
        raise last_err

    def _discover_markets(self) -> List[Dict]:
        """Fetch candidate markets from targeted series + fallback scan."""
        self.logger.info("=== MARKET DISCOVERY ===")

        try:
            markets = []
            seen_tickers = set()

            target_series = [
                # Sports / live-like categories historically traded
                'KXNBAGAME',
                'KXNHLGAME',
                'KXATPMATCH',
                'KXATPCHALLENGERMATCH',
                'KXT20MATCH',
                'KXNFLGAME',
                'KXNCAAMBGAME',
                'KXNCAAWBGAME',
                # Weather / climate
                'KXHIGH',
                'KXLOW',
                'KXRAIN',
                'KXSNOW',
                # City-specific weather
                'KXHIGHNY',
                'KXHIGHCHI',
                'KXHIGHMIA',
                'KXHIGHDEN',
                'KXHIGHAUS',
                'KXHIGHLAX',
                'KXRAINCHIM',
                'KXRAINNY',
                'KXRAINMIA',
                # Financial proxies
                'KXSPX',
                'KXNDX',
                'KXINX',
            ]

            for series in target_series:
                url = (
                    f'{self.api_base_url}/markets'
                    f"?series_ticker={series}&status=open&limit=200"
                )
                try:
                    data = self._fetch_json_with_retry(url)
                except Exception as e:
                    self.logger.warning(
                        "Skipping series %s after retries: %s", series, e)
                    continue
                page_markets = data.get('markets', [])
                for market in page_markets:
                    ticker = market.get('ticker')
                    if ticker and ticker not in seen_tickers:
                        seen_tickers.add(ticker)
                        markets.append(market)

            # Fallback lightweight generic scan for anything else.
            cursor = None
            for _ in range(10):
                url = f'{self.api_base_url}/markets?status=open&limit=200'
                if cursor:
                    url += f"&cursor={urllib.parse.quote(cursor, safe='')}"
                try:
                    data = self._fetch_json_with_retry(url)
                except Exception as e:
                    self.logger.warning(
                        "Fallback scan page failed after retries: %s", e)
                    break
                page_markets = data.get('markets', [])
                for market in page_markets:
                    ticker = market.get('ticker')
                    if ticker and ticker not in seen_tickers:
                        seen_tickers.add(ticker)
                        markets.append(market)
                cursor = data.get('cursor')
                if not cursor:
                    break

            # Preprocess API v2 fields into expected legacy format
            preprocessed_markets = []
            for market in markets:
                def to_cents(val_str) -> int:
                    if val_str is None:
                        return 0
                    try:
                        return int(round(float(val_str) * 100))
                    except (ValueError, TypeError):
                        return 0

                def to_numeric(val_str) -> float:
                    if val_str is None:
                        return 0.0
                    try:
                        return float(val_str)
                    except (ValueError, TypeError):
                        return 0.0

                market['yes_bid'] = to_cents(market.get('yes_bid_dollars'))
                market['yes_ask'] = to_cents(market.get('yes_ask_dollars'))
                market['no_bid'] = to_cents(market.get('no_bid_dollars'))
                market['no_ask'] = to_cents(market.get('no_ask_dollars'))
                market['last_price'] = to_cents(market.get('last_price_dollars'))
                market['liquidity'] = to_cents(market.get('liquidity_dollars'))

                market['volume_24h'] = int(round(to_numeric(market.get('volume_24h_fp'))))
                market['open_interest'] = int(round(to_numeric(market.get('open_interest_fp'))))

                preprocessed_markets.append(market)

            self.logger.info(f"Found {len(preprocessed_markets)} unique markets after preprocessing (targeted + fallback)")
            return preprocessed_markets
        except Exception as e:
            self.logger.error(f"Market discovery failed: {e}")
            return []

    def _score_all_markets(self, markets: List[Dict]) -> List[Dict]:
        """Score every market and return sorted list (best first)."""
        self.logger.info("=== SCORING ALL MARKETS ===")

        scored = []
        rejected = 0
        reject_reasons = Counter()

        for market in markets:
            score = self._calculate_market_score(market)
            if score['trade_score'] > 0:
                scored.append({
                    **market,
                    **score
                })
            else:
                rejected += 1
                reject_reasons[score.get('block_reason', 'unknown')] += 1

        # Rule 24: off-window impulse control
        if not self._within_primary_window():
            if self.off_window_losses_today >= 2:
                self.logger.warning(
                    "Outside run window and %d off-window losses today -> NO TRADE",
                    self.off_window_losses_today,
                )
                return []
            category_spreads = defaultdict(list)
            for market in scored:
                category_spreads[market['normalized_category']].append(market['spread_cents'])
            spread_medians = {
                cat: median(spreads) for cat, spreads in category_spreads.items() if spreads
            }

            off_window_pass = []
            for market in scored:
                min_edge = float(self.settings.get('min_expected_edge', 4))
                if market['edge_points'] < (2 * min_edge):
                    continue
                cat = market['normalized_category']
                med = spread_medians.get(cat, market['spread_cents'])
                if market['spread_cents'] > med:
                    continue
                if self.off_window_losses_today > 0:
                    continue
                off_window_pass.append(market)
            scored = off_window_pass
            self.logger.info("Off-window gate kept %d candidates", len(scored))

        # Rule 25: churn mode throttles to higher quality only
        if self.churn_control_active:
            threshold = 70
            scored = [m for m in scored if m['trade_score'] >= threshold]
            self.logger.info("Churn control active -> requiring score >= %d", threshold)

        # Sort by trade_score (descending)
        scored.sort(key=lambda m: m['trade_score'], reverse=True)

        self.logger.info(f"Scored {len(scored)} markets (rejected {rejected})")
        if reject_reasons:
            top_reasons = ", ".join(
                f"{reason}={count}" for reason, count in reject_reasons.most_common(5)
            )
            self.logger.info("Top rejection reasons: %s", top_reasons)
        if scored:
            self.logger.info(f"Best: {scored[0]['title'][:50]} (score: {scored[0]['trade_score']:.1f})")

        return scored

    # ------------------------------------------------------------------
    # PIECE 1 — CROSS-STRIKE ARBITRAGE (forecast-free, risk-free locks)
    # ------------------------------------------------------------------
    ARB_SERIES = (
        'KXHIGHNY', 'KXHIGHCHI', 'KXHIGHMIA',
        'KXHIGHDEN', 'KXHIGHAUS', 'KXHIGHLAX',
    )

    def _held_arb_pair_keys(self) -> Set[str]:
        """Pair keys of arb spreads currently open in the ledger."""
        try:
            conn = sqlite3.connect(self.db_path)
            rows = conn.execute(
                "SELECT market_ticker FROM trades WHERE status = 'open' "
                "AND market_ticker LIKE 'ARB:%'"
            ).fetchall()
            conn.close()
            return {r[0] for r in rows if r[0]}
        except Exception as e:
            self.logger.warning(f"Arb held-pair check failed: {e}")
            return set()

    def _scan_cross_strike_arbs(self, markets: List[Dict]) -> List[Dict]:
        """Scan same city/date/direction strikes for crossed books.

        For ">" contracts the YES book must fall as the strike rises; for "<"
        contracts it must rise. When crossed, BUY YES(lower)+NO(higher) [">"]
        or BUY YES(higher)+NO(lower) ["<"] pays >= $1.00 per unit in EVERY
        outcome ($2.00 when the high lands between the strikes). Pure math:
        no forecast, no opinion. Only candidates with locked profit after
        estimated taker fees > 0 are returned, as synthetic dicts marked
        is_arb=True that consume one position slot each.
        """
        groups: Dict[Tuple[str, str, bool], List[Tuple[float, Dict]]] = defaultdict(list)
        for m in markets:
            ticker = m.get('ticker', '')
            parts = ticker.split('-')
            if len(parts) < 3:
                continue
            series = parts[0].upper()
            if series not in self.ARB_SERIES:
                continue
            if not parts[2].startswith('T'):
                continue  # threshold (-T) markets only; brackets (-B) excluded
            try:
                strike = float(parts[2][1:])
            except (ValueError, TypeError):
                continue
            title = m.get('title') or ''
            is_less = 'less' in title.lower() or '<' in title
            groups[(series, parts[1], is_less)].append((strike, m))

        cands: List[Dict] = []
        for (series, date_part, is_less), items in groups.items():
            items.sort(key=lambda x: x[0])
            for i in range(len(items) - 1):
                s_lo, m_lo = items[i]
                s_hi, m_hi = items[i + 1]
                if not s_lo < s_hi:
                    continue
                if is_less:
                    # BUY YES(higher strike) + BUY NO(lower strike)
                    leg_a = (m_hi, 'yes', m_hi.get('yes_ask'))
                    leg_b = (m_lo, 'no', m_lo.get('no_ask'))
                else:
                    # BUY YES(lower strike) + BUY NO(higher strike)
                    leg_a = (m_lo, 'yes', m_lo.get('yes_ask'))
                    leg_b = (m_hi, 'no', m_hi.get('no_ask'))
                try:
                    price_a = int(leg_a[2] or 0)
                    price_b = int(leg_b[2] or 0)
                except (ValueError, TypeError):
                    continue
                if price_a <= 0 or price_b <= 0:
                    continue  # a leg has no executable quote
                fee_a = self._estimate_taker_fee_cents(price_a)
                fee_b = self._estimate_taker_fee_cents(price_b)
                unit_cost_c = price_a + price_b
                locked_c = 100 - unit_cost_c - fee_a - fee_b
                if locked_c <= 0:
                    continue
                pair_key = f"ARB:{leg_a[0]['ticker']}+{leg_b[0]['ticker']}"
                direction = '<' if is_less else '>'
                self.logger.info(
                    "ARB LOCK %s %s %s strikes %.0f/%.0f: cost %dc + fees %dc -> "
                    "locked profit %dc/unit (min payout $1.00, $2.00 mid-zone)",
                    series, date_part, direction, s_lo, s_hi,
                    unit_cost_c, fee_a + fee_b, locked_c,
                )
                cands.append({
                    'ticker': pair_key,
                    'title': (
                        f"ARB LOCK {series} {date_part} {direction} "
                        f"{s_lo:g}/{s_hi:g}: +{locked_c}c locked/unit"
                    ),
                    'category': 'climate_weather',
                    'normalized_category': 'climate_weather',
                    'is_arb': True,
                    'arb_legs': [
                        {'ticker': leg_a[0]['ticker'], 'side': leg_a[1],
                         'price_cents': price_a, 'fee_cents': fee_a},
                        {'ticker': leg_b[0]['ticker'], 'side': leg_b[1],
                         'price_cents': price_b, 'fee_cents': fee_b},
                    ],
                    'arb_unit_cost_cents': unit_cost_c,
                    'arb_locked_cents': locked_c,
                    'trade_score': 1000.0,  # risk-free: first in greedy selection
                    'edge_points': float(locked_c),
                    'spread_cents': 0,
                    'volume_24h': 0,
                    'estimated_fair_value': 100.0,
                    'event_ticker': f"{series}-{date_part}",
                    'event_mode': False,
                    'side': 'arb',
                    'expected_expiration_time': (
                        leg_a[0].get('expected_expiration_time')
                        or leg_b[0].get('expected_expiration_time')
                    ),
                })
        return cands

    def _execute_arb(self, arb: Dict) -> Optional[int]:
        """Execute a cross-strike arb as ONE combined position (one slot).

        Both legs go as IOC orders at the scanned asks. Every leg must fill
        in full; on any leg failure the filled legs are unwound on the
        opposite book immediately and no ledger row is created.
        """
        legs = arb.get('arb_legs', [])
        if len(legs) != 2:
            self.logger.error("ARB execution aborted: malformed legs")
            return None
        unit_cost = float(arb.get('arb_unit_cost_cents', 0) or 0) / 100.0
        if unit_cost <= 0:
            return None
        budget = self._compounding_budget(event_mode=False, size_pct=0.70)
        qty = max(1, int(budget / unit_cost))
        locked_c = arb.get('arb_locked_cents', 0)
        self.logger.info("=== EXECUTING ARB %s ===", arb.get('ticker'))
        self.logger.info(
            "Legs: %s %s@%dc + %s %s@%dc | qty=%d | locked=%dc/unit (~$%.2f)",
            legs[0]['ticker'], legs[0]['side'], legs[0]['price_cents'],
            legs[1]['ticker'], legs[1]['side'], legs[1]['price_cents'],
            qty, locked_c, locked_c * qty / 100.0,
        )

        from kalshi_real import KalshiRealTrader
        kalshi_trader = KalshiRealTrader()
        filled_legs: List[Dict] = []
        try:
            for leg in legs:
                res = kalshi_trader.place_order(
                    ticker=leg['ticker'], side=leg['side'],
                    quantity=qty, price=int(leg['price_cents']),
                )
                order_id = self._extract_order_id(res)
                if not order_id:
                    raise Exception(f"No order id returned for arb leg {leg['ticker']}")
                details = kalshi_trader.get_order_details(order_id, leg['ticker'])
                if not details:
                    import time
                    time.sleep(1.5)
                    details = kalshi_trader.get_order_details(order_id, leg['ticker'])
                if not details:
                    raise Exception(f"Arb leg {leg['ticker']} unresolvable after retry")
                filled, cost, _ = self._verified_fill_values(
                    details, leg['price_cents'] / 100.0
                )
                fees = (
                    float(details.get('maker_fees_dollars', 0) or 0)
                    + float(details.get('taker_fees_dollars', 0) or 0)
                )
                filled_legs.append({
                    'leg': leg, 'order_id': order_id,
                    'filled': filled, 'cost': cost, 'fees': fees,
                })
                if abs(filled - qty) > 1e-9:
                    raise Exception(
                        f"Arb leg underfilled {leg['ticker']}: {filled:g}/{qty}"
                    )
        except Exception as leg_err:
            self.logger.error(
                "ARB leg failure (%s); unwinding %d filled leg(s)",
                leg_err, len(filled_legs),
            )
            for fl in filled_legs:
                if fl['filled'] <= 0:
                    continue
                try:
                    opp_side = 'no' if fl['leg']['side'] == 'yes' else 'yes'
                    kalshi_trader.place_order(
                        ticker=fl['leg']['ticker'], side=opp_side,
                        quantity=int(fl['filled']), price=99,
                    )
                    self.logger.warning(
                        "Unwind placed: %s %s x%d",
                        fl['leg']['ticker'], opp_side, int(fl['filled']),
                    )
                except Exception as unwind_err:
                    self.logger.error(
                        "UNWIND FAILED for %s: %s (manual attention required)",
                        fl['leg']['ticker'], unwind_err,
                    )
            return None

        total_cost = sum(f['cost'] for f in filled_legs)
        total_fees = sum(f['fees'] for f in filled_legs)
        order_ids = [f['order_id'] for f in filled_legs]
        self.logger.info(
            "ARB FILLED: %d units, cost $%.4f, fees $%.4f, locked profit ~$%.2f",
            qty, total_cost, total_fees, locked_c * qty / 100.0,
        )

        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            INSERT INTO trades (
                run_id, settings_version_id, market_ticker, market_title,
                market_category, series_ticker, side, entry_price,
                quantity, requested_quantity, order_id, order_ids_json,
                target_cost_usd, fees_usd, cost_usd,
                our_probability, market_probability,
                edge_points, bid_ask_spread, volume_24h, liquidity_usd,
                signal_confidence, expected_settlement_time, settlement_source,
                simulated, nws_forecast_f, nws_bias_applied_f,
                arb_legs_json, ensemble_spread_f, forecast_age_hours
            ) VALUES (
                :run_id, :settings_version_id, :market_ticker, :market_title,
                :market_category, :series_ticker, :side, :entry_price,
                :quantity, :requested_quantity, :order_id, :order_ids_json,
                :target_cost_usd, :fees_usd, :cost_usd,
                :our_probability, :market_probability, :edge_points,
                :bid_ask_spread, :volume_24h, :liquidity_usd,
                :signal_confidence, :expected_settlement_time,
                :settlement_source, 0, NULL, 0.0,
                :arb_legs_json, NULL, NULL
            )
        """, {
            'run_id': self.run_id,
            'settings_version_id': self.settings_version_id,
            'market_ticker': arb['ticker'],
            'market_title': arb.get('title', ''),
            'market_category': 'climate_weather',
            'series_ticker': arb.get('event_ticker', ''),
            'side': 'arb',
            'entry_price': float(arb.get('arb_unit_cost_cents', 0) or 0),
            'quantity': float(qty),
            'requested_quantity': float(qty),
            'order_id': order_ids[0],
            'order_ids_json': json.dumps(order_ids),
            'target_cost_usd': budget,
            'fees_usd': total_fees,
            'cost_usd': total_cost,
            'our_probability': 1.0,
            'market_probability': unit_cost,
            'edge_points': float(locked_c),
            'bid_ask_spread': 0,
            'volume_24h': 0,
            'liquidity_usd': 0,
            'signal_confidence': 5,
            'expected_settlement_time': arb.get('expected_expiration_time'),
            'settlement_source': 'Kalshi',
            'arb_legs_json': json.dumps(arb.get('arb_legs', [])),
        })
        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()
        self.logger.info(f"ARB logged with ID: {trade_id}")
        return trade_id

    def _forecast_age_hours_for_ticker(self, ticker: str) -> Optional[float]:
        """Hours since the NWS forecast issuance for a market's target date."""
        try:
            series_key = (ticker or '').split('-')[0].upper()
            target = self._parse_ticker_date(ticker or '')
            if not target:
                return None
            issued = self._forecast_issued_at.get(f"{series_key}_{target}")
            if not issued:
                return None
            dt = datetime.fromisoformat(str(issued).replace('Z', '+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return round((datetime.now(timezone.utc) - dt).total_seconds() / 3600.0, 2)
        except Exception:
            return None

    def _has_liquidity(self, market: Dict) -> bool:
        """Check if market has actual trading liquidity - STRICT FILTER"""
        ticker = market.get('ticker', '')

        # FILTER 1: Exclude combo/multi-leg markets
        if 'MULTIGAME' in ticker or 'COMBO' in ticker or ticker.startswith('KXMV'):
            self.logger.debug(f"Skipping combo market: {ticker}")
            return False

        # FILTER 2: Must have real bid/ask spread (not 0/0 or 0/100)
        yes_bid = market.get('yes_bid', 0)
        yes_ask = market.get('yes_ask', 0)
        no_bid = market.get('no_bid', 0)
        no_ask = market.get('no_ask', 0)

        has_yes_spread = yes_ask > 0 and yes_ask < 100 and yes_bid >= 0 and yes_bid < yes_ask
        has_no_spread = no_ask > 0 and no_ask < 100 and no_bid >= 0 and no_bid < no_ask

        if not (has_yes_spread or has_no_spread):
            self.logger.debug(f"Skipping - no valid bid/ask: {ticker}")
            return False

        # FILTER 3: Must have actual trading volume
        volume_24h = market.get('volume_24h', 0)
        if volume_24h < 10:  # At least 10 contracts traded in 24h
            self.logger.debug(f"Skipping - low volume ({volume_24h}): {ticker}")
            return False

        # FILTER 4: Prefer markets with open interest
        open_interest = market.get('open_interest', 0)

        # Market passes all filters
        self.logger.debug(f"Liquid market found: {ticker} (vol={volume_24h}, oi={open_interest})")
        return True

    def _fetch_station_temps_today(self, station_id: str, utc_offset: int) -> List[Tuple[datetime, float]]:
        """All of today's station-local temperature observations as (time, F) tuples, oldest first.

        Shared by the running-max gate and the intraday reality check. Never
        raises: returns [] on any fetch/parse failure.
        """
        import urllib.request
        lst_tz = timezone(timedelta(hours=utc_offset))
        now_lst = datetime.now(timezone.utc).astimezone(lst_tz)
        today_lst_str = now_lst.strftime("%Y-%m-%d")
        obs_cache_key = (station_id, utc_offset, today_lst_str)
        if obs_cache_key in self._station_obs_cache:
            return self._station_obs_cache[obs_cache_key]
        url = f"https://api.weather.gov/stations/{station_id}/observations"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        obs: List[Tuple[datetime, float]] = []
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode('utf-8'))
                for f in data.get('features', []):
                    properties = f.get('properties', {})
                    timestamp_str = properties.get('timestamp')
                    if not timestamp_str:
                        continue
                    try:
                        dt_utc = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    except Exception:
                        continue
                    dt_lst = dt_utc.astimezone(lst_tz)
                    if dt_lst.strftime("%Y-%m-%d") == today_lst_str:
                        temp_c = properties.get('temperature', {}).get('value')
                        if temp_c is not None:
                            obs.append((dt_lst, (temp_c * 9/5) + 32))
        except Exception as err:
            self.logger.warning(f"Failed to query NWS observations for {station_id}: {err}")
        obs.sort(key=lambda x: x[0])
        # v17 SPIKE FILTER: an isolated reading >3F above both neighbours
        # that the next reading does not sustain (drops back >2.5F) is a
        # suspect sensor spike, not a realised max. Drop it.
        if len(obs) >= 3:
            filtered = []
            for i, (dt_i, t_i) in enumerate(obs):
                if 0 < i < len(obs) - 1:
                    prev_t, next_t = obs[i - 1][1], obs[i + 1][1]
                    if t_i - max(prev_t, next_t) > 3.0 and t_i - next_t > 2.5:
                        self.logger.warning(
                            f"SPIKE FILTER {station_id}: dropped isolated {t_i:.1f}F "
                            f"at {dt_i} (neighbours {prev_t:.1f}F / {next_t:.1f}F)")
                        continue
                filtered.append((dt_i, t_i))
            obs = filtered
        self._station_obs_cache[obs_cache_key] = obs
        return obs

    def _current_station_temp(self, series_key: str) -> Optional[float]:
        """Latest observed station temp (F) for a KXHIGH series. No time gate.

        This is the intraday reality check: the model may never be blinder
        than the thermometer. Result is cached per series for the life of the
        run. Returns None when the series is unmapped or the fetch fails.
        """
        if series_key in self._same_day_temp_cache:
            return self._same_day_temp_cache[series_key]
        station_map = self.HIGH_STATION_MAP
        if series_key not in station_map:
            return None
        station_id, offset = station_map[series_key]
        obs = self._fetch_station_temps_today(station_id, offset)
        temp = obs[-1][1] if obs else None
        self._same_day_temp_cache[series_key] = temp
        if temp is None:
            self.logger.warning(f"No station temperature observations for {station_id} today yet.")
        else:
            self.logger.info(f"Current station temp for {station_id}: {temp:.1f}F")
        return temp

    # ------------------------------------------------------------------
    # PIECE 3 — DIURNAL INTRADAY MODEL
    # ------------------------------------------------------------------
    def _projected_intraday_max(self, series_key: str) -> Optional[float]:
        """Project today's final high from the diurnal curve.

        projected = max(running_max, current + expected_remaining_rise),
        where expected_remaining_rise = max(0, 16 - hour) * 0.8F: peak heat
        typically lands 15:00-16:00 local, so a morning thermometer still
        has room to climb while an evening one does not. Simple,
        explainable, and strictly more informative than the raw running max
        for same-day contracts. Cached per series per run. Never raises.
        """
        if series_key in self._diurnal_cache:
            return self._diurnal_cache[series_key]
        if series_key not in self.HIGH_STATION_MAP:
            return None
        station_id, offset = self.HIGH_STATION_MAP[series_key]
        try:
            obs = self._fetch_station_temps_today(station_id, offset)
            if not obs:
                self._diurnal_cache[series_key] = None
                return None
            lst_tz = timezone(timedelta(hours=offset))
            now_lst = datetime.now(timezone.utc).astimezone(lst_tz)
            hour = now_lst.hour + now_lst.minute / 60.0
            running_max = max(temp for _, temp in obs)
            current = obs[-1][1]
            expected_rise = max(0.0, 16.0 - hour) * 0.8
            projected = max(running_max, current + expected_rise)
            self.logger.info(
                f"Diurnal projection {station_id}: running_max={running_max:.1f}F "
                f"current={current:.1f}F hour={hour:.1f} -> projected={projected:.1f}F"
            )
            self._diurnal_cache[series_key] = projected
            return projected
        except Exception as e:
            self.logger.warning(f"Diurnal projection failed for {series_key}: {e}")
            self._diurnal_cache[series_key] = None
            return None

    def _is_same_day_target(self, series_key: str, target_date_str: str) -> bool:
        """True when the market's target date is today in station-local time."""
        station_map = self.HIGH_STATION_MAP
        if series_key not in station_map:
            return False
        _, offset = station_map[series_key]
        lst_tz = timezone(timedelta(hours=offset))
        today_lst = datetime.now(timezone.utc).astimezone(lst_tz).strftime("%Y-%m-%d")
        return target_date_str == today_lst

    def _check_running_max(self, ticker: str, title: str) -> Optional[float]:
        """
        Query public NWS API and calculate today's LST running max temperature
        for KXHIGH series if local time is past 15:30 (3:30 PM) LST.
        """
        parts = ticker.split('-')
        if len(parts) < 3:
            return None
        series_key = parts[0].upper()

        # We only support the 6 verified high-temperature series KNYC, KMDW, KMIA, KLAX, KDEN, KAUS
        station_map = self.HIGH_STATION_MAP

        if series_key not in station_map:
            return None

        station_id, offset = station_map[series_key]

        # Calculate current LST time
        lst_tz = timezone(timedelta(hours=offset))
        now_lst = datetime.now(timezone.utc).astimezone(lst_tz)

        # Intraday edge only triggers past 15:30 (3:30 PM) local station time
        if now_lst.time() < time(15, 30):
            self.logger.info(f"Running-max check for {station_id} skipped: before 15:30 LST peak window")
            return None

        obs = self._fetch_station_temps_today(station_id, offset)
        if obs:
            running_max = max(t for _, t in obs)
            self.logger.info(f"Running-max calculated for {station_id}: {running_max:.2f}F (from {len(obs)} obs)")
            return running_max
        self.logger.warning(f"No LST temperature observations found for {station_id} today yet.")
        return None

    def _prob_yes(self, forecast_f: float, strike_f: float,
                  running_max_f: Optional[float] = None,
                  is_less: bool = False,
                  current_temp_f: Optional[float] = None,
                  sigma_override: Optional[float] = None,
                  projected_max_f: Optional[float] = None) -> float:
        """
        Honest win probability for a YES contract on a high-temp threshold.

        v16 changes:
        - SETTLEMENT ROUNDING: threshold contracts settle on whole degrees.
          "Above X" pays only when the rounded reported high is at least
          X+1, so the probability cutoff is X + 0.5, never X. For is_less
          contracts ("below X") the cutoff is X - 0.5.
        - BREACH TEST: a breach requires round_half_up(running max) to pass
          the strike. A running max of 86.2 against strike 86 is NOT a
          breach (rounds to 86, 86 > 86 is false).
        - mu_eff: the effective centre is max(forecast, running max,
          current temp, diurnal projection), so the model is never blinder
          than the thermometer for strikes above the realised max either.
        - Probabilities are capped at [0.01, 0.99]: 0.995 outcomes happen
          in the other direction.
        """
        sigma = float(sigma_override) if sigma_override else float(self.settings.get('forecast_error_sd_f', 2.5) or 2.5)
        if sigma <= 0:
            sigma = 2.5
        observed = [v for v in (running_max_f, current_temp_f) if v is not None]
        rounded_max = _round_half_up(max(observed)) if observed else None
        if rounded_max is not None:
            if not is_less and rounded_max > strike_f:
                return 0.99
            if is_less and rounded_max >= strike_f:
                return 0.01
        candidates = [forecast_f]
        if running_max_f is not None:
            candidates.append(running_max_f)
        if current_temp_f is not None:
            candidates.append(current_temp_f)
        if projected_max_f is not None:
            candidates.append(projected_max_f)
        effective = max(candidates)
        if is_less:
            z = ((strike_f - 0.5) - effective) / sigma
            p = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
        else:
            z = ((strike_f + 0.5) - effective) / sigma
            p = 1.0 - 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
        return max(0.01, min(0.99, p))

    def _calculate_market_score(self, market: Dict) -> Dict:
        """
        Calculate comprehensive score for a market
        Score 0-100, higher is better
        """
        ticker = market.get('ticker', '')
        normalized_category = self._normalize_category_from_ticker(
            ticker,
            market.get('category', ''),
        )
        side = 'yes'
        event_mode = False
        event_names: List[str] = []
        nws_forecast_f: Optional[float] = None
        nws_bias_applied_f: float = 0.0
        ensemble_spread_f: Optional[float] = None
        ensemble_median_f: Optional[float] = None
        ensemble_size_mult: float = 1.0
        decided_breach: bool = False
        weather_is_less = None
        weather_running_max = None

        # CRITICAL: Skip markets with no liquidity
        if not self._has_liquidity(market):
            return {
                'trade_score': 0,
                'edge_points': 0,
                'spread_cents': 999,
                'volume_24h': 0,
                'estimated_fair_value': 0,
                'normalized_category': normalized_category,
                'price_band': 'unknown',
                'block_reason': 'no_liquidity',
            }

        score = 50  # Start at neutral

        # Extract market data
        volume_24h = market.get('volume_24h', 0)
        yes_bid = market.get('yes_bid', 0)
        yes_ask = market.get('yes_ask', 0)
        no_bid = market.get('no_bid', 0)
        no_ask = market.get('no_ask', 0)
        spread = yes_ask - yes_bid if yes_ask > yes_bid else 0

        # Calculate implied edge (simplified placeholder by default)
        mid_price_yes = (yes_bid + yes_ask) / 2 if yes_ask > 0 else 50
        # Default: no model means no edge. The NWS layer below assigns a real
        # fair value for modeled KXHIGH cities; everything else stays at mid
        # (edge 0) so the edge floor blocks it. Never fabricate edge.
        estimated_fair_value_yes = mid_price_yes

        # Inject our Meteorological Forecasting and Running-Max Intelligence Layer.
        # Fair value comes from an honest probabilistic model (_prob_yes):
        # the day's final high is modeled as Normal(forecast, sigma), so a
        # 3F cushion is ~88% probable, not 100%. The 4% edge floor then binds
        # against real probabilities instead of rounded certainties.
        if normalized_category == 'climate_weather' and ticker.split('-')[0].upper() in ('KXHIGHNY', 'KXHIGHCHI', 'KXHIGHMIA', 'KXHIGHDEN', 'KXHIGHAUS', 'KXHIGHLAX'):
            try:
                running_max_f = self._check_running_max(ticker, market.get('title', ''))
                parts = ticker.split('-')
                strike_part = parts[-1] if len(parts) >= 3 else ''
                if strike_part.startswith('T'):
                    strike_val = float(strike_part[1:])
                    # v17 COMPARATOR: read it from the rules field per
                    # market, never assume GT. "less than 62" (LT) flips
                    # the boundary to strike - 0.5 and the locked sides.
                    _rules_txt = (market.get('rules_primary') or '').lower()
                    if 'less than' in _rules_txt:
                        is_less = True
                    elif 'greater than' in _rules_txt:
                        is_less = False
                    else:
                        is_less = 'less' in market.get('title', '').lower() or '<' in market.get('title', '')
                    weather_is_less = is_less
                    weather_running_max = running_max_f
                    series_key = ticker.split('-')[0].upper()
                    target_date = self._parse_ticker_date(ticker)
                    if not target_date:
                        return {
                            'trade_score': 0,
                            'edge_points': 0,
                            'spread_cents': spread,
                            'volume_24h': volume_24h,
                            'estimated_fair_value': 0,
                            'normalized_category': normalized_category,
                            'price_band': 'unknown',
                            'block_reason': 'invalid_ticker_date',
                            'reason': 'Could not parse date from ticker.'
                        }

                    # Restrict same-day entries to qualifying observations when enabled.
                    # Toggle via settings `same_day_snipe_only`.
                    is_same_day = self._is_same_day_target(series_key, target_date)
                    if not is_same_day:
                        # Today's station thermometer says nothing about a
                        # future date's high: it must neither trigger a
                        # "decided" breach nor floor tomorrow's curve.
                        running_max_f = None
                    current_temp_f = self._current_station_temp(series_key) if is_same_day else None
                    # PIECE 3: diurnal projection feeds the same-day curve;
                    # it informs the probability but never triggers "decided".
                    projected_max_f = self._projected_intraday_max(series_key) if is_same_day else None
                    # v16: breach requires the ROUNDED high to pass the strike.
                    _obs = [v for v in (running_max_f, current_temp_f) if v is not None]
                    breached = bool(_obs) and (
                        (_round_half_up(max(_obs)) >= strike_val) if is_less
                        else (_round_half_up(max(_obs)) > strike_val)
                    )
                    decided_breach = breached

                    if breached:
                        # Decided by ground truth: no forecast needed.
                        p_yes = self._prob_yes(strike_val, strike_val, running_max_f, is_less, current_temp_f)
                        estimated_fair_value_yes = 100.0 * p_yes
                        self.logger.info(f"Decided snipe: strike {strike_val:.1f}F breached by ground truth (is_less={is_less}). P(YES)={p_yes:.3f} (decided).")
                    elif is_same_day and self.settings.get('same_day_snipe_only', True):
                        return {
                            'trade_score': 0,
                            'edge_points': 0,
                            'spread_cents': spread,
                            'volume_24h': volume_24h,
                            'estimated_fair_value': 0,
                            'normalized_category': normalized_category,
                            'price_band': 'unknown',
                            'block_reason': 'same_day_forecast_blocked',
                            'reason': 'Same-day contracts are snipe-only: forecast path disabled, strike not breached by ground truth.'
                        }
                    else:
                        adj_forecast, raw_forecast, bias_applied = self._get_calibrated_forecast(series_key, target_date)
                        nws_forecast_f = raw_forecast
                        nws_bias_applied_f = bias_applied
                        if adj_forecast is None:
                            return {
                                'trade_score': 0,
                                'edge_points': 0,
                                'spread_cents': spread,
                                'volume_24h': volume_24h,
                                'estimated_fair_value': 0,
                                'normalized_category': normalized_category,
                                'price_band': 'unknown',
                                'block_reason': 'forecast_service_unavailable',
                                'reason': f"NWS daily forecast failed to fetch for {series_key}."
                            }
                        # ENSEMBLE (piece 2): four models must roughly agree.
                        # Median becomes the forecast input; disagreement
                        # widens sigma automatically; wide disagreement blocks.
                        ens_forecast, ens_spread, ens_sigma, ens_blocked, ens_meta = self._resolve_ensemble_forecast(
                            series_key, target_date, adj_forecast
                        )
                        ensemble_spread_f = ens_spread
                        ensemble_median_f = ens_meta.get('median_f')
                        if ens_blocked:
                            block_reason = 'ensemble_degraded'
                            reason = (
                                "Fewer than 2 of 4 forecast models reported: "
                                "refusing single-forecast trade"
                            )
                            return {
                                'trade_score': 0,
                                'edge_points': 0,
                                'spread_cents': spread,
                                'volume_24h': volume_24h,
                                'estimated_fair_value': 0,
                                'normalized_category': normalized_category,
                                'price_band': 'unknown',
                                'block_reason': block_reason,
                                'reason': reason,
                                'ensemble_spread_f': ensemble_spread_f,
                                'ensemble_median_f': ensemble_median_f,
                            }
                        ensemble_size_mult = float(ens_meta.get('size_mult', 1.0) or 1.0)
                        _sigma_use = ens_sigma
                        if is_same_day and _sigma_use:
                            _sigma_use = self._remaining_sigma(series_key, float(_sigma_use))
                        p_yes = self._prob_yes(ens_forecast, strike_val, running_max_f, is_less, current_temp_f, sigma_override=_sigma_use, projected_max_f=projected_max_f)
                        estimated_fair_value_yes = 100.0 * p_yes
                        self.logger.info(
                            f"Prob model: {series_key} ensemble {ens_forecast:.1f}F vs strike {strike_val:.1f}F "
                            f"(is_less={is_less}, running_max={running_max_f}, spread={ens_spread:.1f}F, sigma={ens_sigma or 2.5:.2f}) -> P(YES)={p_yes:.3f}, fair {estimated_fair_value_yes:.1f}c")
            except Exception as eval_err:
                self.logger.warning(f"Error evaluating meteorological layer: {eval_err}")

        # EXTREME-WEATHER EVENT MODE: when NWS has an active heat/freeze/storm
        # alert for the city, forecast-vs-market divergence is at its largest.
        series_prefix = ticker.split('-')[0].upper()
        if normalized_category == 'climate_weather' and series_prefix in self.HIGH_STATION_MAP:
            is_event, event_names = self._get_city_event_status(series_prefix)
            if is_event:
                event_mode = True
                # v17: alerts never change size or score. They are logged
                # only; lock qualification is arithmetic, not alert-driven.
                self.logger.info(f"EVENT MODE (info only, v17): {series_prefix} under {event_names}")

        # Determine target side and prices dynamically based on the entry band
        # (mode-aware: aggressive floor 30c, safe floor 70c; cap 95c both modes)
        band_min, band_max = self._entry_band()
        yes_entry = int(round(yes_ask if yes_ask > 0 else market.get('last_price', 50)))
        no_entry = int(round(no_ask if no_ask > 0 else (100 - market.get('last_price', 50))))

        if normalized_category == 'climate_weather' and (band_min <= no_entry <= band_max) and not (band_min <= yes_entry <= band_max):
            side = 'no'
            entry_price_cents = no_entry
            mid_price = (no_bid + no_ask) / 2 if no_ask > 0 else (100.0 - mid_price_yes)
            estimated_fair_value = max(0.0, min(100.0, 100.0 - estimated_fair_value_yes))
        else:
            side = 'yes'
            entry_price_cents = yes_entry
            mid_price = mid_price_yes
            estimated_fair_value = estimated_fair_value_yes

        edge_points = max(0.0, estimated_fair_value - mid_price)
        price_band = self._price_band(entry_price_cents)

        # v17 DECIDED-ONLY: the only live directional trade is a side whose
        # settlement is already arithmetically decided (breach, or a
        # heating-risk side whose whole-degree distance to the boundary
        # clears the p95 remaining rise). Everything else is PAPER: it is
        # scored and logged to the paper book, never executed, until 30
        # grouped paper events clear 95% win rate and 4c after fees.
        # T3 arb candidates are built separately and keep score 1000.
        tier = None
        tier_size_pct = None
        tier_edge_floor = float(self.settings.get('min_expected_edge', 4) or 4)
        tier_max_entry = band_max
        max_price_cents = None
        lock_info = {}
        p_side_val = None
        if normalized_category == 'climate_weather' and estimated_fair_value_yes != mid_price_yes:
            p_side = estimated_fair_value / 100.0
            p_side_val = p_side
            series_key_t = ticker.split('-')[0].upper()
            # Paper qualification floors (the old v16 T1/T2 floors).
            if p_side >= 0.95:
                tier_edge_floor = 1.5
            else:
                tier_edge_floor = 6.0 if series_key_t in self.HIGH_VAR_CITIES else 4.0
            _strike_t = None
            try:
                _strike_t = float(ticker.split('-')[-1][1:])
            except Exception:
                _strike_t = None
            if _strike_t is not None and weather_is_less is not None:
                lock_info = self._lock_check(
                    series_key_t, _strike_t, bool(weather_is_less), side,
                    weather_running_max)
            if lock_info.get('lock_ok') and p_side >= 0.95:
                tier = 'T0'
                max_price_cents = self._max_price_cents(p_side)
                tier_size_pct = min(
                    0.55, self._kelly_fraction(p_side, entry_price_cents))
                tier_edge_floor = 1.5
                tier_max_entry = max_price_cents
            else:
                tier = 'PAPER'

        # NOTE: the old 3.0F forecast-cushion veto was retired with the
        # probabilistic edge model. _prob_yes already folds forecast error
        # into an honest win probability, and the 4% edge floor in
        # run_daily_workflow does the gating. No cushion check needed.
        event_key = self._event_key(ticker)

        # Restrict candidate markets exclusively to the climate_weather category.
        if normalized_category != 'climate_weather':
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'non_target_category',
            }

        # Block speculative weather brackets (indicated by '-B' in the ticker)
        if normalized_category == 'climate_weather' and '-B' in ticker:
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'speculative_weather_bracket',
                'reason': 'Climate weather brackets (-B) carry high directional risk. Restricting strictly to threshold (-T) markets.'
            }

        # Block low-price entries below 15c to avoid the fee death zone (parabolic fee formula penalty)
        if normalized_category == 'climate_weather' and entry_price_cents < 15:
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'fee_death_zone',
                'reason': 'Contracts below 15c carry punishing relative fees that destroy mathematical edge.'
            }

        # Enforce airport station mapping filters for verified cities only (NY, CHI, MIA, LAX, DEN, AUS)
        verified_weather_prefixes = (
            'KXHIGHNY', 'KXHIGHCHI', 'KXHIGHMIA', 'KXHIGHLAX', 'KXHIGHDEN', 'KXHIGHAUS',
            'KXLOWNY', 'KXLOWCHI', 'KXLOWMIA', 'KXLOWLAX', 'KXLOWDEN',
            'KXRAINNY', 'KXRAINCHI', 'KXRAINMIA', 'KXRAINLAX', 'KXRAINDEN',
            'KXSNOWNY', 'KXSNOWCHI', 'KXSNOWMIA', 'KXSNOWLAX', 'KXSNOWDEN'
        )
        if normalized_category == 'climate_weather' and not any(ticker.startswith(p) for p in verified_weather_prefixes):
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'unverified_weather_city',
                'reason': 'City is not in the verified airport resolution map (NY, CHI, MIA, LAX, DEN, AUS).'
            }

        # v17 PRICE GATE: a single ceiling replaces the band. T0 locks may
        # only enter at or under max_price = floor(p*100 - 6). PAPER
        # candidates pass through (they are logged, never executed).
        # Non-weather legacy paths keep the settings band.
        if tier == 'T0':
            _eff_min, _eff_max = 15, int(max_price_cents or 0)
        elif tier == 'PAPER':
            _eff_min, _eff_max = 1, 99
        else:
            _eff_min, _eff_max = band_min, band_max
        if entry_price_cents < _eff_min or entry_price_cents > _eff_max:
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'above_ceiling' if tier == 'T0' else 'outside_probability_bounds',
                'reason': f'Entry {entry_price_cents}c outside {_eff_min}c-{_eff_max}c (tier={tier}, ceiling={max_price_cents}).',
                'tier': tier,
                'max_price_cents': max_price_cents,
            }

        # Category quarantine gate (rule 22)
        quarantine_expires = self.category_quarantines.get(normalized_category)
        if quarantine_expires and quarantine_expires > datetime.now(timezone.utc):
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'category_quarantine',
            }

        # Category x price-band blocked cell (rule 23)
        if (normalized_category, price_band) in self.blocked_cells:
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'blocked_category_price_band',
            }

        # Event side lock / repeat event gate (rule 26 + no-repeat safety)
        prior_sides = self.event_side_history.get(event_key, set())
        if ('yes' in prior_sides and side == 'no') or ('no' in prior_sides and side == 'yes'):
            self.logger.info("Skipping %s: EVENT_SIDE_CONFLICT on %s", ticker, event_key)
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'event_side_conflict',
            }
        if side in prior_sides:
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'event_already_traded',
            }

        # Profit-priority mode bans low-price directional entries
        if self.profit_priority_mode and entry_price_cents <= 40:
            return {
                'trade_score': 0,
                'edge_points': edge_points,
                'spread_cents': spread,
                'volume_24h': volume_24h,
                'estimated_fair_value': estimated_fair_value,
                'normalized_category': normalized_category,
                'price_band': price_band,
                'block_reason': 'profit_priority_low_price',
            }

        # Score components
        # 1. Liquidity (0-20 points)
        if volume_24h >= self.settings['min_liquidity']:
            score += 20
        elif volume_24h >= self.settings['min_liquidity'] * 0.5:
            score += 10
        elif volume_24h > 0:
            score += 5

        # 2. Spread (0-20 points)
        if spread <= self.settings['max_spread'] * 100:
            score += 20
        elif spread <= self.settings['max_spread'] * 150:
            score += 10
        elif spread > 0:
            score += 5

        # 3. Edge (0-30 points) - v16: tier floor for tiered trades
        _edge_floor = tier_edge_floor if tier else float(self.settings['min_expected_edge'])
        if edge_points >= _edge_floor:
            score += 30
        elif edge_points >= _edge_floor * 0.5:
            score += 15
        elif edge_points > 0:
            score += 5

        # 4. Market structure (0-10 points)
        if market.get('market_type') == 'binary':
            score += 10

        # 5. Time to expiration (0-10 points)
        try:
            exp_time = datetime.fromisoformat(market.get('expected_expiration_time', '').replace('Z', '+00:00'))
            hours_to_exp = (exp_time - datetime.now()).total_seconds() / 3600
            if 6 < hours_to_exp < 48:  # Sweet spot: 6-48 hours
                score += 10
            elif hours_to_exp > 0:
                score += 5
        except:
            pass

        # 6. Category preference (0-10 points)
        category = normalized_category
        if 'climate' in category or 'weather' in category:
            score += 10
        elif 'financial' in category:
            score += 8
        elif category in ('basketball', 'hockey'):
            score += 8

        # Profit-priority weighting
        if self.profit_priority_mode:
            if 55 <= entry_price_cents <= 77:
                score += 8
            elif entry_price_cents < 55:
                score -= 8

        return {
            'trade_score': score,
            'edge_points': edge_points,
            'spread_cents': spread,
            'volume_24h': volume_24h,
            'estimated_fair_value': estimated_fair_value,
            'normalized_category': normalized_category,
            'price_band': price_band,
            'entry_price_cents': entry_price_cents,
            'event_key': event_key,
            'side': side,
            'block_reason': '',
            'event_mode': event_mode,
            'event_names': event_names,
            'nws_forecast_f': nws_forecast_f,
            'nws_bias_applied_f': nws_bias_applied_f,
            'ensemble_spread_f': ensemble_spread_f,
            'ensemble_median_f': ensemble_median_f,
            'tier': tier,
            'tier_size_pct': tier_size_pct,
            'tier_edge_floor': tier_edge_floor if tier else None,
            'size_mult': ensemble_size_mult,
            'decided_breach': decided_breach,
            'max_price_cents': max_price_cents,
            'lock_kind': lock_info.get('lock_kind') if lock_info else None,
            'lock_distance': lock_info.get('distance') if lock_info else None,
            'lock_p95': lock_info.get('p95') if lock_info else None,
            'p_side': p_side_val,
            'is_less': weather_is_less,
        }

    def _log_paper_candidates(self, candidates: List[Dict]) -> None:
        """v17 paper book: benched forecast trades are recorded, never
        executed. Grouped events (one event_ticker = one air-mass event)
        are the unit of account for the 30-event promotion test: the tier
        returns to live only after 30 grouped events clear >=95% wins and
        >=4c kept after fees."""
        if not candidates:
            return
        try:
            path = os.path.join(KALSHI_HOME, 'paper_book.jsonl')
            with open(path, 'a') as f:
                for m in candidates:
                    f.write(json.dumps({
                        'ts': datetime.now(timezone.utc).isoformat(),
                        'ticker': m.get('ticker'),
                        'group': m.get('event_ticker') or self._series_from_ticker(m.get('ticker', '')),
                        'side': m.get('side'),
                        'is_less': m.get('is_less'),
                        'entry_price_cents': m.get('entry_price_cents'),
                        'p_side': m.get('p_side'),
                        'edge_points': m.get('edge_points'),
                        'lock_kind': m.get('lock_kind'),
                    }) + '\n')
            self.logger.info(
                "PAPER BOOK: %d benched forecast candidate(s) logged", len(candidates))
        except Exception as e:
            self.logger.warning(f"Paper book write failed: {e}")

    def _book_depth(self, ticker: str, side: str, cap_cents: int):
        """v17 depth gate: contracts available at or under cap_cents on
        the chosen side, from the live order book. Buying YES matches NO
        bids (implied YES ask = 100 - no_bid); buying NO matches YES bids.
        Returns None when the book cannot be read (caller decides)."""
        try:
            data = self._fetch_json_with_retry(
                f'{self.api_base_url}/markets/{ticker}/orderbook',
                attempts=2, timeout=15, require_key='orderbook_fp')
            ob = data.get('orderbook_fp') or data.get('orderbook') or {}
            book = ob.get('no_dollars') if side == 'yes' else ob.get('yes_dollars')
            if book is None:
                book = ob.get('no') if side == 'yes' else ob.get('yes')
            if book is None:
                return None
            depth = 0.0
            for lvl in book:
                try:
                    price_c = int(round(float(lvl[0]) * 100)) if float(lvl[0]) < 10 else int(float(lvl[0]))
                    size = float(lvl[1])
                except Exception:
                    continue
                implied_ask = 100 - price_c
                if implied_ask <= cap_cents:
                    depth += size
            return depth
        except Exception as e:
            self.logger.warning(f"Depth check failed for {ticker}: {e}")
            return None

    def _compounding_budget(self, event_mode: bool = False,
                            size_pct: float = None) -> float:
        """Compounding budget (v16 certainty-ladder sizing).

        Default (legacy) path: 60% of balance. Tier trades pass size_pct
        (T0 55%, T1 35%, T2 18%, T3 arb 70%) and skip the event multiplier:
        tier sizing already prices certainty, stacking a 1.25x event boost
        on top was part of the old over-sizing problem.

        Fee cushion is min($1.50, 20% of balance): the flat $1.50 cushion
        made sub-$1.50 accounts mathematically unable to trade
        ((0.56 - 1.50) x 0.60 < 0). Re-fetches live balance per call so
        later executions in one run are throttled as margin gets tied up.
        """
        daily_cap_usd = float(self.settings.get('daily_max_spend_usd', 100))
        try:
            from kalshi_real import KalshiRealTrader
            kalshi_trader = KalshiRealTrader()
            balance_resp = kalshi_trader.get_balance()
            balance_cents = getattr(balance_resp, 'balance', 0)
            if balance_cents > 0:
                cushion_cents = min(150.0, 0.20 * balance_cents)
                pct = float(size_pct) if size_pct else 0.60
                available_usd = max(0.0, pct * (balance_cents - cushion_cents) / 100.0)
                self.logger.info(f"Fetched live balance: ${balance_cents / 100:.2f}. Setting dynamic compounding cap ({pct:.0%}, cushion ${cushion_cents / 100:.2f}) to: ${available_usd:.2f}")
                # v17: the 1.25x extreme-weather size multiplier is gone
                # entirely. Alerts never change trade size.
                daily_cap_usd = min(available_usd, daily_cap_usd)
        except Exception as balance_err:
            self.logger.warning(f"Could not fetch live balance dynamically: {balance_err}. Falling back to default settings daily cap.")
        return daily_cap_usd

    # ------------------------------------------------------------------
    # Pending-order queue: trade intents lost to transient network failures.
    # ------------------------------------------------------------------
    def _queue_pending_order(self, market: Dict, side: str, target_cost_usd: float,
                             entry_price_cents: int, client_order_id_base: Optional[str],
                             error: str) -> None:
        """Preserve a trade intent that died on the network (zero fills).

        Upserts on client_order_id so a repeated failure never creates a
        duplicate queue entry. The next run re-scores the ticker through the
        normal pipeline; only a ticker that still clears the edge floor is
        retried, with the SAME client_order_id base (idempotent).
        """
        import uuid
        base = client_order_id_base or str(uuid.uuid4())
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO pending_orders (
                ticker, side, target_cost_usd, entry_price_cents,
                client_order_id, edge_points, market_title,
                expected_expiration_time, last_error, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
            ON CONFLICT(client_order_id) DO UPDATE SET
                attempts = attempts + 1,
                last_error = excluded.last_error,
                updated_at = datetime('now'),
                status = 'pending'
        """, (
            market.get('ticker'), side, target_cost_usd, int(entry_price_cents),
            base, float(market.get('edge_points', 0) or 0),
            (market.get('title') or '')[:200],
            market.get('expected_expiration_time'),
            (error or '')[:500],
        ))
        conn.commit()
        conn.close()
        self.logger.error(
            "PENDING QUEUE: %s %s preserved for retry (client_order_id=%s): %s",
            market.get('ticker'), side, base, error)

    def _pending_orders_due(self) -> List[Dict]:
        """Return pending intents still worth retrying, expiring the rest."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM pending_orders WHERE status = 'pending' AND attempts < 10"
        ).fetchall()
        now = datetime.now(timezone.utc)
        due = []
        for r in rows:
            row = dict(r)
            # Drop intents whose market has expired or that are stale (>24h):
            # a day-old thesis must be rebuilt by the scanner, not revived.
            expired = False
            exp = row.get('expected_expiration_time')
            if exp:
                try:
                    exp_dt = datetime.fromisoformat(str(exp).replace('Z', '+00:00'))
                    if exp_dt.tzinfo is None:
                        exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                    expired = exp_dt <= now
                except Exception:
                    expired = False
            if not expired:
                try:
                    created = datetime.fromisoformat(
                        str(row.get('created_at')).replace(' ', 'T') + '+00:00')
                    expired = (now - created) > timedelta(hours=24)
                except Exception:
                    expired = False
            if expired:
                conn.execute(
                    "UPDATE pending_orders SET status='expired', updated_at=datetime('now') WHERE id=?",
                    (row['id'],))
                self.logger.warning(
                    "PENDING QUEUE: %s expired/dropped (market expired or >24h old)",
                    row.get('ticker'))
                continue
            due.append(row)
        conn.commit()
        conn.close()
        return due

    def _drop_pending_order(self, row_id: int, reason: str) -> None:
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "UPDATE pending_orders SET status='dropped', last_error=?, updated_at=datetime('now') WHERE id=?",
            ((reason or '')[:500], row_id))
        conn.commit()
        conn.close()
        self.logger.warning("PENDING QUEUE: row %d dropped (%s)", row_id, reason)

    def _mark_pending_filled(self, row_id: int) -> None:
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "UPDATE pending_orders SET status='filled', updated_at=datetime('now') WHERE id=?",
            (row_id,))
        conn.commit()
        conn.close()
        self.logger.info("PENDING QUEUE: row %d marked filled", row_id)

    # ------------------------------------------------------------------
    # Pending-order flusher (5-minute cron): retry queued intents without a
    # full market scan, so a multi-minute proxy blackhole delays a trade by
    # minutes instead of losing it (or waiting 30-90 min for the next run).
    # ------------------------------------------------------------------
    @staticmethod
    def _trader_locked() -> bool:
        """True if a full run holds a fresh lock (flusher must stand down)."""
        import time
        try:
            age_s = time.time() - os.path.getmtime(TRADER_LOCK_PATH)
            return age_s < TRADER_LOCK_MAX_AGE_S
        except OSError:
            return False

    @staticmethod
    def _take_trader_lock() -> None:
        with open(TRADER_LOCK_PATH, 'w') as f:
            f.write(str(os.getpid()))

    @staticmethod
    def _release_trader_lock() -> None:
        try:
            os.unlink(TRADER_LOCK_PATH)
        except OSError:
            pass

    @staticmethod
    def _to_cents(dollars) -> int:
        try:
            return int(round(float(dollars or 0) * 100))
        except (TypeError, ValueError):
            return 0

    def _flush_pending_orders(self) -> int:
        """Place queued pending orders. Returns the number filled."""
        import time
        from datetime import datetime, timezone

        if self._trader_locked():
            self.logger.info("Flush skipped: full trader run in progress")
            return 0

        if not self._preflight_checks():
            self.logger.warning("Flush aborted: preflight failed")
            return 0

        try:
            pending = self._pending_orders_due()
        except Exception as e:
            self.logger.warning("Flush: pending check failed: %s", e)
            return 0
        if not pending:
            self.logger.info("Flush: no pending orders")
            return 0

        held = set(self.open_position_tickers or [])
        min_edge = float(self.settings.get('min_expected_edge', 4) or 4)
        now = datetime.now(timezone.utc)
        filled = 0

        for p in pending:
            # Young intents only: older ones wait for a full run's re-score.
            try:
                created = datetime.fromisoformat(
                    str(p.get('created_at')).replace(' ', 'T') + '+00:00')
                age_h = (now - created).total_seconds() / 3600.0
            except Exception:
                age_h = 0.0
            if age_h > PENDING_FLUSH_MAX_AGE_HOURS:
                continue

            ticker = p.get('ticker')
            if ticker in held:
                self._drop_pending_order(p['id'], 'already_held')
                continue

            # Live price re-verification: never chase a moved market. The
            # thesis is minutes old; if the ask is still inside the original
            # edge cushion, the trade is still good.
            try:
                meta = self._fetch_json_with_retry(
                    f'{self.api_base_url}/markets/{ticker}',
                    attempts=2, timeout=15).get('market', {})
            except Exception as e:
                self.logger.warning("Flush %s: market fetch failed: %s", ticker, e)
                continue
            side = p.get('side', 'yes')
            ask_key = 'yes_ask_dollars' if side == 'yes' else 'no_ask_dollars'
            live_ask = self._to_cents(meta.get(ask_key))
            if live_ask <= 0:
                self.logger.info("Flush %s: no live ask; keeping pending", ticker)
                continue
            edge = float(p.get('edge_points') or 0)
            room = max(0, int(math.floor(edge - min_edge)))
            max_price = min(95, int(p.get('entry_price_cents') or 0) + room)
            if live_ask > max_price:
                self._drop_pending_order(
                    p['id'], f'price_moved {live_ask}c > {max_price}c cushion')
                continue

            market = {
                'ticker': ticker,
                'title': p.get('market_title') or '',
                'side': side,
                'edge_points': edge,
                'yes_ask': live_ask,
                'no_ask': live_ask,
                'expected_expiration_time': p.get('expected_expiration_time'),
                'pending_client_order_id': p.get('client_order_id'),
                'pending_row_id': p.get('id'),
            }
            try:
                trade_id = self._execute_trade(
                    market, client_order_id_base=p.get('client_order_id'))
            except TradeQueued:
                self.logger.warning("Flush %s: POSTs still failing; kept pending", ticker)
                continue
            except Exception as e:
                self.logger.error("Flush %s failed: %s", ticker, e)
                continue
            if trade_id:
                self._mark_pending_filled(p['id'])
                held.add(ticker)
                filled += 1
                self.logger.error("FLUSH FILLED: %s (trade %s)", ticker, trade_id)
            else:
                self.logger.warning("Flush %s: no fills; keeping pending", ticker)

        self.logger.info("=== FLUSH COMPLETE: %d filled ===", filled)
        return filled

    def _execute_trade(self, market: Dict, client_order_id_base: Optional[str] = None) -> Optional[int]:
        """
        Execute trade and log to database
        """
        self.logger.info(f"=== EXECUTING TRADE ===")

        # Determine trade parameters
        side = market.get('side', 'yes')
        _tier_pct = market.get('tier_size_pct')
        if _tier_pct:
            _tier_pct = float(_tier_pct) * float(market.get('size_mult', 1.0) or 1.0)
        daily_cap_usd = self._compounding_budget(
            event_mode=bool(market.get('event_mode')), size_pct=_tier_pct)

        # Get entry price from market data (yes_ask or yes_bid depending on side)
        if side == 'yes':
            entry_price = market.get('yes_ask', market.get('last_price', 50))
        else:
            entry_price = market.get('no_ask', market.get('last_price', 50))

        # If price is 0 (no liquidity), use last_price or estimate
        if entry_price == 0:
            entry_price = market.get('last_price', 50)
            if entry_price == 0:
                entry_price = 50  # Default to 50¢ if no pricing available

        entry_price = int(round(entry_price))
        # v17: the ceiling is the only cap. T0 markets carry their own
        # max_price_cents = floor(p*100 - 6); others cap at 99.
        _hard_cap = int(market.get('max_price_cents') or 99)
        if entry_price > _hard_cap:
            self.logger.warning("Execution blocked: entry price %s¢ exceeds ceiling %d¢", entry_price, _hard_cap)
            return None

        unit_cost = max(entry_price / 100.0, 0.01)
        max_contracts = max(1, int(daily_cap_usd / unit_cost))
        quantity = max_contracts

        # Rule 25: minimum notional in churn-control mode
        if self.churn_control_active:
            min_notional_qty = max(2, int(math.ceil(1.0 / unit_cost)))
            if max_contracts < min_notional_qty:
                self.logger.warning(
                    "Execution blocked: churn control requires >=%d contracts but budget allows %d",
                    min_notional_qty,
                    max_contracts,
                )
                return None
            quantity = max(quantity, min_notional_qty)

        quantity = max(1, min(quantity, max_contracts))

        # v17 DEPTH GATE: never order more than the book holds at or
        # under the ceiling. Zero depth at the ceiling = no trade.
        if side in ('yes', 'no') and market.get('ticker'):
            _depth = self._book_depth(market['ticker'], side, _hard_cap)
            if _depth is not None:
                if _depth < 1:
                    self.logger.warning(
                        "Execution blocked: no depth at/under ceiling %d¢ for %s",
                        _hard_cap, market['ticker'])
                    return None
                if int(_depth) < quantity:
                    self.logger.info(
                        "Depth gate: quantity %d -> %d (book depth at ceiling)",
                        quantity, int(_depth))
                    quantity = int(_depth)
        planned_cost_usd = unit_cost * quantity

        self.logger.info(f"Market: {market['ticker']}")
        self.logger.info(f"Side: {side}")
        self.logger.info(f"Quantity: {quantity}")
        self.logger.info(f"Entry price: {entry_price}¢")
        self.logger.info(f"Planned cost: ${planned_cost_usd:.2f}")

        # REAL TRADING MODE - Always execute on Kalshi
        self.logger.info("🚀 EXECUTING REAL TRADE ON KALSHI...")

        try:
            from kalshi_real import KalshiRealTrader

            # Initialize real Kalshi client
            kalshi_trader = KalshiRealTrader()

            try:
                execution = self._execute_staged_fills(
                    kalshi_trader=kalshi_trader,
                    market=market,
                    side=side,
                    target_cost_usd=daily_cap_usd,
                    entry_price=entry_price,
                    client_order_id_base=client_order_id_base,
                )
            except TransientOrderFailure as tf:
                # Network died before any fill: preserve the trade intent in
                # pending_orders (with the same idempotency key) so the next
                # scheduled run re-scores and retries it instead of the
                # trade being silently lost.
                base = tf.client_order_id_base or client_order_id_base
                self._queue_pending_order(
                    market=market,
                    side=side,
                    target_cost_usd=daily_cap_usd,
                    entry_price_cents=entry_price,
                    client_order_id_base=base,
                    error=str(tf),
                )
                raise TradeQueued(f"{market.get('ticker')}: {tf}")
            if not execution:
                self.logger.warning("Staged execution received no fills; no ledger row will be created")
                return None

            filled_quantity = execution['filled_quantity']
            requested_quantity = execution['requested_quantity']
            cost_usd = execution['cost_usd']
            actual_fees_usd = execution['fees_usd']
            actual_entry_price = execution['actual_entry_price']
            order_ids = execution['order_ids']
            order_id = order_ids[0]

            self.logger.info(f"✅ STAGED TRADE VERIFIED ON KALSHI!")
            self.logger.info(
                "   Filled: %.2f of %d target contracts; actual cost: $%.4f of $%.4f cap; orders: %d",
                filled_quantity,
                requested_quantity,
                cost_usd,
                daily_cap_usd,
                len(order_ids),
            )

        except TradeQueued:
            # Already preserved in pending_orders; let the workflow handle it.
            raise
        except Exception as e:
            self.logger.error(f"❌ REAL TRADE FAILED: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise Exception(f"Cannot execute trade: {e}")

        # Log trade to database
        conn = sqlite3.connect(self.db_path)
        # Convergent-retry guard: the flusher and a main run can both reach
        # this point for the same fill (Kalshi dedupes the order itself, but
        # the ledger must not double-count the position). One open row per
        # ticker by design.
        dup = conn.execute(
            "SELECT trade_id FROM trades WHERE market_ticker = ? AND status = 'open' LIMIT 1",
            (market['ticker'],)).fetchone()
        if dup:
            self.logger.warning(
                "Ledger already holds open row %s for %s (convergent retry); "
                "skipping duplicate insert", dup[0], market['ticker'])
            conn.close()
            return None
        cursor = conn.execute("""
            INSERT INTO trades (
                run_id, settings_version_id, market_ticker, market_title,
                market_category, series_ticker, side, entry_price,
                quantity, requested_quantity, order_id, order_ids_json,
                target_cost_usd, fees_usd, cost_usd,
                our_probability, market_probability,
                edge_points, bid_ask_spread, volume_24h, liquidity_usd,
                signal_confidence, expected_settlement_time, settlement_source,
                simulated, nws_forecast_f, nws_bias_applied_f,
                arb_legs_json, ensemble_spread_f, forecast_age_hours
            ) VALUES (
                :run_id, :settings_version_id, :market_ticker, :market_title,
                :market_category, :series_ticker, :side, :entry_price,
                :quantity, :requested_quantity, :order_id, :order_ids_json,
                :target_cost_usd, :fees_usd, :cost_usd,
                :our_probability, :market_probability, :edge_points,
                :bid_ask_spread, :volume_24h, :liquidity_usd,
                :signal_confidence, :expected_settlement_time,
                :settlement_source, 0, :nws_forecast_f, :nws_bias_applied_f,
                :arb_legs_json, :ensemble_spread_f, :forecast_age_hours
            )
        """, {
            'run_id': self.run_id,
            'settings_version_id': self.settings_version_id,
            'market_ticker': market['ticker'],
            'market_title': market.get('title', ''),
            'market_category': market.get('category', ''),
            'series_ticker': market.get('event_ticker', ''),
            'side': side,
            'entry_price': actual_entry_price,
            'quantity': filled_quantity,
            'requested_quantity': requested_quantity,
            'order_id': order_id,
            'order_ids_json': json.dumps(order_ids),
            'target_cost_usd': daily_cap_usd,
            'fees_usd': actual_fees_usd,
            'cost_usd': cost_usd,
            'our_probability': market.get('estimated_fair_value', 0) / 100,
            'market_probability': actual_entry_price / 100,
            'edge_points': market.get('edge_points', 0),
            'bid_ask_spread': market.get('spread_cents', 0),
            'volume_24h': market.get('volume_24h', 0),
            'liquidity_usd': market.get('liquidity', 0),
            'signal_confidence': 3,
            'expected_settlement_time': market.get('expected_expiration_time'),
            'settlement_source': 'Kalshi',
            'nws_forecast_f': market.get('nws_forecast_f'),
            'nws_bias_applied_f': market.get('nws_bias_applied_f', 0.0),
            'arb_legs_json': None,
            'ensemble_spread_f': market.get('ensemble_spread_f'),
            'forecast_age_hours': self._forecast_age_hours_for_ticker(market.get('ticker', '')),
        })

        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()

        self.logger.info(f"✓ Trade logged with ID: {trade_id}")

        return trade_id


def main():
    """Main entry point"""
    try:
        parser = argparse.ArgumentParser(description="Scan weather markets or execute explicitly selected order modes.")
        modes = parser.add_mutually_exclusive_group()
        modes.add_argument("--scan-only", action="store_true", help="Scan without placing orders (default).")
        modes.add_argument("--live", action="store_true", help="Run the workflow with real orders enabled.")
        modes.add_argument("--flush-pending", action="store_true", help="Retry eligible queued live orders.")
        args = parser.parse_args()
        if args.flush_pending:
            # Lightweight 5-minute cron: retry queued pending orders without
            # a full market scan. Silent unless a trade fills or it errors.
            trader = KalshiTrader()
            trader._flush_pending_orders()
            return
        scan_only = not args.live
        trader = KalshiTrader()
        trader.run_daily_workflow(scan_only=scan_only)
    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
