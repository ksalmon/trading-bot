"""
Funding Rate Analysis for Cryptocurrency Futures
Analyzes funding rates to detect overleveraged positions and market sentiment.

High positive funding = Too many longs, potential reversal
High negative funding = Too many shorts, potential bounce
"""

from typing import Dict, Optional, Tuple
from datetime import datetime


class FundingRateAnalyzer:
    """Analyzes funding rates from futures markets."""

    def __init__(self, logger, exchange):
        """
        Initialize funding rate analyzer.

        Args:
            logger: Logger instance
            exchange: Exchange instance (must support funding rates)
        """
        self.logger = logger
        self.exchange = exchange

        # Funding rate thresholds (annualized %)
        self.extreme_positive = 0.10  # 10% annualized = very bullish positioning
        self.high_positive = 0.05  # 5% annualized = bullish positioning
        self.neutral = 0.01  # ±1% = neutral
        self.high_negative = -0.05  # -5% annualized = bearish positioning
        self.extreme_negative = -0.10  # -10% annualized = very bearish positioning

    def get_funding_rate(self, symbol: str) -> Optional[Dict]:
        """
        Fetch current funding rate for a symbol.

        Args:
            symbol: Trading pair (e.g., 'BTC/USD:USD' for perpetual)

        Returns:
            Dictionary with funding rate data or None if not available
        """
        try:
            # Convert spot symbol to futures symbol if needed
            if ':' not in symbol:
                # Try common perpetual formats
                futures_symbol = f"{symbol}:USD"
            else:
                futures_symbol = symbol

            # Fetch funding rate from exchange
            funding_data = self.exchange.exchange.fetch_funding_rate(futures_symbol)

            if not funding_data:
                self.logger.debug(f"No funding rate data for {futures_symbol}")
                return None

            return {
                'symbol': symbol,
                'futures_symbol': futures_symbol,
                'funding_rate': funding_data.get('fundingRate', 0),
                'funding_timestamp': funding_data.get('fundingTimestamp'),
                'next_funding_time': funding_data.get('fundingDatetime'),
                'mark_price': funding_data.get('markPrice'),
                'index_price': funding_data.get('indexPrice')
            }

        except Exception as e:
            self.logger.debug(f"Could not fetch funding rate for {symbol}: {e}")
            return None

    def analyze_funding_rate(self, funding_rate: float) -> Tuple[str, str, float]:
        """
        Analyze funding rate and provide interpretation.

        Args:
            funding_rate: Funding rate (e.g., 0.0001 = 0.01% per 8 hours)

        Returns:
            Tuple of (signal, interpretation, caution_level)
            signal: 'BULLISH', 'BEARISH', 'NEUTRAL', 'CAUTION_LONG', 'CAUTION_SHORT'
            interpretation: Human-readable interpretation
            caution_level: 0.0 to 1.0 (how cautious to be)
        """
        # Annualize funding rate (assuming 8-hour funding periods = 3x per day)
        annualized_rate = funding_rate * 3 * 365

        if annualized_rate >= self.extreme_positive:
            # Extremely high positive funding = overleveraged longs
            return (
                'CAUTION_LONG',
                f'Extreme positive funding ({annualized_rate*100:.1f}% APR) - '
                'Longs heavily overleveraged, high risk of liquidation cascade',
                1.0  # Maximum caution
            )

        elif annualized_rate >= self.high_positive:
            # High positive funding = many longs
            return (
                'CAUTION_LONG',
                f'High positive funding ({annualized_rate*100:.1f}% APR) - '
                'Many long positions, consider reducing size or waiting',
                0.7  # High caution
            )

        elif annualized_rate >= self.neutral:
            # Moderate positive funding = normal bullish sentiment
            return (
                'NEUTRAL',
                f'Positive funding ({annualized_rate*100:.1f}% APR) - '
                'Moderate bullish sentiment, normal conditions',
                0.2  # Low caution
            )

        elif annualized_rate >= self.high_negative:
            # Negative funding but not extreme
            return (
                'NEUTRAL',
                f'Negative funding ({annualized_rate*100:.1f}% APR) - '
                'Moderate bearish sentiment, normal conditions',
                0.2  # Low caution
            )

        elif annualized_rate >= self.extreme_negative:
            # High negative funding = many shorts
            return (
                'BULLISH',
                f'High negative funding ({annualized_rate*100:.1f}% APR) - '
                'Shorts paying longs, potential short squeeze setup',
                0.3  # Moderate opportunity
            )

        else:
            # Extremely negative funding = overleveraged shorts
            return (
                'BULLISH',
                f'Extreme negative funding ({annualized_rate*100:.1f}% APR) - '
                'Shorts heavily overleveraged, strong short squeeze potential',
                0.5  # Significant opportunity
            )

    def check_funding_for_trade(self, symbol: str, side: str = 'long') -> Tuple[bool, str, float]:
        """
        Check if funding rate is favorable for a trade.

        Args:
            symbol: Trading pair
            side: 'long' or 'short'

        Returns:
            Tuple of (is_favorable, reason, confidence_adjustment)
            confidence_adjustment: Multiplier for trade confidence (0.5 to 1.5)
        """
        funding_data = self.get_funding_rate(symbol)

        if not funding_data:
            # No funding data available - neutral
            return True, "Funding rate data not available", 1.0

        funding_rate = funding_data['funding_rate']
        signal, interpretation, caution_level = self.analyze_funding_rate(funding_rate)

        if side == 'long':
            if signal == 'CAUTION_LONG':
                # High caution for longs
                adjustment = 1.0 - caution_level  # Reduce confidence
                return (
                    False if caution_level >= 0.7 else True,
                    interpretation,
                    adjustment
                )

            elif signal == 'BULLISH':
                # Favorable for longs (negative funding)
                adjustment = 1.0 + (caution_level * 0.5)  # Boost confidence
                return True, interpretation, adjustment

            else:
                # Neutral
                return True, interpretation, 1.0

        else:  # short
            if signal == 'CAUTION_SHORT':
                adjustment = 1.0 - caution_level
                return (
                    False if caution_level >= 0.7 else True,
                    interpretation,
                    adjustment
                )

            elif signal == 'BEARISH':
                adjustment = 1.0 + (caution_level * 0.5)
                return True, interpretation, adjustment

            else:
                return True, interpretation, 1.0

    def get_market_sentiment(self, symbols: list) -> Dict:
        """
        Get overall market sentiment from funding rates across multiple symbols.

        Args:
            symbols: List of trading pairs to check

        Returns:
            Dictionary with aggregated sentiment data
        """
        funding_rates = []
        valid_symbols = []

        for symbol in symbols:
            data = self.get_funding_rate(symbol)
            if data:
                funding_rates.append(data['funding_rate'])
                valid_symbols.append(symbol)

        if not funding_rates:
            return {
                'sentiment': 'UNKNOWN',
                'average_funding': 0.0,
                'symbols_checked': len(symbols),
                'valid_data': 0
            }

        avg_funding = sum(funding_rates) / len(funding_rates)
        signal, interpretation, _ = self.analyze_funding_rate(avg_funding)

        return {
            'sentiment': signal,
            'average_funding': avg_funding,
            'annualized_rate': avg_funding * 3 * 365,
            'interpretation': interpretation,
            'symbols_checked': len(symbols),
            'valid_data': len(funding_rates),
            'individual_rates': dict(zip(valid_symbols, funding_rates))
        }

    def display_funding_info(self, symbol: str) -> str:
        """
        Display funding rate information for a symbol.

        Args:
            symbol: Trading pair

        Returns:
            Formatted string with funding info
        """
        funding_data = self.get_funding_rate(symbol)

        if not funding_data:
            return f"{symbol}: Funding rate data not available"

        funding_rate = funding_data['funding_rate']
        annualized = funding_rate * 3 * 365
        signal, interpretation, caution = self.analyze_funding_rate(funding_rate)

        return f"""
{symbol} Funding Rate Analysis:
================================
Current Rate: {funding_rate*100:.4f}% per 8h
Annualized: {annualized*100:.2f}% APR
Signal: {signal}
Caution Level: {caution*100:.0f}%

{interpretation}

Next Funding: {funding_data.get('next_funding_time', 'Unknown')}
Mark Price: ${funding_data.get('mark_price', 0):.2f}
        """
