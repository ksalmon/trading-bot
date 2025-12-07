"""
Portfolio management for tracking positions and performance.
"""

from typing import Dict, List, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
import json
from pathlib import Path
from config import Config


@dataclass
class Position:
    """Represents a trading position."""
    symbol: str
    side: str  # 'long' or 'short'
    amount: float
    entry_price: float
    entry_time: datetime
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    stop_loss_order_id: Optional[str] = None
    take_profit_order_id: Optional[str] = None

    def current_pnl(self, current_price: float) -> float:
        """Calculate current P&L."""
        if self.side == 'long':
            return (current_price - self.entry_price) * self.amount
        else:
            return (self.entry_price - current_price) * self.amount

    def current_pnl_pct(self, current_price: float) -> float:
        """Calculate current P&L percentage."""
        if self.side == 'long':
            return (current_price - self.entry_price) / self.entry_price
        else:
            return (self.entry_price - current_price) / self.entry_price

    def current_value(self, current_price: float) -> float:
        """Calculate current position value."""
        return self.amount * current_price

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        data = asdict(self)
        data['entry_time'] = self.entry_time.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict) -> 'Position':
        """Create from dictionary."""
        data['entry_time'] = datetime.fromisoformat(data['entry_time'])
        return cls(**data)


class Portfolio:
    """Manages trading portfolio and positions."""

    def __init__(self, logger):
        """
        Initialize portfolio manager.

        Args:
            logger: Logger instance
        """
        self.logger = logger
        self.positions: Dict[str, Position] = {}
        self.closed_positions: List[Dict] = []
        self.total_realized_pnl = 0.0

        # Load saved positions
        self.load_positions()

    def open_position(
        self,
        symbol: str,
        side: str,
        amount: float,
        entry_price: float,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        stop_loss_order_id: Optional[str] = None,
        take_profit_order_id: Optional[str] = None
    ) -> Position:
        """
        Open a new position.

        Args:
            symbol: Trading pair
            side: 'long' or 'short'
            amount: Position size
            entry_price: Entry price
            stop_loss: Stop loss price
            take_profit: Take profit price
            stop_loss_order_id: Stop loss order ID
            take_profit_order_id: Take profit order ID

        Returns:
            Created position
        """
        position = Position(
            symbol=symbol,
            side=side,
            amount=amount,
            entry_price=entry_price,
            entry_time=datetime.now(),
            stop_loss=stop_loss,
            take_profit=take_profit,
            stop_loss_order_id=stop_loss_order_id,
            take_profit_order_id=take_profit_order_id
        )

        self.positions[symbol] = position
        self.save_positions()

        self.logger.info(
            f"Position opened: {side.upper()} {amount:.6f} {symbol} @ ${entry_price:.2f}"
        )

        return position

    def close_position(
        self,
        symbol: str,
        exit_price: float,
        reason: str = ''
    ) -> Optional[float]:
        """
        Close a position.

        Args:
            symbol: Trading pair
            exit_price: Exit price
            reason: Reason for closing

        Returns:
            Realized P&L or None if position not found
        """
        if symbol not in self.positions:
            self.logger.warning(f"No position found for {symbol}")
            return None

        position = self.positions[symbol]
        pnl = position.current_pnl(exit_price)
        pnl_pct = position.current_pnl_pct(exit_price) * 100

        # Record closed position
        closed_position = position.to_dict()
        closed_position['exit_price'] = exit_price
        closed_position['exit_time'] = datetime.now().isoformat()
        closed_position['realized_pnl'] = pnl
        closed_position['realized_pnl_pct'] = pnl_pct
        closed_position['reason'] = reason

        self.closed_positions.append(closed_position)
        self.total_realized_pnl += pnl

        # Remove from open positions
        del self.positions[symbol]
        self.save_positions()

        self.logger.info(
            f"Position closed: {symbol} @ ${exit_price:.2f} | "
            f"P&L: ${pnl:.2f} ({pnl_pct:+.2f}%) | "
            f"Reason: {reason}"
        )

        return pnl

    def update_position_orders(
        self,
        symbol: str,
        stop_loss_order_id: Optional[str] = None,
        take_profit_order_id: Optional[str] = None
    ):
        """
        Update position order IDs.

        Args:
            symbol: Trading pair
            stop_loss_order_id: Stop loss order ID
            take_profit_order_id: Take profit order ID
        """
        if symbol in self.positions:
            if stop_loss_order_id:
                self.positions[symbol].stop_loss_order_id = stop_loss_order_id
            if take_profit_order_id:
                self.positions[symbol].take_profit_order_id = take_profit_order_id
            self.save_positions()

    def update_position_stop_loss(self, symbol: str, new_stop_loss: float):
        """
        Update position stop loss (for trailing stops).

        Args:
            symbol: Trading pair
            new_stop_loss: New stop loss price
        """
        if symbol in self.positions:
            self.positions[symbol].stop_loss = new_stop_loss
            self.save_positions()

    def get_position(self, symbol: str) -> Optional[Position]:
        """
        Get position for a symbol.

        Args:
            symbol: Trading pair

        Returns:
            Position or None
        """
        return self.positions.get(symbol)

    def has_position(self, symbol: str) -> bool:
        """
        Check if there's an open position for a symbol.

        Args:
            symbol: Trading pair

        Returns:
            True if position exists
        """
        return symbol in self.positions

    def get_all_positions(self) -> Dict[str, Position]:
        """Get all open positions."""
        return self.positions.copy()

    def get_total_exposure(self, current_prices: Dict[str, float]) -> float:
        """
        Calculate total portfolio exposure in USD.

        Args:
            current_prices: Dictionary of {symbol: current_price}

        Returns:
            Total exposure in USD
        """
        total = 0.0
        for symbol, position in self.positions.items():
            if symbol in current_prices:
                total += position.current_value(current_prices[symbol])
        return total

    def get_unrealized_pnl(self, current_prices: Dict[str, float]) -> float:
        """
        Calculate total unrealized P&L.

        Args:
            current_prices: Dictionary of {symbol: current_price}

        Returns:
            Total unrealized P&L
        """
        total_pnl = 0.0
        for symbol, position in self.positions.items():
            if symbol in current_prices:
                total_pnl += position.current_pnl(current_prices[symbol])
        return total_pnl

    def get_performance_stats(self) -> Dict:
        """
        Get performance statistics.

        Returns:
            Dictionary of performance metrics
        """
        if not self.closed_positions:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0.0,
                'total_realized_pnl': 0.0,
                'average_win': 0.0,
                'average_loss': 0.0,
                'profit_factor': 0.0
            }

        wins = [p['realized_pnl'] for p in self.closed_positions if p['realized_pnl'] > 0]
        losses = [p['realized_pnl'] for p in self.closed_positions if p['realized_pnl'] < 0]

        total_trades = len(self.closed_positions)
        winning_trades = len(wins)
        losing_trades = len(losses)
        win_rate = winning_trades / total_trades if total_trades > 0 else 0

        average_win = sum(wins) / len(wins) if wins else 0
        average_loss = sum(losses) / len(losses) if losses else 0
        profit_factor = abs(sum(wins) / sum(losses)) if losses and sum(losses) != 0 else 0

        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'total_realized_pnl': self.total_realized_pnl,
            'average_win': average_win,
            'average_loss': average_loss,
            'profit_factor': profit_factor
        }

    def save_positions(self):
        """Save positions to file."""
        data_dir = Config.DATA_DIR
        data_dir.mkdir(exist_ok=True, parents=True)

        positions_file = data_dir / 'positions.json'

        data = {
            'positions': {symbol: pos.to_dict() for symbol, pos in self.positions.items()},
            'closed_positions': self.closed_positions,
            'total_realized_pnl': self.total_realized_pnl
        }

        with open(positions_file, 'w') as f:
            json.dump(data, f, indent=2)

    def load_positions(self):
        """Load positions from file."""
        positions_file = Config.DATA_DIR / 'positions.json'

        if not positions_file.exists():
            return

        try:
            with open(positions_file, 'r') as f:
                data = json.load(f)

            # Load open positions
            for symbol, pos_data in data.get('positions', {}).items():
                self.positions[symbol] = Position.from_dict(pos_data)

            # Load closed positions
            self.closed_positions = data.get('closed_positions', [])
            self.total_realized_pnl = data.get('total_realized_pnl', 0.0)

            self.logger.info(
                f"Loaded {len(self.positions)} open positions, "
                f"{len(self.closed_positions)} closed positions"
            )
        except Exception as e:
            self.logger.error(f"Error loading positions: {e}")

    def get_summary(self, current_prices: Dict[str, float]) -> str:
        """
        Get formatted portfolio summary.

        Args:
            current_prices: Dictionary of {symbol: current_price}

        Returns:
            Formatted summary string
        """
        unrealized_pnl = self.get_unrealized_pnl(current_prices)
        total_exposure = self.get_total_exposure(current_prices)
        stats = self.get_performance_stats()

        summary = f"""
Portfolio Summary:
=================
Open Positions: {len(self.positions)}
Total Exposure: ${total_exposure:.2f}
Unrealized P&L: ${unrealized_pnl:.2f}

Performance Stats:
Total Trades: {stats['total_trades']}
Win Rate: {stats['win_rate']:.1%}
Total Realized P&L: ${stats['total_realized_pnl']:.2f}
Profit Factor: {stats['profit_factor']:.2f}

Open Positions:
        """

        for symbol, position in self.positions.items():
            if symbol in current_prices:
                current_price = current_prices[symbol]
                pnl = position.current_pnl(current_price)
                pnl_pct = position.current_pnl_pct(current_price) * 100

                summary += f"\n  {symbol}: {position.amount:.6f} @ ${position.entry_price:.2f}"
                summary += f" | Current: ${current_price:.2f}"
                summary += f" | P&L: ${pnl:+.2f} ({pnl_pct:+.2f}%)"

        return summary
