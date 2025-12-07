"""
ML-enhanced trend following trading strategy.
Combines technical indicators with machine learning for signal generation.
"""

from typing import Dict, Optional, Tuple
import pandas as pd
from bot.indicators import TechnicalIndicators
from ml.trend_detector import TrendDetector
from config import Config


class TrendFollowingStrategy:
    """ML-enhanced trend following strategy."""

    def __init__(self, logger, trend_detector: TrendDetector):
        """
        Initialize strategy.

        Args:
            logger: Logger instance
            trend_detector: ML trend detector instance
        """
        self.logger = logger
        self.trend_detector = trend_detector
        self.indicators = TechnicalIndicators()

        self.logger.info("Trend Following Strategy initialized")

    def _check_higher_timeframe_trend(self, df: pd.DataFrame, timeframe_multiplier: int = 4) -> str:
        """
        Check trend on higher timeframe by resampling data.

        Args:
            df: DataFrame with OHLCV data
            timeframe_multiplier: How many periods to aggregate (4x15m = 1h)

        Returns:
            'up', 'down', or 'sideways'
        """
        if df.empty or len(df) < 50:
            return 'sideways'

        try:
            # Resample using pandas resample for datetime index
            # Determine resample rule based on current timeframe
            timeframe_map = {
                '1m': 1,
                '5m': 5,
                '15m': 15,
                '1h': 60,
                '4h': 240,
                '1d': 1440
            }

            current_tf_minutes = timeframe_map.get(Config.TIMEFRAME, 60)
            higher_tf_minutes = current_tf_minutes * timeframe_multiplier
            resample_rule = f'{higher_tf_minutes}min'  # Use 'min' instead of deprecated 'T'

            agg_dict = {
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }

            df_htf = df.resample(resample_rule).agg(agg_dict).dropna()

            if len(df_htf) < 50:
                return 'sideways'

            # Add indicators to higher timeframe
            df_htf = self.indicators.add_all_indicators(df_htf)

            # Detect trend on higher timeframe
            htf_trend = self.indicators.detect_trend_direction(df_htf)

            return htf_trend
        except Exception as e:
            self.logger.warning(f"Error checking HTF trend: {e}")
            return 'sideways'

    def analyze(self, symbol: str, df: pd.DataFrame) -> Dict:
        """
        Analyze market data and generate trading signal.

        Args:
            symbol: Trading pair
            df: DataFrame with OHLCV data

        Returns:
            Analysis dictionary with signal and confidence
        """
        if df.empty or len(df) < Config.LOOKBACK_PERIOD:
            self.logger.warning(f"{symbol}: Insufficient data for analysis")
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': 'Insufficient data'
            }

        # Check higher timeframe trend (4x current = 1h if we're on 15m)
        htf_trend = self._check_higher_timeframe_trend(df, timeframe_multiplier=4)

        # Add all technical indicators
        df = self.indicators.add_all_indicators(df)

        # Get current market state
        latest = df.iloc[-1]
        current_price = latest['close']

        # Detect trend direction
        trend_direction = self.indicators.detect_trend_direction(df)
        trend_strength = self.indicators.calculate_trend_strength(df)

        # Get features for ML model
        features = self.indicators.get_signal_features(df)

        # Detect candlestick patterns
        patterns = self.indicators.detect_candlestick_patterns(df)

        # Find support/resistance levels
        sr_levels = self.indicators.find_support_resistance(df)

        # Detect volume regime
        volume_regime = self.indicators.detect_volume_regime(df)

        # Detect volatility regime
        volatility_regime = self.indicators.detect_volatility_regime(df)

        # Get ML prediction
        ml_prediction, ml_confidence = self.trend_detector.predict_trend(features)

        # Combine ML prediction with technical analysis
        signal, confidence, reason = self._generate_signal(
            trend_direction=trend_direction,
            trend_strength=trend_strength,
            ml_prediction=ml_prediction,
            ml_confidence=ml_confidence,
            features=features,
            latest=latest,
            patterns=patterns,
            sr_levels=sr_levels,
            volume_regime=volume_regime,
            volatility_regime=volatility_regime,
            htf_trend=htf_trend
        )

        analysis = {
            'symbol': symbol,
            'signal': signal,
            'confidence': confidence,
            'reason': reason,
            'current_price': current_price,
            'trend_direction': trend_direction,
            'trend_strength': trend_strength,
            'ml_prediction': ml_prediction,
            'ml_confidence': ml_confidence,
            'features': features
        }

        self.logger.info(
            f"{symbol} Analysis: {signal} (confidence: {confidence:.1%}) - {reason}"
        )

        return analysis

    def _generate_signal(
        self,
        trend_direction: str,
        trend_strength: float,
        ml_prediction: int,
        ml_confidence: float,
        features: Dict[str, float],
        latest: pd.Series,
        patterns: Dict[str, bool] = None,
        sr_levels: Dict[str, list] = None,
        volume_regime: Dict[str, any] = None,
        volatility_regime: Dict[str, any] = None,
        htf_trend: str = 'sideways'
    ) -> Tuple[str, float, str]:
        """
        Generate trading signal from analysis.

        Args:
            trend_direction: 'up', 'down', or 'sideways'
            trend_strength: 0-1 trend strength score
            ml_prediction: 1 for buy, -1 for sell, 0 for hold
            ml_confidence: ML model confidence
            features: Feature dictionary
            latest: Latest candle data

        Returns:
            Tuple of (signal, confidence, reason)
        """
        reasons = []
        buy_score = 0.0
        sell_score = 0.0

        # ML signal - DISABLED (use pure technical analysis)
        # ML is unreliable in trending markets and adds complexity
        # Technical indicators are sufficient for entry/exit signals
        pass  # Skip ML entirely

        # MULTI-TIMEFRAME CONFIRMATION - Critical filter
        # Only take long positions when higher timeframe agrees
        if htf_trend == 'up':
            buy_score += 0.30  # Strong confirmation from higher timeframe
            reasons.append("HTF uptrend")
        elif htf_trend == 'down':
            # Higher timeframe is down - reject all longs
            return 'HOLD', 0.0, "HTF downtrend - no longs"
        elif htf_trend == 'sideways':
            # Sideways HTF = be more cautious
            buy_score *= 0.85
            reasons.append("HTF sideways (cautious)")

        # Trend direction signal - prefer uptrends for dip buying
        if trend_direction == 'up':
            buy_score += 0.20  # Buy dips in uptrends (reduced from 0.25, HTF more important)
            reasons.append("LTF uptrend")
        elif trend_direction == 'sideways':
            buy_score += 0.05  # Neutral market - less favorable
            reasons.append("LTF sideways")
        # Don't add score for downtrends

        # RSI confirmation - BUY DIPS with confirmation
        if 'rsi' in features:
            rsi = features['rsi'] * 100
            # More selective: deeper oversold + MACD must confirm
            if rsi <= 30:  # Deeper oversold (was 35)
                buy_score += 0.35  # Higher weight for confirmed dips
                reasons.append(f"RSI oversold ({rsi:.0f})")
            elif rsi <= 35 and 'macd_signal' in features and features['macd_signal'] > 0:
                # Mild oversold but MACD confirming upward momentum
                buy_score += 0.25
                reasons.append(f"RSI oversold ({rsi:.0f}) + MACD confirm")

        # MACD confirmation (increased weight)
        if 'macd_signal' in features:
            if features['macd_signal'] > 0:
                buy_score += 0.15  # Increased from 0.1
                reasons.append("MACD bullish")
            else:
                sell_score += 0.15
                reasons.append("MACD bearish")

        # EMA alignment (increased weight) - CRITICAL FILTER
        if all(f'price_to_ema{period}' in features for period in [9, 21, 50]):
            all_above = all(features[f'price_to_ema{period}'] > 0 for period in [9, 21, 50])
            all_below = all(features[f'price_to_ema{period}'] < 0 for period in [9, 21, 50])

            if all_above:
                buy_score += 0.20  # Increased importance
                reasons.append("Price above all EMAs")
            elif all_below:
                # Price below all EMAs = downtrend, don't buy dips here
                # Unless we have VERY strong reversal signals (hammer + support + oversold RSI)
                if not (patterns and patterns.get('hammer') and 'rsi' in features and features['rsi'] * 100 < 25):
                    return 'HOLD', 0.0, "Price below all EMAs - weak setup"
                reasons.append("Price below EMAs (reversal attempt)")

        # Volume confirmation (increased weight)
        if 'volume_ratio' in features:
            if features['volume_ratio'] > 1.3:  # More lenient threshold
                # High volume supports the signal
                if buy_score > sell_score:
                    buy_score += 0.10  # Increased from 0.05
                    reasons.append("High volume")
                elif sell_score > buy_score:
                    sell_score += 0.10
                    reasons.append("High volume")

        # CANDLESTICK PATTERNS - Powerful reversal signals
        if patterns:
            if patterns.get('hammer'):
                buy_score += 0.20
                reasons.append("Hammer pattern")
            if patterns.get('bullish_engulfing'):
                buy_score += 0.25
                reasons.append("Bullish engulfing")
            if patterns.get('morning_star'):
                buy_score += 0.30
                reasons.append("Morning star")
            if patterns.get('pin_bar') and 'rsi' in features and features['rsi'] * 100 < 35:
                buy_score += 0.15
                reasons.append("Pin bar at oversold")

        # SUPPORT/RESISTANCE - Bounce confirmation
        if sr_levels:
            current_price = latest['close']
            support_levels = sr_levels.get('support', [])

            if self.indicators.price_near_level(current_price, support_levels, threshold=0.015):
                buy_score += 0.20
                reasons.append("At support level")

        # VOLUME REGIME - Accumulation confirmation
        if volume_regime:
            if volume_regime.get('accumulation'):
                buy_score += 0.15
                reasons.append("Volume accumulation")
            if volume_regime.get('regime') == 'high' and buy_score > sell_score:
                buy_score += 0.10
                reasons.append("High volume confirmation")

        # VOLATILITY REGIME - Adjust for market conditions
        if volatility_regime:
            vol_regime = volatility_regime.get('regime', 'normal')
            if vol_regime == 'low':
                # Low volatility = range-bound, be more selective
                buy_score *= 0.9
                reasons.append("Low volatility (cautious)")
            elif vol_regime == 'high':
                # High volatility = require stronger signals
                buy_score *= 0.85
                reasons.append("High volatility (cautious)")
            # Normal volatility = no adjustment

        # Determine final signal
        confidence_threshold = Config.TREND_THRESHOLD

        # QUALITY OVER QUANTITY - Require strong confluence
        # Must have HTF uptrend (already filtered above)
        # Must have at least 2 of: RSI oversold, Pattern, Support level, Volume accumulation
        confluence_signals = 0

        if 'rsi' in features and features['rsi'] * 100 <= 35:
            confluence_signals += 1
        if patterns and (patterns.get('hammer') or patterns.get('bullish_engulfing') or patterns.get('morning_star')):
            confluence_signals += 1
        if sr_levels and 'At support level' in ' | '.join(reasons):
            confluence_signals += 1
        if volume_regime and volume_regime.get('accumulation'):
            confluence_signals += 1

        # Require at least 2 confluence signals for entry
        if buy_score >= confidence_threshold and confluence_signals >= 2:
            signal = 'BUY'
            confidence = min(buy_score, 1.0)
            reason = f'[{confluence_signals} signals] ' + ' | '.join(reasons)
        else:
            signal = 'HOLD'
            confidence = buy_score
            if confluence_signals < 2:
                reason = f'Insufficient confluence ({confluence_signals}/2) | ' + ' | '.join(reasons) if reasons else 'Weak signals'
            else:
                reason = 'No strong signal | ' + ' | '.join(reasons) if reasons else 'Weak signals'

        return signal, confidence, reason

    def should_close_position(
        self,
        symbol: str,
        position_side: str,
        entry_price: float,
        current_price: float,
        df: pd.DataFrame
    ) -> Tuple[bool, str]:
        """
        Determine if a position should be closed.

        Args:
            symbol: Trading pair
            position_side: 'long' or 'short'
            entry_price: Position entry price
            current_price: Current market price
            df: DataFrame with OHLCV data

        Returns:
            Tuple of (should_close, reason)
        """
        # Add indicators
        df = self.indicators.add_all_indicators(df)

        # Get current trend
        trend_direction = self.indicators.detect_trend_direction(df)
        features = self.indicators.get_signal_features(df)

        # Get ML prediction
        ml_prediction, ml_confidence = self.trend_detector.predict_trend(features)

        # Check for trend reversal - less aggressive closing
        if position_side == 'long':
            # Only close on STRONG downtrend, not just any downtrend
            if trend_direction == 'down':
                trend_strength_val = self.indicators.calculate_trend_strength(df)
                if trend_strength_val > 0.6:  # Strong downtrend only
                    return True, "Strong downtrend"

            # Check if RSI extremely overbought (raised threshold)
            if 'rsi' in features and features['rsi'] * 100 > 80:  # Raised from 75
                return True, "RSI extremely overbought"

        elif position_side == 'short':
            # Close short if strong bullish signal
            if ml_prediction == 1 and ml_confidence >= Config.TREND_THRESHOLD:
                return True, f"ML reversal signal (confidence: {ml_confidence:.1%})"

            if trend_direction == 'up':
                return True, "Trend reversal to uptrend"

            # Check if RSI oversold
            if 'rsi' in features and features['rsi'] * 100 < 25:
                return True, "RSI extremely oversold"

        # Check profit target (aligned with take profit ratio)
        # With 1.5% stop loss and 2:1 ratio = 3% take profit
        pnl_pct = (current_price - entry_price) / entry_price
        take_profit_pct = Config.STOP_LOSS_PERCENTAGE * Config.TAKE_PROFIT_RATIO

        if position_side == 'long' and pnl_pct >= take_profit_pct:
            return True, f"Profit target reached ({take_profit_pct*100:.1f}%)"
        elif position_side == 'short' and pnl_pct <= -take_profit_pct:
            return True, f"Profit target reached ({take_profit_pct*100:.1f}%)"

        return False, "Hold position"

    def get_recommended_pairs(self, exchange, max_pairs: int = 5) -> list:
        """
        Get recommended trading pairs based on market conditions.

        Args:
            exchange: Exchange instance
            max_pairs: Maximum number of pairs to return

        Returns:
            List of recommended trading pairs
        """
        # For now, return configured pairs
        # In future, could analyze volatility and volume to select best pairs
        return Config.TRADING_PAIRS[:max_pairs]
