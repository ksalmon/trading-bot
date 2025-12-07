"""
Configuration management for the trading bot.
Loads settings from environment variables with validation.
"""

import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Trading bot configuration."""

    # API Credentials
    KRAKEN_API_KEY = os.getenv('KRAKEN_API_KEY', '')
    KRAKEN_API_SECRET = os.getenv('KRAKEN_API_SECRET', '')

    # Risk Management Settings
    MAX_RISK_PER_TRADE = float(os.getenv('MAX_RISK_PER_TRADE', '0.02'))  # 2%
    MAX_DAILY_LOSS = float(os.getenv('MAX_DAILY_LOSS', '0.05'))  # 5%
    MAX_POSITION_SIZE = float(os.getenv('MAX_POSITION_SIZE', '0.15'))  # 15%

    # Trading Pairs
    TRADING_PAIRS_CONFIG = os.getenv('TRADING_PAIRS', 'AUTO').strip()

    # Parse trading pairs
    if TRADING_PAIRS_CONFIG.upper() == 'AUTO':
        TRADING_PAIRS = []  # Will be dynamically selected
        USE_DYNAMIC_PAIRS = True
    else:
        TRADING_PAIRS = [p.strip() for p in TRADING_PAIRS_CONFIG.split(',') if p.strip()]
        USE_DYNAMIC_PAIRS = False

    # Dynamic pair selection settings
    MAX_TRADING_PAIRS = int(os.getenv('MAX_TRADING_PAIRS', '10'))
    MAX_TRENDING_PAIRS = int(os.getenv('MAX_TRENDING_PAIRS', '3'))
    INCLUDE_TRENDING = os.getenv('INCLUDE_TRENDING', 'true').lower() == 'true'

    # Strategy Parameters
    TIMEFRAME = os.getenv('TIMEFRAME', '1h')
    LOOKBACK_PERIOD = int(os.getenv('LOOKBACK_PERIOD', '100'))
    TREND_THRESHOLD = float(os.getenv('TREND_THRESHOLD', '0.35'))  # Reduced to 0.35 to catch more swings

    # Risk Management
    ENABLE_STOP_LOSS = os.getenv('ENABLE_STOP_LOSS', 'true').lower() == 'true'
    STOP_LOSS_PERCENTAGE = float(os.getenv('STOP_LOSS_PERCENTAGE', '0.015'))  # 1.5%
    ENABLE_TAKE_PROFIT = os.getenv('ENABLE_TAKE_PROFIT', 'true').lower() == 'true'
    TAKE_PROFIT_RATIO = float(os.getenv('TAKE_PROFIT_RATIO', '2.0'))

    # Safety Features
    ENABLE_DAILY_LIMIT = os.getenv('ENABLE_DAILY_LIMIT', 'true').lower() == 'true'
    ENABLE_CIRCUIT_BREAKER = os.getenv('ENABLE_CIRCUIT_BREAKER', 'true').lower() == 'true'
    EMERGENCY_STOP = os.getenv('EMERGENCY_STOP', 'false').lower() == 'true'

    # Operational
    DRY_RUN = os.getenv('DRY_RUN', 'false').lower() == 'true'
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', '300'))  # 5 minutes
    POSITION_CHECK_INTERVAL = int(os.getenv('POSITION_CHECK_INTERVAL', '15'))  # 15 seconds for exit checks

    # Notifications
    ENABLE_NTFY = os.getenv('ENABLE_NTFY', 'true').lower() == 'true'
    NTFY_SERVER = os.getenv('NTFY_SERVER', 'https://ntfy.sh')
    NTFY_TOPIC = os.getenv('NTFY_TOPIC', '')

    # Paths
    BASE_DIR = Path(__file__).parent
    DATA_DIR = BASE_DIR / 'data'
    LOGS_DIR = BASE_DIR / 'logs'
    MODELS_DIR = BASE_DIR / 'models'

    @classmethod
    def validate(cls) -> List[str]:
        """Validate configuration and return list of errors."""
        errors = []

        if not cls.KRAKEN_API_KEY:
            errors.append("KRAKEN_API_KEY is not set")
        if not cls.KRAKEN_API_SECRET:
            errors.append("KRAKEN_API_SECRET is not set")

        if cls.MAX_RISK_PER_TRADE <= 0 or cls.MAX_RISK_PER_TRADE > 0.1:
            errors.append("MAX_RISK_PER_TRADE should be between 0 and 0.1 (10%)")

        if cls.MAX_DAILY_LOSS <= 0 or cls.MAX_DAILY_LOSS > 0.2:
            errors.append("MAX_DAILY_LOSS should be between 0 and 0.2 (20%)")

        # Trading pairs validation is done at runtime (dynamic selection allowed)

        return errors

    @classmethod
    def create_directories(cls):
        """Create necessary directories if they don't exist."""
        cls.DATA_DIR.mkdir(exist_ok=True)
        cls.LOGS_DIR.mkdir(exist_ok=True)
        cls.MODELS_DIR.mkdir(exist_ok=True)

    @classmethod
    def display(cls):
        """Display current configuration (hiding sensitive data)."""
        return f"""
Trading Bot Configuration:
========================
Risk per Trade: {cls.MAX_RISK_PER_TRADE*100:.1f}%
Daily Loss Limit: {cls.MAX_DAILY_LOSS*100:.1f}%
Max Position Size: {cls.MAX_POSITION_SIZE*100:.1f}%

Pair Selection: {'Dynamic (AUTO)' if cls.USE_DYNAMIC_PAIRS else 'Static'}
Max Trading Pairs: {cls.MAX_TRADING_PAIRS}
Include Trending: {'Yes' if cls.INCLUDE_TRENDING else 'No'}
Timeframe: {cls.TIMEFRAME}
Check Interval: {cls.CHECK_INTERVAL}s

Safety Features:
- Stop Loss: {'Enabled' if cls.ENABLE_STOP_LOSS else 'Disabled'} ({cls.STOP_LOSS_PERCENTAGE*100:.1f}%)
- Take Profit: {'Enabled' if cls.ENABLE_TAKE_PROFIT else 'Disabled'} ({cls.TAKE_PROFIT_RATIO}:1)
- Daily Limit: {'Enabled' if cls.ENABLE_DAILY_LIMIT else 'Disabled'}
- Circuit Breaker: {'Enabled' if cls.ENABLE_CIRCUIT_BREAKER else 'Disabled'}
- Emergency Stop: {'ACTIVE' if cls.EMERGENCY_STOP else 'Inactive'}

Mode: {'DRY RUN (Paper Trading)' if cls.DRY_RUN else 'LIVE TRADING'}
Log Level: {cls.LOG_LEVEL}
        """
