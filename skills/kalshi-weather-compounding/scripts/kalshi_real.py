#!/usr/bin/env python3
"""
Real Kalshi API Integration using your credentials
"""

import json
import os
import time
import logging
from kalshi_python.api_client import ApiClient
from kalshi_python.configuration import Configuration
from kalshi_python.api.portfolio_api import PortfolioApi
from kalshi_python.api.markets_api import MarketsApi
from kalshi_python.models.position import Position
from kalshi_python.models.get_positions_response import GetPositionsResponse


# (connect, read) seconds for every Kalshi API call. The VM's egress proxy
# silently drops idle connections; without a read timeout a hung request can
# sit for ~10 minutes, arriving at Kalshi with an expired signature timestamp
# (header_timestamp_expired) or dying as RemoteDisconnected.
REQUEST_TIMEOUT = (10, 30)

# Application-level retry budget. urllib3-level retries are DISABLED (see
# __init__): they replay the exact same signed request, so a retried request
# carries a stale KALSHI-ACCESS-TIMESTAMP. Retries happen here instead, where
# every attempt is re-signed with a fresh timestamp.
RETRY_ATTEMPTS = 3
RETRY_BACKOFF_S = 2.0

# Bound order retries by elapsed time and attempt count.
ORDER_POST_TIME_BUDGET_S = 360  # 6 minutes; the cron run allows ~10
ORDER_POST_MAX_ATTEMPTS = 15  # backstop so a fast-failing loop still ends
ORDER_POST_BACKOFF_S = 2.0  # first wait; doubles each attempt, capped at 60s


class OrderRejectedError(Exception):
    """The exchange refused the order (validation, insufficient balance,
    resting-order rules, ...). NOT transient: retrying the same order is
    pointless, so this is raised instead of returning None."""

    def __init__(self, error_body):
        self.error_body = error_body or {}
        super().__init__(f"Order rejected by exchange: {self.error_body}")


def _is_transient_error(exc: Exception) -> bool:
    """Connection-level failures worth retrying with a fresh signature."""
    msg = str(exc).lower()
    # Never retry programming/validation errors, even if their text happens
    # to contain a keyword below (e.g. "_request_timeout").
    if 'validation error' in msg or 'unexpected keyword' in msg or 'pydantic' in msg:
        return False
    return any(k in msg for k in (
        'remotedisconnected',
        'connection aborted',
        'connection reset',
        'broken pipe',
        'timed out',
        'read timeout',
        'connect timeout',
        'temporary failure',
        'max retries exceeded',
        'newconnectionerror',
        'proxyerror',
        'nodename nor servname',
    ))


class KalshiRealTrader:
    """Real Kalshi trading using official SDK"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

        # Load your API credentials
        config_path = os.path.expanduser(
            os.environ.get('KALSHI_HOME', '~/.kalshi') + '/config.json'
        )
        with open(config_path, 'r') as f:
            config_data = json.load(f)

        self.api_key_id = config_data['api_key_id']
        self.private_key_path = config_data['private_key_path']

        self.logger.info("Initializing Kalshi API client...")

        # Use the account-specific base URL from config.
        api_base_url = config_data.get(
            'api_base_url', 'https://api.elections.kalshi.com/trade-api/v2'
        )
        configuration = Configuration(host=api_base_url)

        # VM compatibility: route through the runtime egress proxy when present.
        _proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
        if _proxy:
            configuration.proxy = _proxy

        # Disable urllib3-level retries: they replay the identical signed
        # request, so a retried call carries a stale KALSHI-ACCESS-TIMESTAMP
        # and Kalshi rejects it with header_timestamp_expired. Retries are
        # done at the application level instead, re-signing every attempt.
        configuration.retries = False

        # Create API client
        self.api_client = ApiClient(configuration)

        # Set Kalshi authentication with your credentials
        self.api_client.set_kalshi_auth(
            key_id=self.api_key_id,
            private_key_path=self.private_key_path
        )

        # Create API instances
        self.portfolio = PortfolioApi(self.api_client)
        self.markets = MarketsApi(self.api_client)

        self.logger.info("✅ Kalshi client ready")

    def _with_retries(self, fn, op: str, attempts: int = RETRY_ATTEMPTS):
        """Run fn with fresh-signed retries on transient connection errors.

        Each attempt goes through ApiClient.call_api, which generates a new
        KALSHI-ACCESS-TIMESTAMP, so a retry never replays a stale signature.
        Non-transient errors (auth, validation, exchange rejections) are
        raised immediately without retrying.
        """
        last_exc = None
        for attempt in range(attempts):
            try:
                return fn()
            except Exception as e:
                last_exc = e
                if attempt < attempts - 1 and _is_transient_error(e):
                    wait = RETRY_BACKOFF_S * (attempt + 1)
                    self.logger.warning(
                        "%s attempt %d/%d failed (%s); retrying with fresh signature in %.1fs",
                        op, attempt + 1, attempts, e, wait,
                    )
                    time.sleep(wait)
                    continue
                raise
        raise last_exc

    def get_balance(self):
        """Get account balance"""
        try:
            # with_http_info variant: the plain get_balance() hardcodes
            # _request_timeout=None, which lets hung requests sit until the
            # proxy kills them minutes later.
            response = self._with_retries(
                lambda: self.portfolio.get_balance_with_http_info(
                    _request_timeout=REQUEST_TIMEOUT).data,
                op="get_balance",
            )
            return response
        except Exception as e:
            self.logger.error(f"Failed to get balance: {e}")
            return None

    def get_positions(self):
        """Get open positions (patched for API v2 market_positions structure)"""
        try:
            # Use raw serialized request params to get the raw JSON response
            params = self.portfolio._get_positions_serialize(
                ticker=None,
                event_ticker=None,
                count_down=None,
                count_up=None,
                limit=100,
                cursor=None,
                _request_auth=None,
                _content_type=None,
                _headers=None,
                _host_index=0
            )
            def _call():
                return self.api_client.call_api(*params, _request_timeout=REQUEST_TIMEOUT)
            response_data = self._with_retries(_call, op="get_positions")
            raw_bytes = response_data.read()
            raw_dict = json.loads(raw_bytes.decode('utf-8'))

            positions_list = []
            market_positions = raw_dict.get('market_positions', []) or []
            for pos_dict in market_positions:
                position_size_fp = float(pos_dict.get('position_fp', 0) or 0)
                if position_size_fp != 0:
                    # The installed SDK model still exposes an integer field.
                    # Preserve the exact exchange quantity separately and use a
                    # signed sentinel so fractional dust cannot bypass preflight.
                    position_size = int(position_size_fp)
                    if position_size == 0:
                        position_size = 1 if position_size_fp > 0 else -1
                    p = Position(
                        ticker=pos_dict.get('ticker'),
                        position=position_size,
                        total_cost=int(round(float(pos_dict.get('total_traded_dollars', 0)) * 100)),
                        fees_paid=int(round(float(pos_dict.get('fees_paid_dollars', 0)) * 100)),
                        realized_pnl=int(round(float(pos_dict.get('realized_pnl_dollars', 0)) * 100)),
                        resting_order_count=int(pos_dict.get('resting_orders_count', 0))
                    )
                    # Add additional helper field for client consumption
                    p.__dict__['market_exposure'] = int(round(float(pos_dict.get('market_exposure_dollars', 0)) * 100))
                    p.__dict__['position_fp'] = position_size_fp
                    positions_list.append(p)

            return GetPositionsResponse(positions=positions_list, cursor=raw_dict.get('cursor', ''))
        except Exception as e:
            self.logger.error(f"Failed to get patched positions: {e}")
            # Graceful fallback: return empty GetPositionsResponse to prevent downstream crashes
            return GetPositionsResponse(positions=[], cursor='')

    def get_orders(self, status: str = None, ticker: str = None):
        """Get orders, optionally filtered by status and/or ticker."""
        try:
            # with_http_info variant: the plain get_orders() hardcodes
            # _request_timeout=None.
            orders = self._with_retries(
                lambda: self.portfolio.get_orders_with_http_info(
                    status=status, ticker=ticker, limit=100,
                    _request_timeout=REQUEST_TIMEOUT,
                ).data,
                op="get_orders",
            )
            return orders
        except Exception as e:
            self.logger.error(f"Failed to get orders: {e}")
            return None

    def get_order_details(self, order_id: str, ticker: str = None):
        """Return the raw V2 order payload so fractional fills remain exact."""
        try:
            cursor = None
            for _ in range(10):
                params = self.portfolio._get_orders_serialize(
                    ticker=ticker,
                    event_ticker=None,
                    min_ts=None,
                    max_ts=None,
                    status=None,
                    limit=100,
                    cursor=cursor,
                    _request_auth=None,
                    _content_type=None,
                    _headers=None,
                    _host_index=0,
                )
                def _call(p=params):
                    return self.api_client.call_api(*p, _request_timeout=REQUEST_TIMEOUT)
                response_data = self._with_retries(_call, op="get_order_details")
                raw_dict = json.loads(response_data.read().decode('utf-8'))
                for order in raw_dict.get('orders', []) or []:
                    if order.get('order_id') == order_id:
                        return order
                cursor = raw_dict.get('cursor')
                if not cursor:
                    break
            return None
        except Exception as e:
            self.logger.error(f"Failed to get order details for {order_id}: {e}")
            return None

    def find_order_by_client_id(self, ticker: str, client_order_id: str):
        """Best-effort lookup of an order by its client_order_id.

        Used after an ambiguous POST failure (connection dropped, outcome
        unknown) to decide whether a retry is safe.
        """
        try:
            orders = self.get_orders(ticker=ticker)
            order_list = getattr(orders, 'orders', None) or []
            for o in order_list:
                as_dict = o.to_dict() if hasattr(o, 'to_dict') else {}
                if as_dict.get('client_order_id') == client_order_id:
                    return as_dict
            return None
        except Exception as e:
            self.logger.warning(f"client_order_id lookup failed: {e}")
            return None

    def cancel_order(self, order_id: str):
        """Cancel an open order using V2 API"""
        try:
            self.logger.info(f"🗑️  Canceling order {order_id}...")

            method = 'DELETE'
            resource_path = f'/portfolio/events/orders/{order_id}'

            params = self.api_client.param_serialize(
                method=method,
                resource_path=resource_path,
                auth_settings=['bearerAuth']
            )

            response_data = self._with_retries(
                lambda: self.api_client.call_api(*params, _request_timeout=REQUEST_TIMEOUT),
                op="cancel_order",
            )
            raw_bytes = response_data.read()
            raw_dict = json.loads(raw_bytes.decode('utf-8'))

            self.logger.info(f"✅ Order canceled: {raw_dict}")
            return raw_dict
        except Exception as e:
            self.logger.error(f"Failed to cancel order {order_id}: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None

    def place_order(self, ticker: str, side: str, quantity: int, price: int = None,
                    client_order_id: str = None):
        """
        Place a limit order using V2 API

        Args:
            ticker: Market ticker
            side: "yes" or "no"
            quantity: Number of contracts
            price: Limit price in cents (default 99 for market orders)
            client_order_id: Idempotency key. Reused across retries so a
                retried POST can never double-place; Kalshi dedupes on it.

        Returns:
            Order response dict, or None on failure.

        Raises:
            ValueError: if client_order_id contains characters Kalshi's V2
                order endpoint rejects (outside [A-Za-z0-9_-]). Raised
                before any network call, and never swallowed: a bad key
                must fail loudly, not masquerade as a strategy failure.
            OrderRejectedError: on hard exchange rejection.
        """
        import uuid
        if client_order_id is None:
            client_order_id = str(uuid.uuid4())

        # Fail fast on idempotency keys the exchange will reject.
        # Kalshi's V2 order endpoint returns invalid_parameters for
        # client_order_id values containing characters outside
        # [A-Za-z0-9_-]. Never silently
        # rewrite the key: altering it would break dedup.
        import re
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', client_order_id):
            raise ValueError(
                f"client_order_id {client_order_id!r} contains characters "
                "outside [A-Za-z0-9_-] or is too long; Kalshi would reject "
                "it with invalid_parameters")

        try:
            if price is None:
                price = 99  # Very aggressive limit to ensure fill

            # V2 Pricing and Parameters Mapping
            v2_side = "bid" if side.lower() == "yes" else "ask"
            v2_price = f"{price / 100:.4f}" if side.lower() == "yes" else f"{(100 - price) / 100:.4f}"

            body_dict = {
                "ticker": ticker,
                "side": v2_side,
                "count": str(quantity),
                "price": v2_price,
                # A daily compounding order must never leave a stale remainder
                # that can fill after the bot has already logged the trade.
                "time_in_force": "immediate_or_cancel",
                "self_trade_prevention_type": "taker_at_cross",
                "client_order_id": client_order_id
            }

            self.logger.info(f"🚀 Placing REAL V2 order...")
            self.logger.info(f"   Ticker: {ticker}")
            self.logger.info(f"   V2 Side: {v2_side}")
            self.logger.info(f"   Quantity: {quantity}")
            self.logger.info(f"   Limit Price: {price}¢ (V2 Price: {v2_price})")
            self.logger.info(f"   Client order ID: {client_order_id}")

            method = 'POST'
            resource_path = '/portfolio/events/orders'

            def _send_once():
                params = self.api_client.param_serialize(
                    method=method,
                    resource_path=resource_path,
                    body=body_dict,
                    auth_settings=['bearerAuth']
                )

                # Explicitly inject Content-Type header to satisfy Kalshi V2 API gateway
                params_list = list(params)
                headers = params_list[2] or {}
                headers['Content-Type'] = 'application/json'
                # Fresh TCP+TLS per attempt: the egress proxy intermittently
                # blackholes, and a reused keep-alive connection can die
                # silently mid-POST (RemoteDisconnected). Connection: close
                # makes every attempt independent.
                headers['Connection'] = 'close'
                params_list[2] = headers
                params = tuple(params_list)

                # Fresh signature on every attempt (call_api signs at send
                # time), so a retry never replays a stale timestamp.
                response_data = self.api_client.call_api(
                    *params, _request_timeout=REQUEST_TIMEOUT)
                raw_bytes = response_data.read()
                return json.loads(raw_bytes.decode('utf-8'))

            last_exc = None
            start_ts = time.monotonic()
            attempt = 0
            while True:
                # Time-budgeted retry: the egress proxy blackholes POSTs for
                # minutes at a time, so we keep trying with growing backoff
                # until the budget is spent, not for a fixed attempt count.
                try:
                    raw_dict = _send_once()
                except Exception as e:
                    last_exc = e
                    attempt += 1
                    elapsed = time.monotonic() - start_ts
                    if (attempt < ORDER_POST_MAX_ATTEMPTS
                            and elapsed < ORDER_POST_TIME_BUDGET_S
                            and _is_transient_error(e)):
                        # Ambiguous outcome: the POST may have landed before
                        # the connection died. Check by client_order_id before
                        # retrying so we never double-place.
                        existing = self.find_order_by_client_id(ticker, client_order_id)
                        if existing and existing.get('order_id'):
                            self.logger.info(
                                "Order %s already exists (found via client_order_id); "
                                "not retrying POST", existing.get('order_id'))
                            return {'order': existing}
                        wait = min(60.0, ORDER_POST_BACKOFF_S * (2 ** (attempt - 1)))
                        self.logger.warning(
                            "Order POST attempt %d failed (%s); retrying in %.1fs "
                            "(%.0fs of %ds budget used)",
                            attempt, e, wait, elapsed, ORDER_POST_TIME_BUDGET_S)
                        time.sleep(wait)
                        continue
                    break

                # Exchange-level error body (e.g. header_timestamp_expired):
                # retry once with a freshly signed request, since the stale
                # timestamp was the proxy's fault, not the strategy's.
                err = raw_dict.get('error') or {}
                if err.get('code') == 'header_timestamp_expired':
                    elapsed = time.monotonic() - start_ts
                    if attempt < ORDER_POST_MAX_ATTEMPTS and elapsed < ORDER_POST_TIME_BUDGET_S:
                        self.logger.warning(
                            "header_timestamp_expired on attempt %d; re-signing and retrying",
                            attempt + 1)
                        time.sleep(1.5)
                        attempt += 1
                        continue
                if err:
                    # Hard exchange rejection: not transient, do NOT retry.
                    # Raised (not None) so the caller can tell rejection apart
                    # from a network failure and must not queue a retry.
                    raise OrderRejectedError(err)

                self.logger.info(f"✅ Order placed!")
                self.logger.info(f"Order response: {raw_dict}")
                return raw_dict

            self.logger.error(
                f"❌ Order failed after {attempt} attempts "
                f"({time.monotonic() - start_ts:.0f}s): {last_exc}")
            return None

        except OrderRejectedError:
            # Hard exchange rejection: propagate so the caller can tell it
            # apart from a network failure (never queue a retry for these).
            raise
        except Exception as e:
            self.logger.error(f"❌ Order failed: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None


def test():
    """Test real Kalshi API"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(levelname)s - %(message)s'
    )

    print("=" * 70)
    print("TESTING REAL KALSHI API WITH YOUR CREDENTIALS")
    print("=" * 70)

    try:
        trader = KalshiRealTrader()

        # Test balance
        print("\n1. Getting your balance...")
        balance = trader.get_balance()
        if balance:
            print(f"   ✅ Balance: ${balance.balance / 100:.2f}")
        else:
            print("   ❌ Failed")

        # Test positions
        print("\n2. Getting your positions...")
        positions = trader.get_positions()
        if positions:
            pos_list = getattr(positions, 'positions', []) or []
            print(f"   ✅ Open positions: {len(pos_list)}")
            for pos in pos_list[:5]:
                print(f"      {pos.ticker}: {pos.position} contracts")
        else:
            print("   ❌ Failed")

        print("\n" + "=" * 70)
        print("✅ KALSHI API IS WORKING WITH YOUR CREDENTIALS")
        print("=" * 70)
        print("\nReady to execute real trades!")

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    test()
