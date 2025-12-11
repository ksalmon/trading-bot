"""
Kelly Criterion Position Sizing Calculator
Calculates optimal position size based on win rate and risk/reward ratio.
Uses fractional Kelly (25-50%) for safety.
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple
from datetime import datetime, timedelta


class KellyCalculator:
    """Calculates position size using Kelly Criterion."""

    def __init__(self, logger, data_dir: Path):
        """
        Initialize Kelly calculator.

        Args:
            logger: Logger instance
            data_dir: Directory to store performance tracking
        """
        self.logger = logger
        self.data_dir = data_dir
        self.performance_file = data_dir / 'kelly_performance.json'

        # Default values (conservative)
        self.default_win_rate = 0.45  # 45% win rate assumption
        self.default_avg_win = 0.03  # 3% average win
        self.default_avg_loss = 0.015  # 1.5% average loss

        # Kelly fraction (conservative - use 25% or 50% of full Kelly)
        self.kelly_fraction = 0.5  # Half Kelly

        # Load historical performance
        self.performance_data = self._load_performance()

    def _load_performance(self) -> Dict:
        """Load historical performance data."""
        if self.performance_file.exists():
            try:
                with open(self.performance_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.warning(f"Could not load Kelly performance data: {e}")

        # Initialize with defaults
        return {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'total_win_pct': 0.0,
            'total_loss_pct': 0.0,
            'trades': [],
            'last_updated': datetime.now().isoformat()
        }

    def _save_performance(self):
        """Save performance data to disk."""
        try:
            self.performance_data['last_updated'] = datetime.now().isoformat()
            with open(self.performance_file, 'w') as f:
                json.dump(self.performance_data, f, indent=2)
        except Exception as e:
            self.logger.error(f"Error saving Kelly performance data: {e}")

    def record_trade(self, pnl_pct: float, entry_price: float, exit_price: float, symbol: str):
        """
        Record a closed trade for Kelly calculation.

        Args:
            pnl_pct: P&L as percentage (0.03 = 3%)
            entry_price: Entry price
            exit_price: Exit price
            symbol: Trading pair
        """
        is_win = pnl_pct > 0

        # Update counters
        self.performance_data['total_trades'] += 1

        if is_win:
            self.performance_data['winning_trades'] += 1
            self.performance_data['total_win_pct'] += abs(pnl_pct)
        else:
            self.performance_data['losing_trades'] += 1
            self.performance_data['total_loss_pct'] += abs(pnl_pct)

        # Record trade (keep last 100 trades)
        trade_record = {
            'timestamp': datetime.now().isoformat(),
            'symbol': symbol,
            'pnl_pct': pnl_pct,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'is_win': is_win
        }

        self.performance_data['trades'].append(trade_record)

        # Keep only last 100 trades
        if len(self.performance_data['trades']) > 100:
            self.performance_data['trades'] = self.performance_data['trades'][-100:]

        # Save to disk
        self._save_performance()

        self.logger.debug(
            f"Kelly: Recorded trade - {symbol} P&L: {pnl_pct*100:.2f}% "
            f"(Win Rate: {self.get_win_rate()*100:.1f}%)"
        )

    def get_win_rate(self, lookback_trades: int = 50) -> float:
        """
        Calculate win rate from recent trades.

        Args:
            lookback_trades: Number of recent trades to consider

        Returns:
            Win rate (0.0 to 1.0)
        """
        total_trades = self.performance_data['total_trades']

        if total_trades == 0:
            return self.default_win_rate

        # Use recent trades if available
        if len(self.performance_data['trades']) >= 10:
            recent_trades = self.performance_data['trades'][-lookback_trades:]
            wins = sum(1 for t in recent_trades if t['is_win'])
            win_rate = wins / len(recent_trades)
        else:
            # Use overall stats
            winning_trades = self.performance_data['winning_trades']
            win_rate = winning_trades / total_trades

        return win_rate

    def get_average_win_loss(self, lookback_trades: int = 50) -> Tuple[float, float]:
        """
        Calculate average win and average loss from recent trades.

        Args:
            lookback_trades: Number of recent trades to consider

        Returns:
            Tuple of (avg_win, avg_loss) as percentages
        """
        total_trades = self.performance_data['total_trades']

        if total_trades == 0:
            return self.default_avg_win, self.default_avg_loss

        # Use recent trades if available
        if len(self.performance_data['trades']) >= 10:
            recent_trades = self.performance_data['trades'][-lookback_trades:]

            wins = [t['pnl_pct'] for t in recent_trades if t['is_win']]
            losses = [abs(t['pnl_pct']) for t in recent_trades if not t['is_win']]

            avg_win = sum(wins) / len(wins) if wins else self.default_avg_win
            avg_loss = sum(losses) / len(losses) if losses else self.default_avg_loss
        else:
            # Use overall stats
            winning_trades = self.performance_data['winning_trades']
            losing_trades = self.performance_data['losing_trades']

            avg_win = (
                self.performance_data['total_win_pct'] / winning_trades
                if winning_trades > 0 else self.default_avg_win
            )
            avg_loss = (
                self.performance_data['total_loss_pct'] / losing_trades
                if losing_trades > 0 else self.default_avg_loss
            )

        return avg_win, avg_loss

    def calculate_kelly_pct(self, win_rate: float = None, avg_win: float = None, avg_loss: float = None) -> float:
        """
        Calculate Kelly percentage for position sizing.

        Kelly Formula: f* = (p * b - q) / b
        where:
            p = win probability
            q = loss probability (1-p)
            b = reward/risk ratio (avg_win / avg_loss)

        Args:
            win_rate: Win rate (0.0 to 1.0), None = use historical
            avg_win: Average win percentage, None = use historical
            avg_loss: Average loss percentage, None = use historical

        Returns:
            Kelly percentage (0.0 to 1.0), capped at 10%
        """
        # Use historical data if not provided
        if win_rate is None:
            win_rate = self.get_win_rate()

        if avg_win is None or avg_loss is None:
            avg_win, avg_loss = self.get_average_win_loss()

        # Kelly parameters
        p = win_rate
        q = 1 - win_rate
        b = avg_win / avg_loss if avg_loss > 0 else 2.0  # Reward/risk ratio

        # Calculate full Kelly
        kelly_full = (p * b - q) / b

        # Handle negative Kelly (system has negative expectancy)
        if kelly_full <= 0:
            self.logger.warning(
                f"Negative Kelly: {kelly_full:.4f} "
                f"(Win Rate: {win_rate*100:.1f}%, R/R: {b:.2f})"
            )
            return 0.01  # Minimum 1% position size

        # Apply Kelly fraction for safety (half Kelly)
        kelly_pct = kelly_full * self.kelly_fraction

        # Cap at 10% max position size for safety
        kelly_pct = min(kelly_pct, 0.10)

        # Ensure minimum 1% position size
        kelly_pct = max(kelly_pct, 0.01)

        self.logger.debug(
            f"Kelly Calculation: "
            f"Win Rate: {win_rate*100:.1f}%, "
            f"Avg Win: {avg_win*100:.1f}%, "
            f"Avg Loss: {avg_loss*100:.1f}%, "
            f"R/R: {b:.2f}, "
            f"Full Kelly: {kelly_full*100:.1f}%, "
            f"Fractional ({self.kelly_fraction*100:.0f}%): {kelly_pct*100:.1f}%"
        )

        return kelly_pct

    def get_position_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss_price: float,
        confidence_multiplier: float = 1.0
    ) -> float:
        """
        Calculate position size using Kelly Criterion.

        Args:
            account_balance: Total account balance
            entry_price: Entry price
            stop_loss_price: Stop loss price
            confidence_multiplier: Multiplier based on signal confidence (0.5 to 1.5)

        Returns:
            Position size (number of units to buy)
        """
        # Calculate Kelly percentage
        kelly_pct = self.calculate_kelly_pct()

        # Adjust based on confidence
        adjusted_kelly = kelly_pct * confidence_multiplier

        # Calculate position value based on Kelly
        position_value = account_balance * adjusted_kelly

        # Calculate position size
        position_size = position_value / entry_price

        return position_size

    def get_stats(self) -> Dict:
        """Get current Kelly statistics."""
        win_rate = self.get_win_rate()
        avg_win, avg_loss = self.get_average_win_loss()
        kelly_pct = self.calculate_kelly_pct()

        return {
            'total_trades': self.performance_data['total_trades'],
            'win_rate': win_rate,
            'avg_win_pct': avg_win,
            'avg_loss_pct': avg_loss,
            'reward_risk_ratio': avg_win / avg_loss if avg_loss > 0 else 0,
            'kelly_pct': kelly_pct,
            'kelly_fraction': self.kelly_fraction,
            'recent_trades': len(self.performance_data['trades'])
        }

    def display_stats(self) -> str:
        """Display Kelly statistics as formatted string."""
        stats = self.get_stats()

        return f"""
Kelly Criterion Statistics:
===========================
Total Trades: {stats['total_trades']}
Win Rate: {stats['win_rate']*100:.1f}%
Avg Win: {stats['avg_win_pct']*100:.2f}%
Avg Loss: {stats['avg_loss_pct']*100:.2f}%
Reward/Risk Ratio: {stats['reward_risk_ratio']:.2f}
Kelly Position Size: {stats['kelly_pct']*100:.1f}% (using {stats['kelly_fraction']*100:.0f}% Kelly)
Recent Trades Tracked: {stats['recent_trades']}
        """
