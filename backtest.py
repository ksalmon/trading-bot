#!/usr/bin/env python3
"""
Backtesting engine for the trading bot.
Tests strategy on historical data to validate performance.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
from dataclasses import dataclass, asdict
import json

from config import Config
from utils.logger import get_logger
from bot.exchange import KrakenExchange
from bot.indicators import TechnicalIndicators
from bot.strategy_advanced import AdvancedStrategy
from bot.pair_selector import PairSelector
from bot.timeframe_analyzer import TimeframeAnalyzer
from ml.trend_detector import TrendDetector


@dataclass
class BacktestTrade:
    """Represents a backtested trade."""
    symbol: str
    entry_time: datetime
    entry_price: float
    exit_time: datetime
    exit_price: float
    position_size: float
    side: str  # 'long' or 'short'
    pnl: float
    pnl_pct: float
    exit_reason: str
    ml_confidence: float
    filters_passed: int = 0  # Number of advanced strategy filters passed


class Backtester:
    """Backtesting engine."""

    def __init__(self, initial_capital: float = 2000):
        """
        Initialize backtester.

        Args:
            initial_capital: Starting capital for backtest
        """
        self.logger = get_logger('Backtester', Config.LOGS_DIR, 'INFO')
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.positions: Dict[str, Dict] = {}
        self.trades: List[BacktestTrade] = []
        self.equity_curve: List[Tuple[datetime, float]] = []

        # Initialize components
        self.exchange = KrakenExchange(self.logger, dry_run=True)
        self.trend_detector = TrendDetector(self.logger)
        self.timeframe_analyzer = TimeframeAnalyzer(self.logger, self.exchange)
        self.strategy = AdvancedStrategy(
            self.logger,
            self.trend_detector,
            self.exchange,
            timeframe_analyzer=self.timeframe_analyzer
        )
        self.indicators = TechnicalIndicators()

        # Backtest settings
        self.commission_rate = 0.0026  # Kraken taker fee (0.26%)
        self.slippage = 0.001  # 0.1% slippage

        # Track highest prices for trailing stops
        self.highest_prices: Dict[str, float] = {}

    def fetch_historical_data(
        self,
        symbol: str,
        days_back: int = 90,
        timeframe: str = '1h'
    ) -> pd.DataFrame:
        """
        Fetch historical OHLCV data.

        Args:
            symbol: Trading pair
            days_back: Number of days of history
            timeframe: Candle timeframe

        Returns:
            DataFrame with OHLCV data
        """
        self.logger.info(f"Fetching {days_back} days of {timeframe} data for {symbol}...")

        # Calculate number of candles needed
        candles_per_day = {
            '1m': 1440,
            '5m': 288,
            '15m': 96,
            '1h': 24,
            '4h': 6,
            '1d': 1
        }

        limit = min(days_back * candles_per_day.get(timeframe, 24), 720)  # Max 720

        df = self.exchange.get_ohlcv(symbol, timeframe, limit)

        if df.empty:
            self.logger.warning(f"No data fetched for {symbol}")
            return df

        # Don't add indicators here - let strategy add them to each slice
        # This avoids look-ahead bias in indicator calculations

        self.logger.info(f"Fetched {len(df)} candles for {symbol}")
        return df

    def calculate_position_size(
        self,
        entry_price: float,
        stop_loss_price: float
    ) -> float:
        """
        Calculate position size based on risk management.

        Args:
            entry_price: Entry price
            stop_loss_price: Stop loss price

        Returns:
            Position size
        """
        # Risk per trade
        max_risk = self.capital * Config.MAX_RISK_PER_TRADE

        # Risk per unit
        risk_per_unit = abs(entry_price - stop_loss_price)

        if risk_per_unit == 0:
            return 0

        position_size = max_risk / risk_per_unit

        # Apply max position size
        max_value = self.capital * Config.MAX_POSITION_SIZE
        max_size = max_value / entry_price

        return min(position_size, max_size)

    def apply_commission_and_slippage(
        self,
        price: float,
        side: str
    ) -> float:
        """
        Apply realistic commission and slippage.

        Args:
            price: Base price
            side: 'buy' or 'sell'

        Returns:
            Adjusted price
        """
        if side == 'buy':
            # Pay more when buying (slippage + commission)
            return price * (1 + self.slippage + self.commission_rate)
        else:
            # Get less when selling
            return price * (1 - self.slippage - self.commission_rate)

    def open_position(
        self,
        symbol: str,
        timestamp: datetime,
        price: float,
        ml_confidence: float,
        stop_loss_pct: float = None,
        filters_passed: int = 0
    ):
        """
        Open a backtest position.

        Args:
            symbol: Trading pair
            timestamp: Entry time
            price: Entry price
            ml_confidence: ML model confidence
            stop_loss_pct: ATR-based stop loss percentage (from advanced strategy)
            filters_passed: Number of strategy filters that passed
        """
        # Use ATR-based stop if provided, otherwise default
        if stop_loss_pct is None:
            stop_loss_pct = Config.STOP_LOSS_PERCENTAGE

        stop_loss = price * (1 - stop_loss_pct)

        # Calculate position size
        position_size = self.calculate_position_size(price, stop_loss)

        if position_size == 0:
            return

        # Apply costs
        entry_price = self.apply_commission_and_slippage(price, 'buy')
        position_value = position_size * entry_price

        # Check if we have enough capital
        if position_value > self.capital:
            return

        # Open position
        self.positions[symbol] = {
            'entry_time': timestamp,
            'entry_price': entry_price,
            'position_size': position_size,
            'stop_loss': stop_loss,
            'stop_loss_pct': stop_loss_pct,
            'ml_confidence': ml_confidence,
            'filters_passed': filters_passed,
            'highest_price': entry_price  # For trailing stop
        }

        # Initialize highest price tracking
        self.highest_prices[symbol] = entry_price

        self.capital -= position_value

        self.logger.debug(
            f"OPEN {symbol} @ ${entry_price:.2f}, "
            f"Size: {position_size:.6f}, "
            f"Stop: {stop_loss_pct*100:.1f}%, "
            f"Filters: {filters_passed}"
        )

    def close_position(
        self,
        symbol: str,
        timestamp: datetime,
        price: float,
        reason: str
    ):
        """
        Close a backtest position.

        Args:
            symbol: Trading pair
            timestamp: Exit time
            price: Exit price
            reason: Exit reason
        """
        if symbol not in self.positions:
            return

        position = self.positions[symbol]

        # Apply costs
        exit_price = self.apply_commission_and_slippage(price, 'sell')

        # Calculate P&L
        pnl = (exit_price - position['entry_price']) * position['position_size']
        pnl_pct = (exit_price / position['entry_price'] - 1) * 100

        # Update capital
        position_value = position['position_size'] * exit_price
        self.capital += position_value

        # Record trade
        trade = BacktestTrade(
            symbol=symbol,
            entry_time=position['entry_time'],
            entry_price=position['entry_price'],
            exit_time=timestamp,
            exit_price=exit_price,
            position_size=position['position_size'],
            side='long',
            pnl=pnl,
            pnl_pct=pnl_pct,
            exit_reason=reason,
            ml_confidence=position['ml_confidence'],
            filters_passed=position.get('filters_passed', 0)
        )

        self.trades.append(trade)

        self.logger.debug(
            f"CLOSE {symbol} @ ${exit_price:.2f}, "
            f"P&L: ${pnl:.2f} ({pnl_pct:+.2f}%), "
            f"Reason: {reason}"
        )

        # Remove position and highest price tracking
        del self.positions[symbol]
        if symbol in self.highest_prices:
            del self.highest_prices[symbol]

    def run_backtest(
        self,
        symbols: List[str],
        days_back: int = 30,
        timeframe: str = '1h'
    ) -> Dict:
        """
        Run backtest on multiple symbols.

        Args:
            symbols: List of trading pairs
            days_back: Days of historical data
            timeframe: Candle timeframe

        Returns:
            Backtest results
        """
        self.logger.info("=" * 60)
        self.logger.info("Starting Backtest")
        self.logger.info("=" * 60)
        self.logger.info(f"Initial Capital: ${self.initial_capital:,.2f}")
        self.logger.info(f"Pairs: {', '.join(symbols)}")
        self.logger.info(f"Period: {days_back} days ({timeframe} candles)")
        self.logger.info("=" * 60)

        # Fetch and prepare data for all symbols
        data = {}
        for symbol in symbols:
            df = self.fetch_historical_data(symbol, days_back, timeframe)
            if not df.empty:
                data[symbol] = df

        if not data:
            self.logger.error("No data fetched for backtesting")
            return {}

        # Train ML model on historical data (need to add indicators for training)
        self.logger.info("Training ML model on historical data...")
        training_data = {}
        for symbol, df in data.items():
            training_data[symbol] = self.indicators.add_all_indicators(df.copy())
        self.trend_detector.train(training_data)

        # Get combined timeline
        all_timestamps = set()
        for df in data.values():
            all_timestamps.update(df.index)

        timestamps = sorted(list(all_timestamps))

        # Run simulation
        self.logger.info(f"Running simulation on {len(timestamps)} time points...")

        for i, timestamp in enumerate(timestamps):
            # Record equity
            total_equity = self.capital
            for symbol, position in self.positions.items():
                if symbol in data and timestamp in data[symbol].index:
                    current_price = data[symbol].loc[timestamp, 'close']
                    position_value = position['position_size'] * current_price
                    total_equity += position_value

            self.equity_curve.append((timestamp, total_equity))

            # Check each symbol
            for symbol in symbols:
                if symbol not in data or timestamp not in data[symbol].index:
                    continue

                df = data[symbol].loc[:timestamp]

                if len(df) < Config.LOOKBACK_PERIOD:
                    continue

                current_price = df.iloc[-1]['close']

                # Check existing position for exit
                if symbol in self.positions:
                    position = self.positions[symbol]

                    # Update highest price for trailing stop
                    candle_high = float(df.iloc[-1]['high'])
                    candle_low = float(df.iloc[-1]['low'])

                    if symbol in self.highest_prices:
                        self.highest_prices[symbol] = max(self.highest_prices[symbol], candle_high)
                    else:
                        self.highest_prices[symbol] = candle_high

                    # Stop loss check - use LOW of candle for more realistic simulation
                    if candle_low <= position['stop_loss']:
                        # Exit at stop loss price (not the low, which could be a wick)
                        exit_price = position['stop_loss']
                        self.close_position(symbol, timestamp, exit_price, 'Stop Loss')
                        continue

                    # Take profit check - use HIGH of candle with ATR-based stop
                    stop_loss_pct = position.get('stop_loss_pct', Config.STOP_LOSS_PERCENTAGE)
                    take_profit_pct = stop_loss_pct * Config.TAKE_PROFIT_RATIO
                    take_profit_price = position['entry_price'] * (1 + take_profit_pct)

                    if candle_high >= take_profit_price:
                        # Exit at take profit price
                        self.close_position(symbol, timestamp, take_profit_price,
                                          f"Profit target ({take_profit_pct*100:.1f}%)")
                        continue

                    # Advanced strategy exit check (includes trailing stops, regime changes, divergences)
                    should_close, reason, new_trailing_stop = self.strategy.should_close_position(
                        symbol=symbol,
                        position_side='long',
                        entry_price=position['entry_price'],
                        current_price=current_price,
                        df=df,
                        highest_price=self.highest_prices.get(symbol)
                    )

                    # Update trailing stop if provided
                    if new_trailing_stop and new_trailing_stop > position['stop_loss']:
                        self.positions[symbol]['stop_loss'] = new_trailing_stop

                    if should_close:
                        self.close_position(symbol, timestamp, current_price, reason)
                        continue

                # Check for entry signal (pass open_positions for correlation filtering)
                if symbol not in self.positions and len(self.positions) < Config.MAX_TRADING_PAIRS:
                    analysis = self.strategy.analyze(symbol, df, self.positions)

                    if analysis['signal'] == 'BUY' and analysis['confidence'] >= Config.TREND_THRESHOLD:
                        # Use ATR-based stop from analysis if available
                        stop_loss_pct = analysis.get('suggested_stop_pct', Config.STOP_LOSS_PERCENTAGE)
                        filters_passed = len(analysis.get('filters_passed', []))

                        self.open_position(
                            symbol=symbol,
                            timestamp=timestamp,
                            price=current_price,
                            ml_confidence=analysis.get('ml_confidence', 0.5),
                            stop_loss_pct=stop_loss_pct,
                            filters_passed=filters_passed
                        )

            # Progress update
            if (i + 1) % 100 == 0:
                pct = (i + 1) / len(timestamps) * 100
                self.logger.info(f"Progress: {pct:.1f}% ({i+1}/{len(timestamps)})")

        # Close any remaining positions
        for symbol in list(self.positions.keys()):
            if symbol in data:
                final_price = data[symbol].iloc[-1]['close']
                final_time = data[symbol].index[-1]
                self.close_position(symbol, final_time, final_price, 'Backtest End')

        # Calculate results
        results = self._calculate_results()

        return results

    def _calculate_results(self) -> Dict:
        """Calculate backtest performance metrics."""
        if not self.trades:
            return {
                'error': 'No trades executed during backtest'
            }

        # Basic metrics
        total_trades = len(self.trades)
        winning_trades = [t for t in self.trades if t.pnl > 0]
        losing_trades = [t for t in self.trades if t.pnl < 0]

        total_pnl = sum(t.pnl for t in self.trades)
        final_capital = self.capital + sum(
            p['position_size'] * self.exchange.get_ticker(symbol)['last']
            for symbol, p in self.positions.items()
            if self.exchange.get_ticker(symbol)
        )

        win_rate = len(winning_trades) / total_trades if total_trades > 0 else 0

        # Calculate returns
        total_return = (final_capital - self.initial_capital) / self.initial_capital
        total_return_pct = total_return * 100

        # Average win/loss
        avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0

        # Profit factor
        gross_profit = sum(t.pnl for t in winning_trades)
        gross_loss = abs(sum(t.pnl for t in losing_trades))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0

        # Max drawdown
        equity_series = pd.Series([e[1] for e in self.equity_curve])
        rolling_max = equity_series.expanding().max()
        drawdown = (equity_series - rolling_max) / rolling_max
        max_drawdown = drawdown.min()

        # Sharpe ratio (simplified, assuming 0% risk-free rate)
        returns = equity_series.pct_change().dropna()
        sharpe_ratio = (returns.mean() / returns.std() * np.sqrt(365)) if len(returns) > 0 else 0

        results = {
            'initial_capital': self.initial_capital,
            'final_capital': final_capital,
            'total_pnl': total_pnl,
            'total_return_pct': total_return_pct,
            'total_trades': total_trades,
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'profit_factor': profit_factor,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'trades': [asdict(t) for t in self.trades]
        }

        return results

    def print_results(self, results: Dict):
        """Print backtest results."""
        print("\n" + "=" * 60)
        print("BACKTEST RESULTS")
        print("=" * 60)

        if 'error' in results:
            print(f"ERROR: {results['error']}")
            return

        print(f"\n📊 Performance Summary")
        print(f"{'─' * 60}")
        print(f"Initial Capital:     ${results['initial_capital']:>12,.2f}")
        print(f"Final Capital:       ${results['final_capital']:>12,.2f}")
        print(f"Total P&L:           ${results['total_pnl']:>12,.2f}")
        print(f"Total Return:        {results['total_return_pct']:>12.2f}%")
        print()

        print(f"📈 Trading Statistics")
        print(f"{'─' * 60}")
        print(f"Total Trades:        {results['total_trades']:>12}")
        print(f"Winning Trades:      {results['winning_trades']:>12}")
        print(f"Losing Trades:       {results['losing_trades']:>12}")
        print(f"Win Rate:            {results['win_rate']*100:>12.1f}%")
        print()

        print(f"💰 Win/Loss Analysis")
        print(f"{'─' * 60}")
        print(f"Average Win:         ${results['avg_win']:>12.2f}")
        print(f"Average Loss:        ${results['avg_loss']:>12.2f}")
        print(f"Profit Factor:       {results['profit_factor']:>12.2f}")
        print()

        print(f"📉 Risk Metrics")
        print(f"{'─' * 60}")
        print(f"Max Drawdown:        {results['max_drawdown']*100:>12.2f}%")
        print(f"Sharpe Ratio:        {results['sharpe_ratio']:>12.2f}")
        print()

        # Per-Symbol Breakdown
        print(f"📊 Per-Symbol Performance")
        print(f"{'─' * 60}")
        symbol_stats = {}
        for trade in results['trades']:
            symbol = trade['symbol']
            if symbol not in symbol_stats:
                symbol_stats[symbol] = {'trades': 0, 'wins': 0, 'total_pnl': 0}
            symbol_stats[symbol]['trades'] += 1
            if trade['pnl'] > 0:
                symbol_stats[symbol]['wins'] += 1
            symbol_stats[symbol]['total_pnl'] += trade['pnl']

        for symbol, stats in sorted(symbol_stats.items()):
            win_rate = stats['wins'] / stats['trades'] * 100 if stats['trades'] > 0 else 0
            print(
                f"{symbol:10} | "
                f"Trades: {stats['trades']:2} | "
                f"Win Rate: {win_rate:5.1f}% | "
                f"P&L: ${stats['total_pnl']:>8.2f}"
            )
        print()

        # Exit Reason Analysis
        print(f"🚪 Exit Reason Breakdown")
        print(f"{'─' * 60}")
        exit_reasons = {}
        for trade in results['trades']:
            reason = trade['exit_reason']
            if reason not in exit_reasons:
                exit_reasons[reason] = {'count': 0, 'wins': 0, 'total_pnl': 0}
            exit_reasons[reason]['count'] += 1
            if trade['pnl'] > 0:
                exit_reasons[reason]['wins'] += 1
            exit_reasons[reason]['total_pnl'] += trade['pnl']

        for reason, stats in sorted(exit_reasons.items(), key=lambda x: x[1]['count'], reverse=True):
            win_rate = stats['wins'] / stats['count'] * 100 if stats['count'] > 0 else 0
            avg_pnl = stats['total_pnl'] / stats['count'] if stats['count'] > 0 else 0
            print(
                f"{reason[:35]:35} | "
                f"Count: {stats['count']:2} | "
                f"Win%: {win_rate:5.1f}% | "
                f"Avg: ${avg_pnl:>6.2f}"
            )
        print()

        # Filter Analysis (Advanced Strategy)
        print(f"🔍 Filter Quality Analysis")
        print(f"{'─' * 60}")
        filter_stats = {}
        for trade in results['trades']:
            filters = trade.get('filters_passed', 0)
            if filters not in filter_stats:
                filter_stats[filters] = {'count': 0, 'wins': 0, 'total_pnl': 0}
            filter_stats[filters]['count'] += 1
            if trade['pnl'] > 0:
                filter_stats[filters]['wins'] += 1
            filter_stats[filters]['total_pnl'] += trade['pnl']

        for filters, stats in sorted(filter_stats.items()):
            win_rate = stats['wins'] / stats['count'] * 100 if stats['count'] > 0 else 0
            avg_pnl = stats['total_pnl'] / stats['count'] if stats['count'] > 0 else 0
            print(
                f"{filters} filters passed | "
                f"Trades: {stats['count']:2} | "
                f"Win%: {win_rate:5.1f}% | "
                f"Avg P&L: ${avg_pnl:>7.2f}"
            )
        print()

        # Trade log (last 10)
        print(f"📝 Recent Trades (Last 10)")
        print(f"{'─' * 60}")
        for trade in results['trades'][-10:]:
            pnl_color = '+' if trade['pnl'] > 0 else ''
            # Convert timestamps to strings if needed
            entry_time = str(trade['entry_time'])[:10] if hasattr(trade['entry_time'], 'strftime') else trade['entry_time'][:10]
            exit_time = str(trade['exit_time'])[:10] if hasattr(trade['exit_time'], 'strftime') else trade['exit_time'][:10]
            print(
                f"{trade['symbol']:8} | "
                f"{entry_time} → {exit_time} | "
                f"${pnl_color}{trade['pnl']:>7.2f} ({pnl_color}{trade['pnl_pct']:>6.2f}%) | "
                f"{trade['exit_reason']}"
            )

        print("=" * 60)

    def save_results(self, results: Dict, filename: str = 'backtest_results.json'):
        """Save results to JSON file."""
        output_path = Config.DATA_DIR / filename

        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)

        self.logger.info(f"Results saved to {output_path}")


def main():
    """Run backtest."""
    import argparse

    parser = argparse.ArgumentParser(description='Backtest the trading bot')
    parser.add_argument('--capital', type=float, default=2000, help='Initial capital')
    parser.add_argument('--days', type=int, default=30, help='Days to backtest')
    parser.add_argument('--pairs', type=str, default='AUTO',
                       help='Trading pairs (comma-separated) or AUTO for dynamic selection')
    parser.add_argument('--timeframe', type=str, default='1h', help='Candle timeframe')

    args = parser.parse_args()

    # Create backtester
    backtester = Backtester(initial_capital=args.capital)

    # Determine which pairs to use
    if args.pairs.upper() == 'AUTO' or Config.USE_DYNAMIC_PAIRS:
        # Use dynamic pair selection
        backtester.logger.info("Using dynamic pair selection...")
        pair_selector = PairSelector(backtester.logger, backtester.exchange)

        pairs = pair_selector.get_trading_pairs(
            include_trending=Config.INCLUDE_TRENDING,
            max_total_pairs=Config.MAX_TRADING_PAIRS,
            max_trending=Config.MAX_TRENDING_PAIRS
        )

        # Show pair selection summary
        backtester.logger.info(pair_selector.get_summary())
    else:
        # Use manually specified pairs
        pairs = [p.strip() for p in args.pairs.split(',')]
        backtester.logger.info(f"Using manually specified pairs: {', '.join(pairs)}")

    # Run backtest
    results = backtester.run_backtest(
        symbols=pairs,
        days_back=args.days,
        timeframe=args.timeframe
    )

    # Display results
    backtester.print_results(results)

    # Save results
    backtester.save_results(results)

    print(f"\n✅ Backtest complete! Results saved to data/backtest_results.json")


if __name__ == '__main__':
    main()
