"""
Kraken exchange wrapper using CCXT.
Handles all API interactions with proper error handling and rate limiting.
"""

import ccxt
import time
from typing import Dict, List, Optional, Tuple
import pandas as pd
from datetime import datetime, timedelta
from config import Config


class KrakenExchange:
    """Wrapper for Kraken exchange API."""

    def __init__(self, logger, dry_run: bool = False):
        """
        Initialize Kraken exchange.

        Args:
            logger: Logger instance
            dry_run: If True, don't execute real trades
        """
        self.logger = logger
        self.dry_run = dry_run

        # Initialize CCXT exchange
        self.exchange = ccxt.kraken({
            'apiKey': Config.KRAKEN_API_KEY,
            'secret': Config.KRAKEN_API_SECRET,
            'enableRateLimit': True,  # Built-in rate limiting
            'options': {
                'adjustForTimeDifference': True,  # Handle time sync issues
            }
        })

        # Test connection
        try:
            self.exchange.load_markets()
            self.logger.info(f"Connected to Kraken - {len(self.exchange.markets)} markets available")
            if self.dry_run:
                self.logger.warning("DRY RUN MODE - No real trades will be executed")
        except Exception as e:
            self.logger.error(f"Failed to connect to Kraken: {e}")
            raise

    def get_balance(self) -> Dict[str, float]:
        """
        Get account balance.

        Returns:
            Dictionary of currency balances
        """
        try:
            balance = self.exchange.fetch_balance()
            return balance['total']
        except Exception as e:
            self.logger.error(f"Error fetching balance: {e}")
            return {}

    def get_available_balance(self, currency: str = 'USD') -> float:
        """
        Get available balance for a specific currency.

        Args:
            currency: Currency symbol (default: USD)

        Returns:
            Available balance
        """
        try:
            balance = self.exchange.fetch_balance()
            return balance['free'].get(currency, 0.0)
        except Exception as e:
            self.logger.error(f"Error fetching {currency} balance: {e}")
            return 0.0

    def get_ticker(self, symbol: str) -> Optional[Dict]:
        """
        Get current ticker for a symbol.

        Args:
            symbol: Trading pair (e.g., 'BTC/USD')

        Returns:
            Ticker data or None if error
        """
        try:
            ticker = self.exchange.fetch_ticker(symbol)
            return ticker
        except Exception as e:
            self.logger.error(f"Error fetching ticker for {symbol}: {e}")
            return None

    def get_ohlcv(self, symbol: str, timeframe: str = '1h', limit: int = 100) -> pd.DataFrame:
        """
        Get OHLCV (candlestick) data.

        Args:
            symbol: Trading pair
            timeframe: Timeframe (1m, 5m, 15m, 1h, 4h, 1d)
            limit: Number of candles to fetch

        Returns:
            DataFrame with OHLCV data
        """
        try:
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            return df
        except Exception as e:
            self.logger.error(f"Error fetching OHLCV for {symbol}: {e}")
            return pd.DataFrame()

    def create_market_order(self, symbol: str, side: str, amount: float) -> Optional[Dict]:
        """
        Create a market order.

        Args:
            symbol: Trading pair
            side: 'buy' or 'sell'
            amount: Amount to trade

        Returns:
            Order info or None if error
        """
        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would {side} {amount} {symbol} at market price")
            return {
                'id': f'dry_run_{int(time.time())}',
                'symbol': symbol,
                'side': side,
                'amount': amount,
                'type': 'market',
                'status': 'closed',
                'dry_run': True
            }

        try:
            order = self.exchange.create_market_order(symbol, side, amount)
            self.logger.info(f"Market {side} order placed: {amount} {symbol}")
            return order
        except Exception as e:
            self.logger.error(f"Error creating market order: {e}")
            return None

    def create_limit_order(self, symbol: str, side: str, amount: float, price: float) -> Optional[Dict]:
        """
        Create a limit order.

        Args:
            symbol: Trading pair
            side: 'buy' or 'sell'
            amount: Amount to trade
            price: Limit price

        Returns:
            Order info or None if error
        """
        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would {side} {amount} {symbol} at ${price}")
            return {
                'id': f'dry_run_{int(time.time())}',
                'symbol': symbol,
                'side': side,
                'amount': amount,
                'price': price,
                'type': 'limit',
                'status': 'open',
                'dry_run': True
            }

        try:
            order = self.exchange.create_limit_order(symbol, side, amount, price)
            self.logger.info(f"Limit {side} order placed: {amount} {symbol} @ ${price}")
            return order
        except Exception as e:
            self.logger.error(f"Error creating limit order: {e}")
            return None

    def create_stop_loss_order(self, symbol: str, amount: float, stop_price: float) -> Optional[Dict]:
        """
        Create a stop-loss order.

        Args:
            symbol: Trading pair
            amount: Amount to sell
            stop_price: Stop price (trigger price)

        Returns:
            Order info or None if error
        """
        # Get market info for proper precision
        try:
            market = self.exchange.market(symbol)
            price_precision = market.get('precision', {}).get('price', 2)
            amount_precision = market.get('precision', {}).get('amount', 8)

            # Round to proper precision for Kraken
            stop_price = round(stop_price, price_precision)
            amount = round(amount, amount_precision)
        except Exception as e:
            self.logger.warning(f"Could not get market precision for {symbol}: {e}")
            # Fallback: round to reasonable defaults
            stop_price = round(stop_price, 2)
            amount = round(amount, 8)

        # Validate stop price is below current market price for sell stop-loss
        try:
            ticker = self.get_ticker(symbol)
            if ticker:
                current_price = ticker['last']
                if stop_price >= current_price:
                    self.logger.warning(
                        f"Stop-loss price ${stop_price:.2f} must be below current price "
                        f"${current_price:.2f} for {symbol}. Adjusting to 1% below current."
                    )
                    stop_price = round(current_price * 0.99, price_precision if 'price_precision' in dir() else 2)
        except Exception as e:
            self.logger.warning(f"Could not validate stop price against current price: {e}")

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would set stop-loss for {amount} {symbol} at ${stop_price}")
            return {
                'id': f'dry_run_sl_{int(time.time())}',
                'symbol': symbol,
                'side': 'sell',
                'amount': amount,
                'stopPrice': stop_price,
                'type': 'stop_loss',
                'status': 'open',
                'dry_run': True
            }

        try:
            # Kraken stop-loss order using stopPrice parameter for trigger
            order = self.exchange.create_order(
                symbol=symbol,
                type='stop-loss',
                side='sell',
                amount=amount,
                params={'stopPrice': stop_price}
            )
            self.logger.info(f"Stop-loss order placed: {amount} {symbol} @ ${stop_price}")
            return order
        except Exception as e:
            self.logger.error(f"Error creating stop-loss order: {e}")
            return None

    def cancel_order(self, order_id: str, symbol: str) -> bool:
        """
        Cancel an open order.

        Args:
            order_id: Order ID
            symbol: Trading pair

        Returns:
            True if cancelled successfully
        """
        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would cancel order {order_id}")
            return True

        try:
            self.exchange.cancel_order(order_id, symbol)
            self.logger.info(f"Order {order_id} cancelled")
            return True
        except Exception as e:
            self.logger.error(f"Error cancelling order {order_id}: {e}")
            return False

    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """
        Get open orders.

        Args:
            symbol: Trading pair (optional, None for all)

        Returns:
            List of open orders
        """
        try:
            orders = self.exchange.fetch_open_orders(symbol)
            return orders
        except Exception as e:
            self.logger.error(f"Error fetching open orders: {e}")
            return []

    def get_order_status(self, order_id: str, symbol: str) -> Optional[Dict]:
        """
        Get order status.

        Args:
            order_id: Order ID
            symbol: Trading pair

        Returns:
            Order info or None if error
        """
        try:
            order = self.exchange.fetch_order(order_id, symbol)
            return order
        except Exception as e:
            self.logger.error(f"Error fetching order status: {e}")
            return None

    def get_my_trades(self, symbol: str, limit: int = 50) -> List[Dict]:
        """
        Get recent trades for a symbol.

        Args:
            symbol: Trading pair
            limit: Number of trades to fetch

        Returns:
            List of trades
        """
        try:
            trades = self.exchange.fetch_my_trades(symbol, limit=limit)
            return trades
        except Exception as e:
            self.logger.error(f"Error fetching trades: {e}")
            return []

    def get_position_value(self, symbol: str) -> Tuple[float, float]:
        """
        Get current position value and amount.

        Args:
            symbol: Trading pair (e.g., 'BTC/USD')

        Returns:
            Tuple of (amount, current_value_usd)
        """
        try:
            base_currency = symbol.split('/')[0]
            balance = self.get_balance()
            amount = balance.get(base_currency, 0.0)

            if amount > 0:
                ticker = self.get_ticker(symbol)
                if ticker:
                    current_price = ticker['last']
                    value = amount * current_price
                    return amount, value

            return 0.0, 0.0
        except Exception as e:
            self.logger.error(f"Error getting position value: {e}")
            return 0.0, 0.0
