"""
Multi-Timeframe Analysis Module
Analyzes trend across multiple timeframes to ensure confluence.
Only trades when all timeframes align in the same direction.
"""

import pandas as pd
from typing import Dict, Tuple, Optional
from bot.indicators import TechnicalIndicators


class TimeframeAnalyzer:
    """Analyzes multiple timeframes for trend confluence."""

    def __init__(self, logger, exchange):
        """
        Initialize timeframe analyzer.

        Args:
            logger: Logger instance
            exchange: Exchange instance for fetching data
        """
        self.logger = logger
        self.exchange = exchange
        self.indicators = TechnicalIndicators()

    def get_timeframe_trend(self, symbol: str, timeframe: str, limit: int = 50) -> Tuple[str, float]:
        """
        Get trend direction for a specific timeframe.

        Args:
            symbol: Trading pair
            timeframe: Timeframe (1h, 4h, 1d)
            limit: Number of candles to fetch

        Returns:
            Tuple of (trend_direction, confidence)
            trend_direction: 'up', 'down', 'neutral', 'unknown'
            confidence: 0.0 to 1.0
        """
        try:
            # Fetch OHLCV data for timeframe
            df = self.exchange.get_ohlcv(symbol, timeframe=timeframe, limit=limit)

            if df.empty or len(df) < 20:
                return 'unknown', 0.0

            # Add indicators
            df = self.indicators.add_all_indicators(df)

            latest = df.iloc[-1]

            # Get key indicators
            ema9 = float(latest.get('ema_9', 0))
            ema21 = float(latest.get('ema_21', 0))
            ema50 = float(latest.get('ema_50', 0))
            adx = float(latest.get('ADX_14', 0))
            close = float(latest['close'])

            # Check for invalid data
            if any(pd.isna(x) or x == 0 for x in [ema9, ema21, ema50]):
                return 'unknown', 0.0

            # Determine trend based on EMA alignment
            if ema9 > ema21 > ema50:
                trend = 'up'
                # Calculate confidence based on ADX and price position
                confidence = min(adx / 50.0, 1.0)  # ADX-based confidence

                # Boost confidence if price is above all EMAs
                if close > ema9:
                    confidence = min(confidence * 1.2, 1.0)

            elif ema9 < ema21 < ema50:
                trend = 'down'
                confidence = min(adx / 50.0, 1.0)

                # Boost confidence if price is below all EMAs
                if close < ema9:
                    confidence = min(confidence * 1.2, 1.0)

            else:
                # No clear alignment - neutral/ranging
                trend = 'neutral'
                confidence = 1.0 - min(adx / 50.0, 1.0)  # High confidence in neutrality if low ADX

            return trend, confidence

        except Exception as e:
            self.logger.error(f"Error analyzing {timeframe} trend for {symbol}: {e}")
            return 'unknown', 0.0

    def analyze_confluence(
        self,
        symbol: str,
        primary_timeframe: str = '1h',
        higher_timeframes: list = None
    ) -> Dict:
        """
        Analyze trend confluence across multiple timeframes.

        Args:
            symbol: Trading pair
            primary_timeframe: Primary trading timeframe (default 1h)
            higher_timeframes: List of higher timeframes to check (default ['4h', '1d'])

        Returns:
            Dictionary with confluence analysis
        """
        if higher_timeframes is None:
            higher_timeframes = ['4h', '1d']

        # Get trend for each timeframe
        timeframe_trends = {}

        # Primary timeframe
        primary_trend, primary_conf = self.get_timeframe_trend(symbol, primary_timeframe, limit=100)
        timeframe_trends[primary_timeframe] = {
            'trend': primary_trend,
            'confidence': primary_conf
        }

        # Higher timeframes
        for tf in higher_timeframes:
            trend, conf = self.get_timeframe_trend(symbol, tf, limit=50)
            timeframe_trends[tf] = {
                'trend': trend,
                'confidence': conf
            }

        # Check for confluence
        all_trends = [data['trend'] for data in timeframe_trends.values()]

        # Bullish confluence: All timeframes bullish or neutral (no downtrends)
        bullish_confluence = (
            all_trends.count('up') >= 2 and
            'down' not in all_trends and
            'unknown' not in all_trends
        )

        # Bearish confluence: All timeframes bearish or neutral (no uptrends)
        bearish_confluence = (
            all_trends.count('down') >= 2 and
            'up' not in all_trends and
            'unknown' not in all_trends
        )

        # Perfect bullish alignment: All timeframes bullish
        perfect_bullish = all(trend == 'up' for trend in all_trends if trend != 'unknown')

        # Perfect bearish alignment: All timeframes bearish
        perfect_bearish = all(trend == 'down' for trend in all_trends if trend != 'unknown')

        # Calculate overall confidence (average of all timeframes)
        avg_confidence = sum(data['confidence'] for data in timeframe_trends.values()) / len(timeframe_trends)

        # Determine signal
        if perfect_bullish:
            signal = 'STRONG_BUY'
            confidence = avg_confidence * 1.2  # Boost for perfect alignment
        elif bullish_confluence:
            signal = 'BUY'
            confidence = avg_confidence
        elif perfect_bearish:
            signal = 'STRONG_SELL'
            confidence = avg_confidence * 1.2
        elif bearish_confluence:
            signal = 'SELL'
            confidence = avg_confidence
        else:
            signal = 'HOLD'
            confidence = 0.0

        # Build summary
        trend_summary = ' | '.join([
            f"{tf}: {data['trend']}"
            for tf, data in timeframe_trends.items()
        ])

        return {
            'signal': signal,
            'confidence': min(confidence, 1.0),
            'timeframe_trends': timeframe_trends,
            'bullish_confluence': bullish_confluence,
            'bearish_confluence': bearish_confluence,
            'perfect_alignment': perfect_bullish or perfect_bearish,
            'trend_summary': trend_summary,
            'primary_trend': primary_trend
        }

    def is_aligned_for_long(self, symbol: str) -> Tuple[bool, str, float]:
        """
        Check if timeframes are aligned for a long position.

        Args:
            symbol: Trading pair

        Returns:
            Tuple of (is_aligned, reason, confidence)
        """
        analysis = self.analyze_confluence(symbol)

        if analysis['signal'] in ['STRONG_BUY', 'BUY']:
            return True, analysis['trend_summary'], analysis['confidence']
        else:
            reason = f"Timeframes not aligned for long: {analysis['trend_summary']}"
            return False, reason, 0.0

    def get_higher_timeframe_bias(self, symbol: str) -> str:
        """
        Get the bias from higher timeframes only (4h, 1d).

        Args:
            symbol: Trading pair

        Returns:
            'bullish', 'bearish', 'neutral', or 'unknown'
        """
        try:
            tf_4h, conf_4h = self.get_timeframe_trend(symbol, '4h', limit=50)
            tf_1d, conf_1d = self.get_timeframe_trend(symbol, '1d', limit=50)

            # If both bullish, return bullish
            if tf_4h == 'up' and tf_1d == 'up':
                return 'bullish'

            # If both bearish, return bearish
            elif tf_4h == 'down' and tf_1d == 'down':
                return 'bearish'

            # If one unknown, use the other
            elif tf_4h == 'unknown':
                return 'bullish' if tf_1d == 'up' else 'bearish' if tf_1d == 'down' else 'neutral'
            elif tf_1d == 'unknown':
                return 'bullish' if tf_4h == 'up' else 'bearish' if tf_4h == 'down' else 'neutral'

            # Mixed signals
            else:
                return 'neutral'

        except Exception as e:
            self.logger.error(f"Error getting HTF bias for {symbol}: {e}")
            return 'unknown'
