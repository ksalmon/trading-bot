"""
Technical indicators for trading strategy.
Uses pandas_ta and custom calculations.
"""

import pandas as pd
import numpy as np
from typing import Dict
import pandas_ta as ta


class TechnicalIndicators:
    """Calculate technical indicators for trading signals."""

    @staticmethod
    def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """
        Add all technical indicators to dataframe.

        Args:
            df: DataFrame with OHLCV data

        Returns:
            DataFrame with added indicators
        """
        if df.empty:
            return df

        df = df.copy()

        # Trend Indicators
        df = TechnicalIndicators.add_moving_averages(df)
        df = TechnicalIndicators.add_macd(df)
        df = TechnicalIndicators.add_adx(df)

        # Momentum Indicators
        df = TechnicalIndicators.add_rsi(df)
        df = TechnicalIndicators.add_stochastic(df)

        # Volatility Indicators
        df = TechnicalIndicators.add_bollinger_bands(df)
        df = TechnicalIndicators.add_atr(df)

        # Volume Indicators
        df = TechnicalIndicators.add_volume_indicators(df)

        return df

    @staticmethod
    def add_moving_averages(df: pd.DataFrame) -> pd.DataFrame:
        """Add moving averages."""
        df['ema_9'] = ta.ema(df['close'], length=9)
        df['ema_21'] = ta.ema(df['close'], length=21)
        df['ema_50'] = ta.ema(df['close'], length=50)
        df['ema_200'] = ta.ema(df['close'], length=200)
        df['sma_20'] = ta.sma(df['close'], length=20)
        df['sma_50'] = ta.sma(df['close'], length=50)
        return df

    @staticmethod
    def add_macd(df: pd.DataFrame) -> pd.DataFrame:
        """Add MACD indicator."""
        macd = ta.macd(df['close'])
        if macd is not None:
            df = pd.concat([df, macd], axis=1)
        return df

    @staticmethod
    def add_rsi(df: pd.DataFrame) -> pd.DataFrame:
        """Add RSI indicator."""
        df['rsi'] = ta.rsi(df['close'], length=14)
        return df

    @staticmethod
    def add_adx(df: pd.DataFrame) -> pd.DataFrame:
        """Add ADX (Average Directional Index) for trend strength."""
        adx = ta.adx(df['high'], df['low'], df['close'], length=14)
        if adx is not None:
            df = pd.concat([df, adx], axis=1)
        return df

    @staticmethod
    def add_stochastic(df: pd.DataFrame) -> pd.DataFrame:
        """Add Stochastic Oscillator."""
        stoch = ta.stoch(df['high'], df['low'], df['close'])
        if stoch is not None:
            df = pd.concat([df, stoch], axis=1)
        return df

    @staticmethod
    def add_bollinger_bands(df: pd.DataFrame) -> pd.DataFrame:
        """Add Bollinger Bands."""
        bbands = ta.bbands(df['close'], length=20, std=2)
        if bbands is not None:
            df = pd.concat([df, bbands], axis=1)
        return df

    @staticmethod
    def add_atr(df: pd.DataFrame) -> pd.DataFrame:
        """Add Average True Range (volatility)."""
        df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)
        return df

    @staticmethod
    def add_volume_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """Add volume-based indicators."""
        df['volume_sma'] = ta.sma(df['volume'], length=20)
        df['volume_ratio'] = df['volume'] / df['volume_sma']

        # On-Balance Volume
        df['obv'] = ta.obv(df['close'], df['volume'])

        return df

    @staticmethod
    def calculate_trend_strength(df: pd.DataFrame) -> float:
        """
        Calculate overall trend strength (0-1).

        Args:
            df: DataFrame with indicators

        Returns:
            Trend strength score
        """
        if df.empty or len(df) < 2:
            return 0.5

        latest = df.iloc[-1]
        scores = []

        # ADX score (trend strength)
        if 'ADX_14' in df.columns:
            try:
                adx = float(latest['ADX_14'])
                if not np.isnan(adx):
                    adx_score = min(adx / 50, 1.0)  # Normalize to 0-1
                    scores.append(adx_score)
            except (ValueError, TypeError):
                pass

        # EMA alignment score
        if all(col in df.columns for col in ['ema_9', 'ema_21', 'ema_50']):
            try:
                ema9 = float(latest['ema_9'])
                ema21 = float(latest['ema_21'])
                ema50 = float(latest['ema_50'])
                if not any(np.isnan([ema9, ema21, ema50])):
                    if ema9 > ema21 > ema50:
                        scores.append(1.0)  # Strong uptrend
                    elif ema9 < ema21 < ema50:
                        scores.append(0.0)  # Strong downtrend
                    else:
                        scores.append(0.5)  # Mixed
            except (ValueError, TypeError):
                pass

        # MACD score
        if 'MACD_12_26_9' in df.columns and 'MACDs_12_26_9' in df.columns:
            try:
                macd_val = float(latest['MACD_12_26_9'])
                macd_signal = float(latest['MACDs_12_26_9'])
                if not np.isnan(macd_val) and not np.isnan(macd_signal):
                    if macd_val > macd_signal:
                        scores.append(0.75)  # Bullish
                    else:
                        scores.append(0.25)  # Bearish
            except (ValueError, TypeError):
                pass

        # Volume confirmation
        if 'volume_ratio' in df.columns:
            try:
                vol_ratio = float(latest['volume_ratio'])
                if not np.isnan(vol_ratio):
                    if vol_ratio > 1.2:
                        scores.append(0.8)  # High volume supports trend
                    else:
                        scores.append(0.5)
            except (ValueError, TypeError):
                pass

        return np.mean(scores) if scores else 0.5

    @staticmethod
    def detect_trend_direction(df: pd.DataFrame) -> str:
        """
        Detect current trend direction.

        Args:
            df: DataFrame with indicators

        Returns:
            'up', 'down', or 'sideways'
        """
        if df.empty or len(df) < 50:
            return 'sideways'

        latest = df.iloc[-1]

        # Check EMA alignment
        uptrend_signals = 0
        downtrend_signals = 0

        if 'ema_9' in df.columns and 'ema_21' in df.columns:
            try:
                ema9 = float(latest['ema_9'])
                ema21 = float(latest['ema_21'])
                if not np.isnan(ema9) and not np.isnan(ema21):
                    if ema9 > ema21:
                        uptrend_signals += 1
                    else:
                        downtrend_signals += 1
            except (ValueError, TypeError):
                pass

        if 'ema_21' in df.columns and 'ema_50' in df.columns:
            try:
                ema21 = float(latest['ema_21'])
                ema50 = float(latest['ema_50'])
                if not np.isnan(ema21) and not np.isnan(ema50):
                    if ema21 > ema50:
                        uptrend_signals += 1
                    else:
                        downtrend_signals += 1
            except (ValueError, TypeError):
                pass

        # Check MACD
        if 'MACD_12_26_9' in df.columns and 'MACDs_12_26_9' in df.columns:
            try:
                macd_val = float(latest['MACD_12_26_9'])
                macd_signal = float(latest['MACDs_12_26_9'])
                if not np.isnan(macd_val) and not np.isnan(macd_signal):
                    if macd_val > macd_signal:
                        uptrend_signals += 1
                    else:
                        downtrend_signals += 1
            except (ValueError, TypeError):
                pass

        # Check ADX for trend strength
        if 'ADX_14' in df.columns:
            try:
                adx = float(latest['ADX_14'])
                if not np.isnan(adx) and adx < 20:
                    return 'sideways'  # Weak trend
            except (ValueError, TypeError):
                pass

        # Determine direction
        if uptrend_signals > downtrend_signals:
            return 'up'
        elif downtrend_signals > uptrend_signals:
            return 'down'
        else:
            return 'sideways'

    @staticmethod
    def detect_candlestick_patterns(df: pd.DataFrame) -> Dict[str, bool]:
        """
        Detect bullish candlestick patterns.

        Returns:
            Dictionary of pattern names and whether they're present
        """
        if len(df) < 3:
            return {}

        latest = df.iloc[-1]
        prev = df.iloc[-2]
        prev2 = df.iloc[-3]

        patterns = {}

        # Calculate candle components
        body = abs(latest['close'] - latest['open'])
        lower_wick = min(latest['open'], latest['close']) - latest['low']
        upper_wick = latest['high'] - max(latest['open'], latest['close'])
        total_range = latest['high'] - latest['low']

        # Hammer (bullish reversal)
        if total_range > 0:
            patterns['hammer'] = (
                lower_wick > 2 * body and
                upper_wick < body * 0.5 and
                body > 0
            )

        # Bullish Engulfing
        patterns['bullish_engulfing'] = (
            prev['close'] < prev['open'] and  # Prev candle red
            latest['close'] > latest['open'] and  # Current candle green
            latest['open'] <= prev['close'] and
            latest['close'] >= prev['open'] and
            latest['close'] > latest['open']
        )

        # Morning Star (3-candle pattern)
        if len(df) >= 3:
            body1 = abs(prev2['close'] - prev2['open'])
            body2 = abs(prev['close'] - prev['open'])
            body3 = abs(latest['close'] - latest['open'])

            patterns['morning_star'] = (
                prev2['close'] < prev2['open'] and  # First candle red
                body2 < body1 * 0.3 and  # Second candle small
                latest['close'] > latest['open'] and  # Third candle green
                latest['close'] > (prev2['open'] + prev2['close']) / 2  # Close above midpoint
            )

        # Doji (indecision)
        if total_range > 0:
            patterns['doji'] = body < total_range * 0.1

        # Pin Bar (rejection)
        if total_range > 0:
            patterns['pin_bar'] = (
                lower_wick > total_range * 0.6 or
                upper_wick > total_range * 0.6
            )

        return patterns

    @staticmethod
    def find_support_resistance(df: pd.DataFrame, lookback: int = 50) -> Dict[str, list]:
        """
        Find support and resistance levels.

        Args:
            df: DataFrame with OHLCV data
            lookback: Number of candles to analyze

        Returns:
            Dictionary with support and resistance levels
        """
        if len(df) < lookback:
            lookback = len(df)

        recent_df = df.tail(lookback)

        # Find swing lows (support) and swing highs (resistance)
        support_levels = []
        resistance_levels = []

        for i in range(2, len(recent_df) - 2):
            # Support: price lower than surrounding candles
            if (recent_df.iloc[i]['low'] < recent_df.iloc[i-1]['low'] and
                recent_df.iloc[i]['low'] < recent_df.iloc[i-2]['low'] and
                recent_df.iloc[i]['low'] < recent_df.iloc[i+1]['low'] and
                recent_df.iloc[i]['low'] < recent_df.iloc[i+2]['low']):
                support_levels.append(recent_df.iloc[i]['low'])

            # Resistance: price higher than surrounding candles
            if (recent_df.iloc[i]['high'] > recent_df.iloc[i-1]['high'] and
                recent_df.iloc[i]['high'] > recent_df.iloc[i-2]['high'] and
                recent_df.iloc[i]['high'] > recent_df.iloc[i+1]['high'] and
                recent_df.iloc[i]['high'] > recent_df.iloc[i+2]['high']):
                resistance_levels.append(recent_df.iloc[i]['high'])

        # Cluster nearby levels
        def cluster_levels(levels, threshold=0.005):
            if not levels:
                return []
            levels = sorted(levels)
            clusters = []
            current_cluster = [levels[0]]

            for level in levels[1:]:
                if abs(level - current_cluster[-1]) / current_cluster[-1] < threshold:
                    current_cluster.append(level)
                else:
                    clusters.append(sum(current_cluster) / len(current_cluster))
                    current_cluster = [level]
            clusters.append(sum(current_cluster) / len(current_cluster))
            return clusters

        return {
            'support': cluster_levels(support_levels)[-3:],  # Last 3 support levels
            'resistance': cluster_levels(resistance_levels)[-3:]  # Last 3 resistance levels
        }

    @staticmethod
    def price_near_level(price: float, levels: list, threshold: float = 0.01) -> bool:
        """Check if price is near a support/resistance level."""
        for level in levels:
            if abs(price - level) / level < threshold:
                return True
        return False

    @staticmethod
    def detect_volume_regime(df: pd.DataFrame) -> Dict[str, any]:
        """
        Detect volume characteristics and accumulation/distribution.

        Returns:
            Dictionary with volume regime info
        """
        if len(df) < 20:
            return {'regime': 'normal', 'accumulation': False}

        latest = df.iloc[-1]
        recent = df.tail(20)

        # Calculate volume metrics
        avg_volume = recent['volume'].mean()
        current_volume = latest['volume']
        volume_spike = current_volume > avg_volume * 1.5

        # Detect accumulation (rising volume on up days)
        up_days = recent[recent['close'] > recent['open']]
        down_days = recent[recent['close'] < recent['open']]

        accumulation = False
        if len(up_days) > 0 and len(down_days) > 0:
            avg_up_volume = up_days['volume'].mean()
            avg_down_volume = down_days['volume'].mean()
            accumulation = avg_up_volume > avg_down_volume * 1.2

        return {
            'regime': 'high' if volume_spike else 'normal',
            'accumulation': accumulation,
            'volume_ratio': current_volume / avg_volume if avg_volume > 0 else 1.0
        }

    @staticmethod
    def detect_volatility_regime(df: pd.DataFrame) -> Dict[str, any]:
        """
        Detect volatility regime (low, normal, high).

        Returns:
            Dictionary with volatility info
        """
        if len(df) < 20:
            return {'regime': 'normal', 'atr_percentile': 0.5}

        latest = df.iloc[-1]
        recent = df.tail(100) if len(df) >= 100 else df

        # Use ATR as volatility measure
        if 'atr' not in df.columns:
            return {'regime': 'normal', 'atr_percentile': 0.5}

        try:
            current_atr = float(latest['atr'])
            if pd.isna(current_atr):
                return {'regime': 'normal', 'atr_percentile': 0.5}

            # Calculate ATR percentile
            atr_values = recent['atr'].dropna()
            if len(atr_values) == 0:
                return {'regime': 'normal', 'atr_percentile': 0.5}

            percentile = (atr_values < current_atr).sum() / len(atr_values)

            # Classify regime
            if percentile < 0.3:
                regime = 'low'
            elif percentile > 0.7:
                regime = 'high'
            else:
                regime = 'normal'

            return {
                'regime': regime,
                'atr_percentile': percentile
            }
        except (ValueError, TypeError):
            return {'regime': 'normal', 'atr_percentile': 0.5}

    @staticmethod
    def get_signal_features(df: pd.DataFrame) -> Dict[str, float]:
        """
        Extract features for ML model.

        Args:
            df: DataFrame with indicators

        Returns:
            Dictionary of features
        """
        if df.empty or len(df) < 50:
            return {}

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        features = {}

        # Price features
        features['price_change_1h'] = (latest['close'] - prev['close']) / prev['close']
        features['price_change_24h'] = (latest['close'] - df.iloc[-24]['close']) / df.iloc[-24]['close'] if len(df) >= 24 else 0

        # Trend features
        if 'ema_9' in df.columns:
            features['price_to_ema9'] = (latest['close'] - latest['ema_9']) / latest['ema_9']
        if 'ema_21' in df.columns:
            features['price_to_ema21'] = (latest['close'] - latest['ema_21']) / latest['ema_21']
        if 'ema_50' in df.columns:
            features['price_to_ema50'] = (latest['close'] - latest['ema_50']) / latest['ema_50']

        # Momentum features
        if 'rsi' in df.columns:
            try:
                rsi = float(latest['rsi'])
                if not np.isnan(rsi):
                    features['rsi'] = rsi / 100  # Normalize
                    features['rsi_oversold'] = 1.0 if rsi < 30 else 0.0
                    features['rsi_overbought'] = 1.0 if rsi > 70 else 0.0
            except (ValueError, TypeError):
                pass

        # MACD features
        if 'MACD_12_26_9' in df.columns:
            try:
                macd = float(latest['MACD_12_26_9'])
                macd_signal = float(latest['MACDs_12_26_9'])
                if not np.isnan(macd) and not np.isnan(macd_signal):
                    features['macd_signal'] = 1.0 if macd > macd_signal else 0.0
                    if 'MACDh_12_26_9' in df.columns:
                        macd_hist = float(latest['MACDh_12_26_9'])
                        features['macd_histogram'] = macd_hist if not np.isnan(macd_hist) else 0.0
            except (ValueError, TypeError):
                pass

        # Trend strength
        if 'ADX_14' in df.columns:
            try:
                adx = float(latest['ADX_14'])
                if not np.isnan(adx):
                    features['adx'] = adx / 100
            except (ValueError, TypeError):
                pass

        # Volatility
        if 'atr' in df.columns:
            try:
                atr = float(latest['atr'])
                close = float(latest['close'])
                if not np.isnan(atr) and not np.isnan(close):
                    features['atr_pct'] = atr / close
            except (ValueError, TypeError):
                pass

        # Volume
        if 'volume_ratio' in df.columns:
            try:
                vol_ratio = float(latest['volume_ratio'])
                if not np.isnan(vol_ratio):
                    features['volume_ratio'] = vol_ratio
            except (ValueError, TypeError):
                pass

        return features
