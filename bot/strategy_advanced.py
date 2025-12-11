"""
Advanced trading strategy with professional-grade techniques.

Key improvements over basic strategy:
1. Multi-Timeframe Analysis (MTF) - Trade with higher timeframe trend
2. Market Regime Detection - Only trend-follow in trending markets
3. Volatility-Adjusted Stops (ATR-based) - Adaptive to market conditions
4. Pullback Entries - Don't chase, wait for retracement
5. Volume Confirmation - Only trade with volume support
6. Correlation Filter - Avoid overexposure to correlated assets
7. Time-Based Filters - Avoid low-liquidity periods
8. Trailing Stops - Let winners run
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Tuple, List
from datetime import datetime
from bot.indicators import TechnicalIndicators
from ml.trend_detector import TrendDetector
from config import Config


class MarketRegime:
    """Detect market regime (trending vs ranging)."""

    TRENDING_UP = 'trending_up'
    TRENDING_DOWN = 'trending_down'
    RANGING = 'ranging'
    HIGH_VOLATILITY = 'high_volatility'

    @staticmethod
    def detect(df: pd.DataFrame) -> Tuple[str, float]:
        """
        Detect current market regime.

        Returns:
            Tuple of (regime, confidence)
        """
        if df.empty or len(df) < 50:
            return MarketRegime.RANGING, 0.0

        latest = df.iloc[-1]

        # ADX for trend strength
        adx = 0
        if 'ADX_14' in df.columns:
            try:
                adx = float(latest['ADX_14'])
                if np.isnan(adx):
                    adx = 0
            except:
                adx = 0

        # Calculate price volatility
        returns = df['close'].pct_change().dropna()
        volatility = returns.std() * np.sqrt(24)  # Annualized hourly vol

        # Determine regime - crypto is inherently volatile, so higher threshold
        if volatility > 0.10:  # >10% daily volatility (more suitable for crypto)
            return MarketRegime.HIGH_VOLATILITY, volatility

        if adx > 25:  # Require stronger trend confirmation to avoid false signals
            # Trend present - require FULL EMA alignment (no partial)
            try:
                ema9 = float(latest.get('ema_9', 0))
                ema21 = float(latest.get('ema_21', 0))
                ema50 = float(latest.get('ema_50', 0))

                # Require full alignment - no partial alignment allowed
                if ema9 > ema21 > ema50:
                    return MarketRegime.TRENDING_UP, adx / 100
                elif ema9 < ema21 < ema50:
                    return MarketRegime.TRENDING_DOWN, adx / 100

                # Partial alignment is NOT sufficient - treat as ranging
            except:
                pass

            return MarketRegime.RANGING, 0.5

        return MarketRegime.RANGING, 1 - (adx / 25)  # Adjusted for new threshold


class AdvancedStrategy:
    """
    Professional-grade trading strategy with multiple filters.
    """

    def __init__(self, logger, trend_detector: TrendDetector, exchange=None, timeframe_analyzer=None):
        """
        Initialize advanced strategy.

        Args:
            logger: Logger instance
            trend_detector: ML trend detector
            exchange: Exchange for fetching higher timeframe data
            timeframe_analyzer: Multi-timeframe analyzer instance
        """
        self.logger = logger
        self.trend_detector = trend_detector
        self.exchange = exchange
        self.indicators = TechnicalIndicators()
        self.timeframe_analyzer = timeframe_analyzer

        # Track correlations
        self.position_symbols: List[str] = []

        # Higher timeframe cache
        self.htf_cache: Dict[str, Tuple[datetime, pd.DataFrame]] = {}
        self.htf_cache_duration = 3600  # 1 hour

        self.logger.info("Advanced Strategy initialized with professional-grade filters")

    def get_higher_timeframe_trend(self, symbol: str, df_1h: pd.DataFrame) -> str:
        """
        Get trend from higher timeframe (4h).

        Multi-timeframe analysis: Only trade in direction of higher TF trend.
        """
        if self.exchange is None:
            # Approximate from 1h data by resampling
            try:
                df_4h = df_1h.resample('4h').agg({
                    'open': 'first',
                    'high': 'max',
                    'low': 'min',
                    'close': 'last',
                    'volume': 'sum'
                }).dropna()

                if len(df_4h) >= 20:
                    df_4h = self.indicators.add_all_indicators(df_4h)
                    direction = self.indicators.detect_trend_direction(df_4h)
                    return direction
            except Exception as e:
                self.logger.debug(f"Could not resample to 4h: {e}")

        return 'unknown'

    def calculate_atr_stop(self, df: pd.DataFrame, multiplier: float = 2.5) -> float:
        """
        Calculate ATR-based stop loss distance.

        Volatility-adjusted stops: Wider in volatile markets, tighter in calm.
        Using 2.5x ATR for more breathing room to avoid whipsaw.
        """
        if 'atr' not in df.columns or df.empty:
            return Config.STOP_LOSS_PERCENTAGE

        try:
            atr = float(df.iloc[-1]['atr'])
            price = float(df.iloc[-1]['close'])

            if np.isnan(atr) or atr == 0 or price == 0:
                return Config.STOP_LOSS_PERCENTAGE

            # ATR-based stop as percentage
            atr_stop_pct = (atr * multiplier) / price

            # Clamp between reasonable bounds (widened min to 2%)
            return max(0.02, min(0.06, atr_stop_pct))  # 2% to 6%
        except:
            return Config.STOP_LOSS_PERCENTAGE

    def detect_pullback(self, df: pd.DataFrame) -> Tuple[bool, float]:
        """
        Detect if price is in a pullback (good entry opportunity).

        Pullback entries: Don't chase breakouts, wait for retracement.

        Returns:
            Tuple of (is_pullback, pullback_depth_pct)
        """
        if df.empty or len(df) < 20:
            return False, 0

        try:
            latest = df.iloc[-1]
            close = float(latest['close'])

            # Check if price pulled back to EMA
            ema21 = float(latest.get('ema_21', close))

            if np.isnan(ema21):
                return False, 0

            # Calculate distance from EMA21
            distance_pct = (close - ema21) / ema21

            # In uptrend, pullback is when price is near or slightly below EMA21
            # -2% to +1% from EMA21 is considered a pullback zone
            is_pullback = -0.02 <= distance_pct <= 0.01

            return is_pullback, distance_pct
        except:
            return False, 0

    def check_volume_confirmation(self, df: pd.DataFrame) -> bool:
        """
        Check if volume confirms the move.

        Volume confirmation: Don't trust moves on low volume.
        """
        if 'volume_ratio' not in df.columns or df.empty:
            return True  # Default to true if no volume data

        try:
            vol_ratio = float(df.iloc[-1]['volume_ratio'])

            if np.isnan(vol_ratio):
                return True

            # Require at least 80% of average volume
            return vol_ratio >= 0.8
        except:
            return True

    def check_rsi_not_extreme(self, df: pd.DataFrame, side: str = 'long') -> bool:
        """
        Check RSI is not in extreme territory (avoid buying tops).

        Don't buy when RSI > 65, don't sell when RSI < 35 (tightened thresholds).
        """
        if 'rsi' not in df.columns or df.empty:
            return True

        try:
            rsi = float(df.iloc[-1]['rsi'])

            if np.isnan(rsi):
                return True

            if side == 'long':
                # Don't go long if RSI approaching overbought (tightened from 70)
                return rsi < 65
            else:
                # Don't go short if RSI approaching oversold (tightened from 30)
                return rsi > 35
        except:
            return True

    def check_not_extended(self, df: pd.DataFrame) -> bool:
        """
        Check price is not too extended from moving averages.

        Don't chase: If price is >5% above EMA21, it's extended.
        """
        if df.empty or 'ema_21' not in df.columns:
            return True

        try:
            close = float(df.iloc[-1]['close'])
            ema21 = float(df.iloc[-1]['ema_21'])

            if np.isnan(ema21) or ema21 == 0:
                return True

            extension = (close - ema21) / ema21

            # Don't buy if price is >8% above EMA21 (crypto moves more than stocks)
            return extension < 0.08
        except:
            return True

    def check_bollinger_position(self, df: pd.DataFrame) -> str:
        """
        Check price position within Bollinger Bands.

        Returns: 'upper', 'middle', 'lower', or 'unknown'
        """
        required_cols = ['BBU_20_2.0', 'BBM_20_2.0', 'BBL_20_2.0']
        if not all(col in df.columns for col in required_cols) or df.empty:
            return 'unknown'

        try:
            close = float(df.iloc[-1]['close'])
            upper = float(df.iloc[-1]['BBU_20_2.0'])
            middle = float(df.iloc[-1]['BBM_20_2.0'])
            lower = float(df.iloc[-1]['BBL_20_2.0'])

            if any(np.isnan(x) for x in [upper, middle, lower]):
                return 'unknown'

            # Calculate position in band (0 = lower, 0.5 = middle, 1 = upper)
            band_width = upper - lower
            if band_width == 0:
                return 'unknown'

            position = (close - lower) / band_width

            if position > 0.8:
                return 'upper'  # Near upper band - overbought
            elif position < 0.2:
                return 'lower'  # Near lower band - oversold
            else:
                return 'middle'
        except:
            return 'unknown'

    def is_correlated_position_open(self, symbol: str, open_positions: Dict) -> bool:
        """
        Check if we already have a correlated position open.

        Correlation filter: Don't overexpose to same sector.
        """
        # Define correlation groups
        correlation_groups = {
            'layer1': ['BTC/USD', 'ETH/USD', 'SOL/USD', 'AVAX/USD', 'ADA/USD', 'DOT/USD'],
            'defi': ['UNI/USD', 'AAVE/USD', 'LINK/USD', 'MKR/USD'],
            'meme': ['DOGE/USD', 'SHIB/USD', 'PEPE/USD', 'WIF/USD', 'BONK/USD'],
        }

        # Find which group this symbol belongs to
        symbol_group = None
        for group, symbols in correlation_groups.items():
            if symbol in symbols:
                symbol_group = group
                break

        if symbol_group is None:
            return False

        # Check if we already have a position in this group
        for open_symbol in open_positions.keys():
            if open_symbol != symbol and open_symbol in correlation_groups.get(symbol_group, []):
                return True

        return False

    def analyze(
        self,
        symbol: str,
        df: pd.DataFrame,
        open_positions: Optional[Dict] = None
    ) -> Dict:
        """
        Advanced analysis with multiple confirmation filters.

        Args:
            symbol: Trading pair
            df: DataFrame with OHLCV data
            open_positions: Currently open positions

        Returns:
            Analysis dictionary
        """
        if open_positions is None:
            open_positions = {}

        if df.empty or len(df) < Config.LOOKBACK_PERIOD:
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': 'Insufficient data',
                'filters_passed': []
            }

        # Add indicators
        df = self.indicators.add_all_indicators(df)

        latest = df.iloc[-1]
        current_price = float(latest['close'])

        # Initialize tracking
        filters_passed = []
        filters_failed = []
        confidence = 0.0

        # ============================================
        # FILTER 1: Market Regime Detection
        # ============================================
        regime, regime_confidence = MarketRegime.detect(df)

        if regime == MarketRegime.HIGH_VOLATILITY:
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': f'Volatility too high - waiting for calm',
                'filters_passed': [],
                'regime': regime
            }

        if regime == MarketRegime.TRENDING_DOWN:
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': f'Market in downtrend - no long entries',
                'filters_passed': [],
                'regime': regime
            }

        # Ranging is allowed but with lower confidence (handled in final signal)
        if regime == MarketRegime.TRENDING_UP:
            filters_passed.append(f'Regime: {regime}')
        else:
            filters_failed.append('Market ranging (not trending up)')

        # ============================================
        # FILTER 2: Multi-Timeframe Confluence (Enhanced)
        # ============================================
        if self.timeframe_analyzer:
            # Use advanced multi-timeframe analysis
            tf_analysis = self.timeframe_analyzer.analyze_confluence(symbol)

            if not tf_analysis['bullish_confluence']:
                filters_failed.append(f"No timeframe confluence: {tf_analysis['trend_summary']}")
                return {
                    'symbol': symbol,
                    'signal': 'HOLD',
                    'confidence': 0.0,
                    'reason': f"Timeframes not aligned: {tf_analysis['trend_summary']}",
                    'filters_passed': filters_passed,
                    'regime': regime
                }

            # Perfect alignment gets bonus confidence
            if tf_analysis['perfect_alignment']:
                filters_passed.append(f"Perfect MTF alignment: {tf_analysis['trend_summary']}")
                confidence += 0.15  # Bonus for perfect alignment
            else:
                filters_passed.append(f"MTF confluence: {tf_analysis['trend_summary']}")
                confidence += 0.05
        else:
            # Fallback to legacy HTF check
            htf_trend = self.get_higher_timeframe_trend(symbol, df)

            if regime == MarketRegime.TRENDING_UP and htf_trend == 'down':
                filters_failed.append('HTF trend is down, 1h trend is up - conflicting')
                return {
                    'symbol': symbol,
                    'signal': 'HOLD',
                    'confidence': 0.0,
                    'reason': 'Timeframe conflict: 4h downtrend vs 1h uptrend',
                    'filters_passed': filters_passed,
                    'regime': regime
                }

            # Require confirmed HTF uptrend - reject 'unknown' to avoid false entries
            if htf_trend == 'up':
                filters_passed.append(f'HTF Trend: {htf_trend}')
            elif htf_trend == 'unknown':
                filters_failed.append('HTF Trend: unknown (need confirmation)')
                return {
                    'symbol': symbol,
                    'signal': 'HOLD',
                    'confidence': 0.0,
                    'reason': 'HTF trend unknown - waiting for 4h trend confirmation',
                    'filters_passed': filters_passed,
                    'regime': regime
                }

        # ============================================
        # FILTER 3: Correlation Check
        # ============================================
        if self.is_correlated_position_open(symbol, open_positions):
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': 'Already have correlated position open',
                'filters_passed': filters_passed,
                'regime': regime
            }
        filters_passed.append('No correlated positions')

        # ============================================
        # FILTER 4: RSI Not Extreme
        # ============================================
        if not self.check_rsi_not_extreme(df, 'long'):
            filters_failed.append('RSI overbought (>70)')
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': 'RSI overbought - too late to enter',
                'filters_passed': filters_passed,
                'regime': regime
            }
        filters_passed.append('RSI not extreme')

        # ============================================
        # FILTER 5: Not Extended from MA
        # ============================================
        if not self.check_not_extended(df):
            filters_failed.append('Price extended >5% from EMA21')
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': 'Price too extended - wait for pullback',
                'filters_passed': filters_passed,
                'regime': regime
            }
        filters_passed.append('Not extended')

        # ============================================
        # FILTER 6: Volume Confirmation
        # ============================================
        if not self.check_volume_confirmation(df):
            filters_failed.append('Low volume')
            # Don't reject, but lower confidence
            confidence -= 0.1

        if self.check_volume_confirmation(df):
            filters_passed.append('Volume confirmed')

        # ============================================
        # FILTER 7: Pullback Detection (Bonus)
        # ============================================
        is_pullback, pullback_depth = self.detect_pullback(df)
        if is_pullback:
            filters_passed.append(f'Pullback entry ({pullback_depth*100:.1f}%)')
            confidence += 0.15  # Bonus for pullback entry

        # ============================================
        # FILTER 8: Bollinger Band Position
        # ============================================
        bb_position = self.check_bollinger_position(df)
        if bb_position == 'upper':
            # Near upper band - not ideal for longs
            confidence -= 0.1
        elif bb_position == 'lower':
            # Near lower band - good for longs in uptrend
            filters_passed.append('Near BB lower band')
            confidence += 0.1

        # ============================================
        # ML Signal
        # ============================================
        features = self.indicators.get_signal_features(df)
        ml_prediction, ml_confidence = self.trend_detector.predict_trend(features)

        if ml_prediction == 1 and ml_confidence >= 0.5:
            confidence += ml_confidence * 0.3
            filters_passed.append(f'ML bullish ({ml_confidence:.0%})')
        elif ml_prediction == -1 and ml_confidence >= 0.7:
            # Only penalize for high-confidence bearish predictions
            confidence -= 0.15
            filters_failed.append(f'ML bearish ({ml_confidence:.0%})')
        else:
            # ML neutral or low confidence - slight positive
            confidence += 0.05
            filters_passed.append(f'ML neutral')

        # ============================================
        # Calculate Final Signal
        # ============================================

        # Calculate base confidence based on regime
        base_confidence = 0.3  # Start with base
        min_filters_required = 5  # Increased from 4 to require more confirmations

        if regime == MarketRegime.TRENDING_UP:
            base_confidence = 0.5 + regime_confidence * 0.2
            min_filters_required = 5  # Still require 5 even in uptrend
        elif regime == MarketRegime.RANGING:
            # Don't trade in ranging markets - this was causing most losses
            return {
                'symbol': symbol,
                'signal': 'HOLD',
                'confidence': 0.0,
                'reason': 'Market is ranging - waiting for trend',
                'filters_passed': filters_passed,
                'filters_failed': filters_failed,
                'regime': regime,
                'current_price': current_price
            }

        final_confidence = base_confidence + confidence

        # Check if we have enough filters and confidence
        if len(filters_passed) >= min_filters_required and final_confidence >= Config.TREND_THRESHOLD:
            # Calculate ATR-based stop
            atr_stop = self.calculate_atr_stop(df)

            return {
                'symbol': symbol,
                'signal': 'BUY',
                'confidence': min(final_confidence, 1.0),
                'reason': ' | '.join(filters_passed[:5]),
                'filters_passed': filters_passed,
                'filters_failed': filters_failed,
                'regime': regime,
                'current_price': current_price,
                'suggested_stop_pct': atr_stop,
                'ml_confidence': ml_confidence,
                'is_pullback': is_pullback
            }

        # Default: HOLD
        return {
            'symbol': symbol,
            'signal': 'HOLD',
            'confidence': confidence,
            'reason': f'Not enough confirmations ({len(filters_passed)}/{min_filters_required} filters) or confidence {final_confidence:.2f} < {Config.TREND_THRESHOLD}',
            'filters_passed': filters_passed,
            'filters_failed': filters_failed,
            'regime': regime,
            'current_price': current_price
        }

    def should_close_position(
        self,
        symbol: str,
        position_side: str,
        entry_price: float,
        current_price: float,
        df: pd.DataFrame,
        highest_price: float = None,
        bars_held: int = 0
    ) -> Tuple[bool, str, Optional[float]]:
        """
        Determine if position should be closed.

        Returns:
            Tuple of (should_close, reason, new_trailing_stop)
        """
        if df.empty:
            return False, "Hold", None

        df = self.indicators.add_all_indicators(df)

        # Current P&L
        pnl_pct = (current_price - entry_price) / entry_price

        # ============================================
        # Trailing Stop Logic
        # ============================================
        if highest_price is None:
            highest_price = current_price

        # Update trailing stop if in profit
        trailing_stop = None
        if pnl_pct > 0.02:  # In profit by 2%+
            # Trail stop at 1.5 ATR below highest price
            atr_stop_pct = self.calculate_atr_stop(df, multiplier=1.5)
            trailing_stop = highest_price * (1 - atr_stop_pct)

            if current_price < trailing_stop:
                return True, f"Trailing stop hit (locked in {pnl_pct*100:.1f}% profit)", None

        # ============================================
        # Regime Change Exit (with minimum hold time)
        # ============================================
        regime, _ = MarketRegime.detect(df)

        # Only consider regime exits after holding for at least 6 bars (6 hours on 1h)
        # This prevents whipsaw from quick regime flips
        if regime == MarketRegime.TRENDING_DOWN:
            # Exit on confirmed downtrend regardless of hold time
            if pnl_pct > 0.005:  # Small profit, exit
                return True, f"Downtrend detected - taking profit", None
            elif pnl_pct < -0.02:  # Significant loss, exit
                return True, f"Downtrend detected - cutting loss", None
            # Otherwise hold and let stop loss manage risk

        # ============================================
        # RSI Extreme Exit
        # ============================================
        try:
            rsi = float(df.iloc[-1]['rsi'])
            if not np.isnan(rsi) and rsi > 80:
                return True, "RSI extremely overbought (>80)", None
        except:
            pass

        # ============================================
        # Bearish Divergence Check
        # ============================================
        # Price making higher high but RSI making lower high
        try:
            if len(df) >= 10:
                recent_prices = df['close'].tail(10)
                recent_rsi = df['rsi'].tail(10)

                price_higher = float(recent_prices.iloc[-1]) > float(recent_prices.iloc[-5])
                rsi_lower = float(recent_rsi.iloc[-1]) < float(recent_rsi.iloc[-5])

                if price_higher and rsi_lower and pnl_pct > 0.01:
                    return True, "Bearish divergence detected", None
        except:
            pass

        return False, "Hold", trailing_stop

    def calculate_position_size(
        self,
        account_balance: float,
        entry_price: float,
        stop_loss_pct: float
    ) -> float:
        """
        Calculate position size using volatility-adjusted stops.
        """
        max_risk = account_balance * Config.MAX_RISK_PER_TRADE
        risk_per_unit = entry_price * stop_loss_pct

        if risk_per_unit == 0:
            return 0

        position_size = max_risk / risk_per_unit

        # Apply max position constraint
        max_value = account_balance * Config.MAX_POSITION_SIZE
        max_size = max_value / entry_price

        return min(position_size, max_size)
