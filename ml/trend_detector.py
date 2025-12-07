"""
ML-based trend detection using ensemble methods.
Combines multiple indicators and ML models for robust trend prediction.
"""

import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
import pickle
from pathlib import Path
from datetime import datetime
from config import Config


class TrendDetector:
    """ML-based trend detector using ensemble methods."""

    def __init__(self, logger):
        """
        Initialize trend detector.

        Args:
            logger: Logger instance
        """
        self.logger = logger
        self.scaler = StandardScaler()
        self.rf_model = RandomForestClassifier(
            n_estimators=50,  # Reduced from 100
            max_depth=5,      # Reduced from 10 to prevent overfitting
            min_samples_split=50,  # Increased from 20
            min_samples_leaf=20,   # Added to prevent overfitting
            max_features='sqrt',   # Limit features per split
            class_weight='balanced',  # Handle class imbalance
            random_state=42
        )
        self.gb_model = GradientBoostingClassifier(
            n_estimators=50,  # Reduced from 100
            max_depth=3,      # Reduced from 5
            learning_rate=0.05,  # Reduced from 0.1 for better generalization
            min_samples_split=50,  # Increased
            min_samples_leaf=20,   # Added
            subsample=0.8,    # Use 80% of samples per tree
            random_state=42
        )
        self.is_trained = False
        self.feature_names = []

    def prepare_training_data(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepare training data from historical OHLCV data.

        Args:
            df: DataFrame with OHLCV data and indicators

        Returns:
            Tuple of (features, labels)
        """
        if df.empty or len(df) < 100:
            return np.array([]), np.array([])

        # Create labels: 1 for uptrend, 0 for sideways, -1 for downtrend
        # Look ahead 5 periods to determine if it was a good buy signal
        df = df.copy()
        future_returns = df['close'].pct_change(periods=5).shift(-5)

        # Define thresholds for trend classification
        # Aligned with actual stop loss (1.5%) and take profit (3%)
        buy_threshold = 0.015  # 1.5% gain (more conservative)
        sell_threshold = -0.01  # 1% loss (more conservative)

        labels = []
        for ret in future_returns:
            if pd.isna(ret):
                labels.append(0)
            elif ret > buy_threshold:
                labels.append(1)  # Strong uptrend - BUY
            elif ret < sell_threshold:
                labels.append(-1)  # Strong downtrend - SELL
            else:
                labels.append(0)  # Sideways - HOLD

        df['label'] = labels

        # Remove rows without labels and NaN values
        df = df[:-5]  # Remove last 5 rows (no future data)
        df = df.dropna()

        if df.empty:
            return np.array([]), np.array([])

        # Extract features
        feature_columns = [
            'rsi', 'MACD_12_26_9', 'MACDs_12_26_9', 'MACDh_12_26_9',
            'ADX_14', 'DMP_14', 'DMN_14',
            'BBL_20_2.0', 'BBM_20_2.0', 'BBU_20_2.0', 'BBB_20_2.0', 'BBP_20_2.0',
            'atr', 'volume_ratio'
        ]

        # Add EMA features
        ema_cols = ['ema_9', 'ema_21', 'ema_50']
        for ema in ema_cols:
            if ema in df.columns:
                df[f'{ema}_dist'] = (df['close'] - df[ema]) / df[ema]
                feature_columns.append(f'{ema}_dist')

        # Filter features that exist
        available_features = [col for col in feature_columns if col in df.columns]
        self.feature_names = available_features

        if not available_features:
            return np.array([]), np.array([])

        X = df[available_features].values
        y = df['label'].values

        return X, y

    def train(self, historical_data: Dict[str, pd.DataFrame]):
        """
        Train the ML models on historical data.

        Args:
            historical_data: Dictionary of {symbol: DataFrame with indicators}
        """
        self.logger.info("Training ML trend detector...")

        all_X = []
        all_y = []

        # Combine data from all symbols
        for symbol, df in historical_data.items():
            X, y = self.prepare_training_data(df)
            if len(X) > 0:
                all_X.append(X)
                all_y.append(y)

        if not all_X:
            self.logger.warning("No training data available")
            return

        X = np.vstack(all_X)
        y = np.hstack(all_y)

        # Log label distribution
        unique, counts = np.unique(y, return_counts=True)
        label_dist = dict(zip(unique, counts))
        self.logger.info(f"Label distribution: {label_dist}")

        # Remove HOLD labels for training (focus on clear trends)
        trend_mask = y != 0
        X_trend = X[trend_mask]
        y_trend = y[trend_mask]

        # Log filtered label distribution
        unique_trend, counts_trend = np.unique(y_trend, return_counts=True)
        trend_dist = dict(zip(unique_trend, counts_trend))
        self.logger.info(f"Training on: {trend_dist}")

        if len(X_trend) < 50:
            self.logger.warning("Insufficient training data")
            return

        # Scale features
        X_scaled = self.scaler.fit_transform(X_trend)

        # Train ensemble models
        self.rf_model.fit(X_scaled, y_trend)
        self.gb_model.fit(X_scaled, y_trend)

        self.is_trained = True

        # Calculate accuracy
        rf_acc = self.rf_model.score(X_scaled, y_trend)
        gb_acc = self.gb_model.score(X_scaled, y_trend)

        self.logger.info(f"Models trained - RF accuracy: {rf_acc:.2%}, GB accuracy: {gb_acc:.2%}")

        # Save models
        self.save_models()

    def predict_trend(self, features: Dict[str, float]) -> Tuple[int, float]:
        """
        Predict trend direction and confidence.

        Args:
            features: Dictionary of feature values

        Returns:
            Tuple of (prediction, confidence)
            prediction: 1 for buy, -1 for sell, 0 for hold
            confidence: 0-1 confidence score
        """
        if not self.is_trained:
            # self.logger.warning("Model not trained, using rule-based fallback")
            return self._rule_based_prediction(features)

        # Prepare features in correct order
        feature_vector = []
        for fname in self.feature_names:
            # Map feature names to available features
            value = features.get(fname, 0.0)
            if pd.isna(value):
                value = 0.0
            feature_vector.append(value)

        if not feature_vector:
            return 0, 0.0

        X = np.array(feature_vector).reshape(1, -1)
        X_scaled = self.scaler.transform(X)

        # Get predictions from both models
        rf_pred = self.rf_model.predict(X_scaled)[0]
        gb_pred = self.gb_model.predict(X_scaled)[0]

        # Get prediction probabilities
        rf_proba = self.rf_model.predict_proba(X_scaled)[0]
        gb_proba = self.gb_model.predict_proba(X_scaled)[0]

        # Get class labels (model was trained on -1 and 1)
        rf_classes = self.rf_model.classes_
        gb_classes = self.gb_model.classes_

        # Ensemble prediction (voting)
        if rf_pred == gb_pred:
            prediction = rf_pred
            # Average confidence from both models
            # Find the index for the predicted class
            rf_idx = np.where(rf_classes == prediction)[0][0]
            gb_idx = np.where(gb_classes == prediction)[0][0]
            confidence = (rf_proba[rf_idx] + gb_proba[gb_idx]) / 2
        else:
            # Models disagree - use the one with higher confidence
            rf_idx = np.where(rf_classes == rf_pred)[0][0]
            gb_idx = np.where(gb_classes == gb_pred)[0][0]
            rf_conf = rf_proba[rf_idx]
            gb_conf = gb_proba[gb_idx]

            if rf_conf > gb_conf:
                prediction = rf_pred
                confidence = rf_conf * 0.8  # Reduce confidence due to disagreement
            else:
                prediction = gb_pred
                confidence = gb_conf * 0.8

        return int(prediction), float(confidence)

    def _rule_based_prediction(self, features: Dict[str, float]) -> Tuple[int, float]:
        """
        Fallback rule-based prediction when ML model isn't trained.

        Args:
            features: Dictionary of features

        Returns:
            Tuple of (prediction, confidence)
        """
        buy_signals = 0
        sell_signals = 0
        total_signals = 0

        # RSI signals
        if 'rsi' in features:
            rsi = features['rsi'] * 100
            if rsi < 30:
                buy_signals += 2
                total_signals += 2
            elif rsi > 70:
                sell_signals += 2
                total_signals += 2
            else:
                total_signals += 2

        # MACD signal
        if 'macd_signal' in features:
            if features['macd_signal'] > 0:
                buy_signals += 1
            else:
                sell_signals += 1
            total_signals += 1

        # EMA trend
        if 'price_to_ema9' in features and 'price_to_ema21' in features:
            if features['price_to_ema9'] > 0 and features['price_to_ema21'] > 0:
                buy_signals += 2
            elif features['price_to_ema9'] < 0 and features['price_to_ema21'] < 0:
                sell_signals += 2
            total_signals += 2

        # ADX (trend strength)
        if 'adx' in features:
            adx_strength = features['adx']
            if adx_strength < 0.2:  # Weak trend
                return 0, 0.3

        # Calculate prediction
        if total_signals == 0:
            return 0, 0.0

        buy_ratio = buy_signals / total_signals
        sell_ratio = sell_signals / total_signals

        if buy_ratio > 0.6:
            return 1, buy_ratio
        elif sell_ratio > 0.6:
            return -1, sell_ratio
        else:
            return 0, 0.5

    def save_models(self):
        """Save trained models to disk."""
        models_dir = Config.MODELS_DIR
        models_dir.mkdir(exist_ok=True, parents=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        model_data = {
            'rf_model': self.rf_model,
            'gb_model': self.gb_model,
            'scaler': self.scaler,
            'feature_names': self.feature_names,
            'timestamp': timestamp
        }

        model_path = models_dir / f'trend_detector_{timestamp}.pkl'
        with open(model_path, 'wb') as f:
            pickle.dump(model_data, f)

        # Save as latest
        latest_path = models_dir / 'trend_detector_latest.pkl'
        with open(latest_path, 'wb') as f:
            pickle.dump(model_data, f)

        self.logger.info(f"Models saved to {model_path}")

    def load_models(self, model_path: Optional[Path] = None):
        """
        Load trained models from disk.

        Args:
            model_path: Path to model file (uses latest if None)
        """
        if model_path is None:
            model_path = Config.MODELS_DIR / 'trend_detector_latest.pkl'

        if not model_path.exists():
            self.logger.warning(f"Model file not found: {model_path}")
            return

        try:
            with open(model_path, 'rb') as f:
                model_data = pickle.load(f)

            self.rf_model = model_data['rf_model']
            self.gb_model = model_data['gb_model']
            self.scaler = model_data['scaler']
            self.feature_names = model_data['feature_names']
            self.is_trained = True

            self.logger.info(f"Models loaded from {model_path}")
        except Exception as e:
            self.logger.error(f"Error loading models: {e}")

    def requires_retraining(self, days_since_training: int = 7) -> bool:
        """
        Check if model needs retraining.

        Args:
            days_since_training: Days threshold for retraining

        Returns:
            True if retraining is needed
        """
        model_path = Config.MODELS_DIR / 'trend_detector_latest.pkl'

        if not model_path.exists():
            return True

        # Check file age
        file_time = datetime.fromtimestamp(model_path.stat().st_mtime)
        days_old = (datetime.now() - file_time).days

        return days_old >= days_since_training
