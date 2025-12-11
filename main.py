"""
Main trading bot orchestrator.
Coordinates all components and runs the trading loop.
"""

import time
import signal
import sys
import fcntl
import os
from datetime import datetime
from typing import Dict, Optional

from config import Config


class SingleInstanceLock:
    """Prevents multiple instances of the bot from running."""

    def __init__(self, lockfile: str):
        self.lockfile = lockfile
        self.fp = None

    def acquire(self) -> bool:
        """Acquire the lock. Returns True if successful, False if another instance is running."""
        try:
            self.fp = open(self.lockfile, 'w')
            fcntl.flock(self.fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.fp.write(str(os.getpid()))
            self.fp.flush()
            return True
        except (IOError, OSError):
            if self.fp:
                self.fp.close()
            return False

    def release(self):
        """Release the lock."""
        if self.fp:
            try:
                fcntl.flock(self.fp.fileno(), fcntl.LOCK_UN)
                self.fp.close()
                os.remove(self.lockfile)
            except:
                pass


from utils.logger import get_logger
from utils.notifications import NotificationManager
from bot.exchange import KrakenExchange
from bot.strategy_advanced import AdvancedStrategy
from bot.risk_manager import RiskManager
from bot.portfolio import Portfolio
from bot.indicators import TechnicalIndicators
from bot.pair_selector import PairSelector
from bot.timeframe_analyzer import TimeframeAnalyzer
from bot.kelly_calculator import KellyCalculator
from bot.funding_rate_analyzer import FundingRateAnalyzer
from ml.trend_detector import TrendDetector


class TradingBot:
    """Main trading bot orchestrator."""

    def __init__(self):
        """Initialize trading bot."""
        # Setup logging
        self.logger = get_logger('TradingBot', Config.LOGS_DIR, Config.LOG_LEVEL)
        self.logger.info("=" * 60)
        self.logger.info("Initializing Trading Bot")
        self.logger.info("=" * 60)

        # Validate configuration
        errors = Config.validate()
        if errors:
            for error in errors:
                self.logger.error(f"Configuration error: {error}")
            raise ValueError("Invalid configuration")

        # Create directories
        Config.create_directories()

        # Display configuration
        self.logger.info(Config.display())

        # Initialize components
        self.notifier = NotificationManager(self.logger)
        self.exchange = KrakenExchange(self.logger, dry_run=Config.DRY_RUN)
        self.portfolio = Portfolio(self.logger)
        self.risk_manager = RiskManager(self.logger, self.notifier)
        self.trend_detector = TrendDetector(self.logger)

        # NEW: Initialize advanced analyzers
        self.timeframe_analyzer = TimeframeAnalyzer(self.logger, self.exchange)
        self.kelly_calculator = KellyCalculator(self.logger, Config.DATA_DIR)
        self.funding_analyzer = FundingRateAnalyzer(self.logger, self.exchange)

        # Initialize strategy with new analyzers
        self.strategy = AdvancedStrategy(
            self.logger,
            self.trend_detector,
            self.exchange,
            timeframe_analyzer=self.timeframe_analyzer
        )
        self.pair_selector = PairSelector(self.logger, self.exchange)

        # Track highest prices for trailing stops
        self.highest_prices: Dict[str, float] = {}

        # Log Kelly stats on startup
        self.logger.info(self.kelly_calculator.display_stats())

        # Load or train ML model
        self._initialize_ml_model()

        # Display account balance
        self._display_account_info()

        # Display selected trading pairs
        self.logger.info(self.pair_selector.get_summary())

        # Bot state
        self.running = False
        self.active_pairs = []
        self.last_check_time = datetime.now()

        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        self.logger.info("Trading bot initialized successfully")

    def _display_account_info(self):
        """Display account balance and calculate risk amounts."""
        try:
            usd_balance = self.exchange.get_available_balance('USD')
            total_balance = self.exchange.get_balance()

            self.logger.info("=" * 60)
            self.logger.info("Account Balance")
            self.logger.info("=" * 60)
            self.logger.info(f"Available USD: ${usd_balance:,.2f}")

            # Show crypto holdings if any
            crypto_holdings = []
            for currency, amount in total_balance.items():
                if amount > 0 and currency != 'USD':
                    crypto_holdings.append(f"{currency}: {amount:.6f}")

            if crypto_holdings:
                self.logger.info(f"Crypto Holdings: {', '.join(crypto_holdings)}")

            # Calculate risk amounts
            max_risk_per_trade = usd_balance * Config.MAX_RISK_PER_TRADE
            max_daily_loss = usd_balance * Config.MAX_DAILY_LOSS
            max_position_value = usd_balance * Config.MAX_POSITION_SIZE

            self.logger.info("-" * 60)
            self.logger.info("Risk Management Limits")
            self.logger.info("-" * 60)
            self.logger.info(f"Max Risk per Trade: ${max_risk_per_trade:.2f} ({Config.MAX_RISK_PER_TRADE*100:.1f}%)")
            self.logger.info(f"Max Daily Loss: ${max_daily_loss:.2f} ({Config.MAX_DAILY_LOSS*100:.1f}%)")
            self.logger.info(f"Max Position Size: ${max_position_value:.2f} ({Config.MAX_POSITION_SIZE*100:.1f}%)")
            self.logger.info("=" * 60)

        except Exception as e:
            self.logger.error(f"Error fetching account balance: {e}")
            self.logger.warning("Continuing anyway...")

    def _initialize_ml_model(self):
        """Initialize ML model - load existing or train new."""
        try:
            # Try to load existing model
            self.trend_detector.load_models()

            # Check if retraining is needed
            if self.trend_detector.requires_retraining():
                self.logger.info("Model requires retraining")
                self._train_model()

        except Exception as e:
            self.logger.warning(f"Could not load model: {e}")
            self.logger.info("Training new model...")
            self._train_model()

    def _train_model(self):
        """Train ML model on historical data."""
        self.logger.info("Fetching historical data for model training...")

        historical_data = {}

        # Get trading pairs
        training_pairs = self.pair_selector.get_trading_pairs(
            include_trending=False,  # Just core pairs for training
            max_total_pairs=5  # Top 5 for faster training
        )

        for symbol in training_pairs:
            try:
                # Fetch more data for training
                df = self.exchange.get_ohlcv(
                    symbol,
                    timeframe=Config.TIMEFRAME,
                    limit=500
                )

                if not df.empty:
                    # Add indicators
                    df = TechnicalIndicators.add_all_indicators(df)
                    historical_data[symbol] = df
                    self.logger.info(f"Fetched {len(df)} candles for {symbol}")

            except Exception as e:
                self.logger.error(f"Error fetching data for {symbol}: {e}")

        if historical_data:
            self.trend_detector.train(historical_data)
        else:
            self.logger.warning("No historical data available for training")

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully."""
        self.logger.info("Shutdown signal received")
        self.stop()

    def start(self):
        """Start the trading bot."""
        self.logger.info("=" * 60)
        self.logger.info("STARTING TRADING BOT")
        self.logger.info("=" * 60)

        self.running = True
        self.notifier.send_sync("Trading bot started", "INFO")
        self.last_full_scan = datetime.min  # Force immediate full scan

        try:
            while self.running:
                now = datetime.now()

                # Full strategy scan every CHECK_INTERVAL (entry signals + exits)
                if (now - self.last_full_scan).total_seconds() >= Config.CHECK_INTERVAL:
                    self._trading_loop()
                    self.last_full_scan = now
                # Quick position check every POSITION_CHECK_INTERVAL (exits only)
                elif self.portfolio.get_all_positions():
                    self._quick_position_check()

                # Wait for next position check interval
                time.sleep(Config.POSITION_CHECK_INTERVAL)

        except Exception as e:
            self.logger.error(f"Critical error in main loop: {e}", exc_info=True)
            self.notifier.notify_error(f"Critical error: {e}")
        finally:
            self._shutdown()

    def stop(self):
        """Stop the trading bot."""
        self.logger.info("Stopping trading bot...")
        self.running = False

    def _trading_loop(self):
        """Main trading loop iteration."""
        try:
            self.logger.info("-" * 60)
            self.logger.info(f"Trading Loop - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            self.logger.info("-" * 60)

            # Update trading pairs (refreshes trending every 6 hours)
            self.active_pairs = self.pair_selector.get_trading_pairs(
                include_trending=Config.INCLUDE_TRENDING,
                max_total_pairs=Config.MAX_TRADING_PAIRS,
                max_trending=Config.MAX_TRENDING_PAIRS
            )

            # Check emergency stop
            if Config.EMERGENCY_STOP:
                self.logger.critical("EMERGENCY STOP IS ACTIVE - No trading allowed")
                return

            # Get account balance
            account_balance = self.exchange.get_available_balance('USD')
            self.logger.info(f"Account Balance: ${account_balance:.2f}")

            # Update risk manager
            self.risk_manager.reset_daily_stats(account_balance)

            # Check circuit breaker
            if self.risk_manager.check_daily_loss_limit(account_balance):
                self.logger.critical("Circuit breaker active - stopping trading")
                return

            # Display risk status
            self.logger.info(self.risk_manager.get_daily_summary())

            # Get current prices for open positions
            current_prices = {}
            for symbol in self.portfolio.get_all_positions().keys():
                ticker = self.exchange.get_ticker(symbol)
                if ticker:
                    current_prices[symbol] = ticker['last']

            # Display portfolio status
            if self.portfolio.get_all_positions():
                self.logger.info(self.portfolio.get_summary(current_prices))

            # Check existing positions for exits
            self._check_positions(current_prices)

            # Look for new trading opportunities
            self._find_opportunities(account_balance)

        except Exception as e:
            self.logger.error(f"Error in trading loop: {e}", exc_info=True)

    def _check_positions(self, current_prices: Dict[str, float]):
        """
        Check existing positions for exit signals.

        Args:
            current_prices: Dictionary of current prices
        """
        for symbol, position in list(self.portfolio.get_all_positions().items()):
            try:
                if symbol not in current_prices:
                    ticker = self.exchange.get_ticker(symbol)
                    if ticker:
                        current_prices[symbol] = ticker['last']
                    else:
                        continue

                current_price = current_prices[symbol]

                # Update highest price for trailing stop
                if symbol in self.highest_prices:
                    self.highest_prices[symbol] = max(self.highest_prices[symbol], current_price)
                else:
                    self.highest_prices[symbol] = current_price

                # Get market data
                df = self.exchange.get_ohlcv(
                    symbol,
                    timeframe=Config.TIMEFRAME,
                    limit=Config.LOOKBACK_PERIOD
                )

                if df.empty:
                    continue

                # Check if position should be closed (with trailing stop support)
                should_close, reason, new_trailing_stop = self.strategy.should_close_position(
                    symbol=symbol,
                    position_side=position.side,
                    entry_price=position.entry_price,
                    current_price=current_price,
                    df=df,
                    highest_price=self.highest_prices.get(symbol)
                )

                # Update trailing stop if provided
                if new_trailing_stop and new_trailing_stop > position.stop_loss:
                    self.portfolio.update_position_stop_loss(symbol, new_trailing_stop)
                    self.logger.info(f"{symbol}: Trailing stop updated to ${new_trailing_stop:.2f}")

                if should_close:
                    self._close_position(symbol, current_price, reason)
                    # Clean up highest price tracking
                    if symbol in self.highest_prices:
                        del self.highest_prices[symbol]

            except Exception as e:
                self.logger.error(f"Error checking position {symbol}: {e}")

    def _find_opportunities(self, account_balance: float):
        """
        Look for new trading opportunities.

        Args:
            account_balance: Current account balance
        """
        for symbol in self.active_pairs:
            try:
                # Skip if already have position
                if self.portfolio.has_position(symbol):
                    continue

                # Check if we can open new position
                can_open, reason = self.risk_manager.can_open_position(
                    symbol=symbol,
                    current_balance=account_balance,
                    open_positions=self.portfolio.get_all_positions()
                )

                if not can_open:
                    self.logger.debug(f"{symbol}: Cannot open position - {reason}")
                    continue

                # Get market data
                df = self.exchange.get_ohlcv(
                    symbol,
                    timeframe=Config.TIMEFRAME,
                    limit=Config.LOOKBACK_PERIOD
                )

                if df.empty:
                    continue

                # Analyze market (pass open positions for correlation filtering)
                open_positions = self.portfolio.get_all_positions()
                analysis = self.strategy.analyze(symbol, df, open_positions)

                # Act on signal
                if analysis['signal'] == 'BUY' and analysis['confidence'] >= Config.TREND_THRESHOLD:
                    self._open_long_position(symbol, analysis, account_balance)
                elif analysis['signal'] == 'SELL' and analysis['confidence'] >= Config.TREND_THRESHOLD:
                    # For now, we're only trading longs (buying crypto)
                    # Short selling crypto is more complex
                    self.logger.info(f"{symbol}: SELL signal but shorts not implemented")

            except Exception as e:
                self.logger.error(f"Error analyzing {symbol}: {e}")

    def _open_long_position(self, symbol: str, analysis: Dict, account_balance: float):
        """
        Open a long position with Kelly sizing and funding rate analysis.

        Args:
            symbol: Trading pair
            analysis: Strategy analysis result
            account_balance: Current account balance
        """
        try:
            entry_price = analysis['current_price']

            # Use ATR-based stop from advanced strategy if available
            stop_loss_pct = analysis.get('suggested_stop_pct', Config.STOP_LOSS_PERCENTAGE)
            stop_loss_price = entry_price * (1 - stop_loss_pct)
            take_profit_price = entry_price * (1 + stop_loss_pct * Config.TAKE_PROFIT_RATIO)

            # NEW: Check funding rates for overleveraged positions
            funding_ok, funding_reason, funding_adjustment = self.funding_analyzer.check_funding_for_trade(
                symbol, side='long'
            )

            if not funding_ok:
                self.logger.warning(f"{symbol}: Funding rate check failed - {funding_reason}")
                return

            # Adjust confidence based on funding rate
            adjusted_confidence = analysis['confidence'] * funding_adjustment

            self.logger.info(
                f"{symbol}: Funding rate check - Confidence adjusted {analysis['confidence']:.2f} -> "
                f"{adjusted_confidence:.2f} ({funding_reason})"
            )

            # NEW: Calculate position size using Kelly Criterion
            kelly_position_size = self.kelly_calculator.get_position_size(
                account_balance=account_balance,
                entry_price=entry_price,
                stop_loss_price=stop_loss_price,
                confidence_multiplier=adjusted_confidence  # Adjust Kelly based on confidence + funding
            )

            # Also calculate traditional position size for comparison
            traditional_position_size = self.risk_manager.calculate_position_size(
                account_balance=account_balance,
                entry_price=entry_price,
                stop_loss_price=stop_loss_price,
                symbol=symbol
            )

            # Use the more conservative of the two
            position_size = min(kelly_position_size, traditional_position_size)

            self.logger.info(
                f"{symbol}: Position sizing - Kelly: {kelly_position_size:.6f}, "
                f"Traditional: {traditional_position_size:.6f}, "
                f"Using: {position_size:.6f}"
            )

            if position_size == 0:
                self.logger.warning(f"{symbol}: Position size is zero")
                return

            # Validate order
            is_valid, error = self.risk_manager.validate_order(
                symbol=symbol,
                side='buy',
                amount=position_size,
                price=entry_price,
                account_balance=account_balance
            )

            if not is_valid:
                self.logger.warning(f"{symbol}: Order validation failed - {error}")
                return

            # Execute buy order
            self.logger.info(
                f"{symbol}: Opening LONG position - "
                f"Size: {position_size:.6f}, "
                f"Entry: ${entry_price:.2f}, "
                f"SL: ${stop_loss_price:.2f}, "
                f"TP: ${take_profit_price:.2f}"
            )

            order = self.exchange.create_market_order(symbol, 'buy', position_size)

            if order:
                # Record trade
                self.risk_manager.record_trade(symbol, 'buy', position_size, entry_price)

                # Open position in portfolio
                position = self.portfolio.open_position(
                    symbol=symbol,
                    side='long',
                    amount=position_size,
                    entry_price=entry_price,
                    stop_loss=stop_loss_price,
                    take_profit=take_profit_price
                )

                # Place stop loss order
                if Config.ENABLE_STOP_LOSS:
                    sl_order = self.exchange.create_stop_loss_order(
                        symbol, position_size, stop_loss_price
                    )
                    if sl_order:
                        self.portfolio.update_position_orders(
                            symbol, stop_loss_order_id=sl_order.get('id')
                        )

                # Notify
                self.notifier.notify_trade(
                    'BUY', symbol, position_size, entry_price, analysis['reason']
                )

                self.logger.info(f"{symbol}: Position opened successfully")

        except Exception as e:
            self.logger.error(f"Error opening position for {symbol}: {e}", exc_info=True)
            self.notifier.notify_error(f"Failed to open position for {symbol}: {e}")

    def _close_position(self, symbol: str, exit_price: float, reason: str):
        """
        Close a position and record trade for Kelly calculation.

        Args:
            symbol: Trading pair
            exit_price: Exit price
            reason: Reason for closing
        """
        try:
            position = self.portfolio.get_position(symbol)
            if not position:
                return

            self.logger.info(f"{symbol}: Closing position - {reason}")

            # Execute sell order
            order = self.exchange.create_market_order(symbol, 'sell', position.amount)

            if order:
                # Close position in portfolio
                pnl = self.portfolio.close_position(symbol, exit_price, reason)

                # NEW: Record trade for Kelly Criterion calculation
                pnl_pct = (exit_price - position.entry_price) / position.entry_price
                self.kelly_calculator.record_trade(
                    pnl_pct=pnl_pct,
                    entry_price=position.entry_price,
                    exit_price=exit_price,
                    symbol=symbol
                )

                # Cancel stop loss order if exists
                if position.stop_loss_order_id:
                    self.exchange.cancel_order(position.stop_loss_order_id, symbol)

                # Notify
                if pnl and pnl < 0:
                    self.notifier.notify_stop_loss(
                        symbol, position.amount, position.entry_price, exit_price, abs(pnl)
                    )
                else:
                    self.notifier.notify_trade(
                        'SELL', symbol, position.amount, exit_price, reason
                    )

                self.logger.info(f"{symbol}: Position closed - P&L: ${pnl:.2f} ({pnl_pct*100:+.2f}%)")

        except Exception as e:
            self.logger.error(f"Error closing position for {symbol}: {e}", exc_info=True)

    def _quick_position_check(self):
        """
        Quick position check for exits only (runs every POSITION_CHECK_INTERVAL).
        Lighter weight than full trading loop - only checks open positions.
        """
        try:
            for symbol, position in list(self.portfolio.get_all_positions().items()):
                # Get current price
                ticker = self.exchange.get_ticker(symbol)
                if not ticker:
                    continue

                current_price = ticker['last']

                # Update highest price for trailing stop
                if symbol in self.highest_prices:
                    self.highest_prices[symbol] = max(self.highest_prices[symbol], current_price)
                else:
                    self.highest_prices[symbol] = current_price

                # Get market data for strategy analysis
                df = self.exchange.get_ohlcv(
                    symbol,
                    timeframe=Config.TIMEFRAME,
                    limit=Config.LOOKBACK_PERIOD
                )

                if df.empty:
                    continue

                # Check if position should be closed
                should_close, reason, new_trailing_stop = self.strategy.should_close_position(
                    symbol=symbol,
                    position_side=position.side,
                    entry_price=position.entry_price,
                    current_price=current_price,
                    df=df,
                    highest_price=self.highest_prices.get(symbol)
                )

                # Update trailing stop if provided
                if new_trailing_stop and new_trailing_stop > position.stop_loss:
                    self.portfolio.update_position_stop_loss(symbol, new_trailing_stop)
                    self.logger.info(f"{symbol}: Trailing stop updated to ${new_trailing_stop:.2f}")

                if should_close:
                    self._close_position(symbol, current_price, reason)
                    if symbol in self.highest_prices:
                        del self.highest_prices[symbol]

        except Exception as e:
            self.logger.error(f"Error in quick position check: {e}")

    def _shutdown(self):
        """Graceful shutdown."""
        self.logger.info("=" * 60)
        self.logger.info("SHUTTING DOWN TRADING BOT")
        self.logger.info("=" * 60)

        # Display final status
        try:
            account_balance = self.exchange.get_available_balance('USD')
            current_prices = {}

            for symbol in self.portfolio.get_all_positions().keys():
                ticker = self.exchange.get_ticker(symbol)
                if ticker:
                    current_prices[symbol] = ticker['last']

            self.logger.info(self.portfolio.get_summary(current_prices))
            self.logger.info(self.risk_manager.get_daily_summary())

        except Exception as e:
            self.logger.error(f"Error getting final status: {e}")

        self.notifier.send_sync("Trading bot stopped", "INFO")
        self.logger.info("Shutdown complete")


def main():
    """Main entry point."""
    # Prevent multiple instances
    lockfile = str(Config.DATA_DIR / 'trading_bot.lock')
    lock = SingleInstanceLock(lockfile)

    if not lock.acquire():
        print("ERROR: Another instance of the trading bot is already running!")
        print("If you believe this is an error, delete the lock file:")
        print(f"  rm {lockfile}")
        sys.exit(1)

    try:
        bot = TradingBot()
        bot.start()
    except KeyboardInterrupt:
        print("\nShutdown requested by user")
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)
    finally:
        lock.release()


if __name__ == '__main__':
    main()
