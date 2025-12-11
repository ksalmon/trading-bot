"""
Risk management system for the trading bot.
Handles position sizing, stop-losses, and circuit breakers.
"""

from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
from config import Config


class RiskManager:
    """Manages risk for all trading operations."""

    def __init__(self, logger, notifier):
        """
        Initialize risk manager.

        Args:
            logger: Logger instance
            notifier: Notification manager
        """
        self.logger = logger
        self.notifier = notifier

        # Track daily performance
        self.daily_start_balance = 0.0
        self.daily_pnl = 0.0
        self.last_reset_date = datetime.now().date()
        self.circuit_breaker_active = False

        # Track trades
        self.trades_today = 0
        self.max_trades_per_day = 20

        self.logger.info("Risk Manager initialized")

    def reset_daily_stats(self, current_balance: float):
        """
        Reset daily statistics.

        Args:
            current_balance: Current account balance
        """
        today = datetime.now().date()

        if today > self.last_reset_date:
            self.daily_start_balance = current_balance
            self.daily_pnl = 0.0
            self.last_reset_date = today
            self.trades_today = 0
            self.circuit_breaker_active = False
            self.logger.info(f"Daily stats reset - Starting balance: ${current_balance:.2f}")

    def reset_circuit_breaker(self, current_balance: float):
        """
        Manually reset the circuit breaker if it was triggered by error.
        Should only be called after verifying the account is in good standing.

        Args:
            current_balance: Current verified account balance
        """
        if current_balance > 0:
            self.circuit_breaker_active = False
            self.daily_start_balance = current_balance
            self.daily_pnl = 0.0
            self.logger.info(
                f"Circuit breaker manually reset - Balance: ${current_balance:.2f}"
            )

    def calculate_position_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss_price: float,
        symbol: str
    ) -> float:
        """
        Calculate position size based on risk per trade.

        Args:
            account_balance: Current account balance
            entry_price: Intended entry price
            stop_loss_price: Stop loss price
            symbol: Trading pair

        Returns:
            Position size in base currency
        """
        # Maximum risk per trade
        max_risk_amount = account_balance * Config.MAX_RISK_PER_TRADE

        # Calculate risk per unit
        risk_per_unit = abs(entry_price - stop_loss_price)

        if risk_per_unit == 0:
            self.logger.warning("Stop loss price equals entry price")
            return 0.0

        # Calculate position size
        position_size = max_risk_amount / risk_per_unit

        # Apply maximum position size constraint
        max_position_value = account_balance * Config.MAX_POSITION_SIZE
        max_position_size = max_position_value / entry_price

        final_position_size = min(position_size, max_position_size)

        self.logger.info(
            f"Position sizing for {symbol}: "
            f"Risk=${max_risk_amount:.2f}, "
            f"Size={final_position_size:.6f}, "
            f"Value=${final_position_size * entry_price:.2f}"
        )

        return final_position_size

    def calculate_stop_loss_price(self, entry_price: float, side: str) -> float:
        """
        Calculate stop loss price.

        Args:
            entry_price: Entry price
            side: 'buy' or 'sell'

        Returns:
            Stop loss price
        """
        if side == 'buy':
            # For long positions, stop loss is below entry
            stop_loss = entry_price * (1 - Config.STOP_LOSS_PERCENTAGE)
        else:
            # For short positions, stop loss is above entry
            stop_loss = entry_price * (1 + Config.STOP_LOSS_PERCENTAGE)

        return stop_loss

    def calculate_take_profit_price(
        self,
        entry_price: float,
        stop_loss_price: float,
        side: str
    ) -> float:
        """
        Calculate take profit price based on risk:reward ratio.

        Args:
            entry_price: Entry price
            stop_loss_price: Stop loss price
            side: 'buy' or 'sell'

        Returns:
            Take profit price
        """
        risk = abs(entry_price - stop_loss_price)
        reward = risk * Config.TAKE_PROFIT_RATIO

        if side == 'buy':
            take_profit = entry_price + reward
        else:
            take_profit = entry_price - reward

        return take_profit

    def check_daily_loss_limit(self, current_balance: float) -> bool:
        """
        Check if daily loss limit has been exceeded.

        Args:
            current_balance: Current account balance

        Returns:
            True if trading should stop
        """
        if not Config.ENABLE_DAILY_LIMIT:
            return False

        # Guard against invalid balance (API errors return 0)
        if current_balance <= 0:
            self.logger.warning("Invalid balance received (0 or negative) - skipping loss limit check")
            return self.circuit_breaker_active  # Keep current state

        self.reset_daily_stats(current_balance)

        # Calculate daily P&L
        self.daily_pnl = current_balance - self.daily_start_balance
        daily_loss_pct = self.daily_pnl / self.daily_start_balance if self.daily_start_balance > 0 else 0

        # Guard against unrealistic loss percentages (likely API error)
        if daily_loss_pct <= -0.5:  # More than 50% loss is likely an error
            self.logger.warning(
                f"Unrealistic daily loss detected ({daily_loss_pct:.2%}) - "
                f"likely API error, skipping circuit breaker trigger"
            )
            return self.circuit_breaker_active  # Keep current state

        if daily_loss_pct <= -Config.MAX_DAILY_LOSS:
            if not self.circuit_breaker_active:
                self.circuit_breaker_active = True
                self.logger.critical(
                    f"DAILY LOSS LIMIT EXCEEDED: "
                    f"${self.daily_pnl:.2f} ({daily_loss_pct:.2%})"
                )
                self.notifier.notify_circuit_breaker(
                    "Daily loss limit exceeded",
                    self.daily_pnl
                )
            return True

        return False

    def check_trade_limit(self) -> bool:
        """
        Check if daily trade limit has been exceeded.

        Returns:
            True if more trades are allowed
        """
        if self.trades_today >= self.max_trades_per_day:
            self.logger.warning(f"Daily trade limit reached: {self.trades_today}")
            return False
        return True

    def can_open_position(
        self,
        symbol: str,
        current_balance: float,
        open_positions: Dict[str, Dict]
    ) -> Tuple[bool, str]:
        """
        Check if a new position can be opened.

        Args:
            symbol: Trading pair
            current_balance: Current account balance
            open_positions: Dictionary of currently open positions

        Returns:
            Tuple of (can_open, reason)
        """
        # Check emergency stop
        if Config.EMERGENCY_STOP:
            return False, "Emergency stop is active"

        # Check circuit breaker
        if self.circuit_breaker_active:
            return False, "Circuit breaker is active"

        # Check daily loss limit
        if self.check_daily_loss_limit(current_balance):
            return False, "Daily loss limit exceeded"

        # Check trade limit
        if not self.check_trade_limit():
            return False, "Daily trade limit reached"

        # Check if already have position in this symbol
        if symbol in open_positions:
            return False, f"Already have open position in {symbol}"

        # Check account balance
        if current_balance < 100:  # Minimum balance
            return False, "Insufficient account balance"

        return True, "OK"

    def record_trade(self, symbol: str, side: str, amount: float, price: float):
        """
        Record a trade for tracking.

        Args:
            symbol: Trading pair
            side: 'buy' or 'sell'
            amount: Amount traded
            price: Execution price
        """
        self.trades_today += 1
        self.logger.info(
            f"Trade recorded: {side} {amount:.6f} {symbol} @ ${price:.2f} "
            f"(Trade {self.trades_today}/{self.max_trades_per_day})"
        )

    def validate_order(
        self,
        symbol: str,
        side: str,
        amount: float,
        price: float,
        account_balance: float
    ) -> Tuple[bool, str]:
        """
        Validate an order before execution.

        Args:
            symbol: Trading pair
            side: 'buy' or 'sell'
            amount: Amount to trade
            price: Order price
            account_balance: Current account balance

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check amount is positive
        if amount <= 0:
            return False, "Amount must be positive"

        # Check price is positive
        if price <= 0:
            return False, "Price must be positive"

        # For buy orders, check if we have enough balance
        if side == 'buy':
            order_value = amount * price
            # Add 0.5% for fees
            total_cost = order_value * 1.005

            if total_cost > account_balance:
                return False, f"Insufficient balance: need ${total_cost:.2f}, have ${account_balance:.2f}"

        # Check position size relative to account
        position_value = amount * price
        position_pct = position_value / account_balance if account_balance > 0 else 1.0

        if position_pct > Config.MAX_POSITION_SIZE:
            return False, f"Position too large: {position_pct:.1%} > {Config.MAX_POSITION_SIZE:.1%}"

        return True, "OK"

    def get_status(self, current_balance: float) -> Dict:
        """
        Get current risk management status.

        Args:
            current_balance: Current account balance

        Returns:
            Status dictionary
        """
        self.reset_daily_stats(current_balance)

        daily_pnl_pct = (self.daily_pnl / self.daily_start_balance * 100) if self.daily_start_balance > 0 else 0

        return {
            'circuit_breaker_active': self.circuit_breaker_active,
            'emergency_stop': Config.EMERGENCY_STOP,
            'daily_start_balance': self.daily_start_balance,
            'current_balance': current_balance,
            'daily_pnl': self.daily_pnl,
            'daily_pnl_pct': daily_pnl_pct,
            'daily_loss_limit': Config.MAX_DAILY_LOSS * 100,
            'trades_today': self.trades_today,
            'max_trades_per_day': self.max_trades_per_day,
            'can_trade': not self.circuit_breaker_active and not Config.EMERGENCY_STOP
        }

    def get_daily_summary(self) -> str:
        """Get formatted daily summary."""
        status = self.get_status(self.daily_start_balance + self.daily_pnl)

        summary = f"""
Daily Risk Summary:
==================
Starting Balance: ${status['daily_start_balance']:.2f}
Current Balance: ${status['current_balance']:.2f}
Daily P&L: ${status['daily_pnl']:.2f} ({status['daily_pnl_pct']:.2f}%)
Loss Limit: {status['daily_loss_limit']:.1f}%

Trades Today: {status['trades_today']}/{status['max_trades_per_day']}
Circuit Breaker: {'ACTIVE' if status['circuit_breaker_active'] else 'Inactive'}
Emergency Stop: {'ACTIVE' if status['emergency_stop'] else 'Inactive'}

Trading Status: {'ALLOWED' if status['can_trade'] else 'BLOCKED'}
        """
        return summary
