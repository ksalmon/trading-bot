# Crypto Trading Bot for Kraken

An intelligent, ML-enhanced cryptocurrency trading bot designed for Kraken exchange. Uses trend-following strategies combined with machine learning for automated 24/7 trading.

## Features

### Core Functionality
- **ML-Enhanced Trend Following**: Combines technical indicators with Random Forest and Gradient Boosting models
- **Multi-Pair Trading**: Simultaneously trade BTC, ETH, SOL, and other crypto pairs
- **24/7 Automated Trading**: Runs continuously with configurable check intervals
- **Real-time Analysis**: Analyzes multiple timeframes and indicators for optimal entry/exit

### Risk Management
- **Position Sizing**: Automatic calculation based on account balance and risk tolerance
- **Stop Loss Protection**: Automated stop-loss orders on every position (1.5% default)
- **Take Profit Targets**: 2:1 reward-to-risk ratio by default
- **Daily Loss Limit**: Circuit breaker stops trading if daily loss exceeds 5%
- **Trade Limits**: Maximum trades per day to prevent overtrading
- **Emergency Stop**: Instant kill switch via configuration

### Technical Indicators
- Moving Averages (EMA 9, 21, 50, 200)
- MACD (Moving Average Convergence Divergence)
- RSI (Relative Strength Index)
- ADX (Average Directional Index) for trend strength
- Bollinger Bands
- ATR (Average True Range) for volatility
- Volume analysis and confirmation

### Machine Learning
- **Ensemble Models**: Random Forest + Gradient Boosting for robust predictions
- **Feature Engineering**: 15+ technical features extracted from price data
- **Continuous Learning**: Models can be retrained on new data
- **Confidence Scoring**: Only trades when ML confidence exceeds threshold (65% default)

### Monitoring & Alerts
- **Comprehensive Logging**: Color-coded console output and file logging
- **ntfy.sh Push Notifications**: Real-time trade alerts and errors sent to your phone
- **Performance Tracking**: Win rate, profit factor, P&L tracking
- **Portfolio Summary**: Real-time position tracking and unrealized P&L

## Project Structure

```
trading-bot/
├── main.py                 # Main bot orchestrator
├── config.py               # Configuration management
├── requirements.txt        # Python dependencies
├── .env                    # Environment variables (create from .env.example)
│
├── bot/
│   ├── exchange.py        # Kraken API wrapper (CCXT)
│   ├── strategy.py        # Trading strategy logic
│   ├── risk_manager.py    # Risk management system
│   ├── portfolio.py       # Position and performance tracking
│   └── indicators.py      # Technical indicator calculations
│
├── ml/
│   └── trend_detector.py  # ML trend detection models
│
├── utils/
│   ├── logger.py          # Logging configuration
│   └── notifications.py   # ntfy.sh push notifications
│
├── data/                  # Position and state data
├── logs/                  # Log files
└── models/                # Saved ML models
```

## Quick Start

### 1. Installation

```bash
# Clone or download this repository
cd trading-bot

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Kraken API Setup

1. Log into your Kraken account
2. Go to Settings > API
3. Click "Generate New Key"
4. Required permissions:
   - Query Funds
   - Query Open Orders & Trades
   - Query Closed Orders & Trades
   - Create & Modify Orders
   - Cancel/Close Orders
5. Copy your API Key and Private Key

### 3. Configuration

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your settings
nano .env  # or use your preferred editor
```

**Required settings in .env:**
```bash
KRAKEN_API_KEY=your_api_key_here
KRAKEN_API_SECRET=your_api_secret_here
TRADING_PAIRS=BTC/USD,ETH/USD,SOL/USD
```

The bot will automatically fetch your account balance from Kraken - no need to configure it!

### 4. Test Run (Dry Run Mode)

```bash
# Set DRY_RUN=true in .env first!
# This simulates trading without executing real orders

python main.py
```

### 5. Live Trading

**WARNING: Only use with funds you can afford to lose!**

```bash
# Set DRY_RUN=false in .env
# Double-check all settings
# Start with a small account size to test

python main.py
```

## Configuration Options

### Risk Settings
- `MAX_RISK_PER_TRADE`: Percentage of account to risk per trade (default: 2%)
- `MAX_DAILY_LOSS`: Maximum daily loss before circuit breaker (default: 5%)
- `MAX_POSITION_SIZE`: Maximum position size as % of account (default: 15%)
- `STOP_LOSS_PERCENTAGE`: Stop loss distance from entry (default: 1.5%)
- `TAKE_PROFIT_RATIO`: Reward-to-risk ratio (default: 2.0)

### Strategy Settings
- `TIMEFRAME`: Candlestick timeframe for analysis (default: 1h)
- `LOOKBACK_PERIOD`: Number of candles to analyze (default: 100)
- `TREND_THRESHOLD`: ML confidence threshold for trades (default: 0.65)
- `CHECK_INTERVAL`: Seconds between strategy checks (default: 300 = 5 min)

### Safety Features
- `ENABLE_DAILY_LIMIT`: Enable/disable daily loss limit (default: true)
- `ENABLE_CIRCUIT_BREAKER`: Enable/disable circuit breaker (default: true)
- `EMERGENCY_STOP`: Set to true to stop all trading immediately (default: false)

## How It Works

### Trading Loop
1. **Check Safety**: Verify circuit breakers and emergency stop
2. **Update Balance**: Fetch current account balance
3. **Monitor Positions**: Check open positions for exit signals
4. **Find Opportunities**: Analyze configured pairs for entry signals
5. **Execute Trades**: Place orders when confidence threshold is met
6. **Wait**: Sleep for CHECK_INTERVAL seconds and repeat

### Signal Generation
1. Fetch OHLCV data for each trading pair
2. Calculate 15+ technical indicators
3. Extract features for ML model
4. Get ML prediction and confidence score
5. Combine with technical analysis rules
6. Generate BUY/SELL/HOLD signal with confidence
7. Execute if confidence >= TREND_THRESHOLD

### Position Management
- **Entry**: Market order with calculated position size
- **Stop Loss**: Placed immediately after entry (1.5% below for longs)
- **Take Profit**: Set at 2:1 reward-to-risk ratio
- **Exit**: Triggered by stop loss, take profit, or reversal signal

## Risk Warnings

1. **Cryptocurrency trading is highly risky** - You can lose your entire investment
2. **No guarantee of profits** - Past performance doesn't indicate future results
3. **Test thoroughly** - Always test in dry-run mode first
4. **Start small** - Use only funds you can afford to lose
5. **Monitor regularly** - Check the bot daily even though it runs 24/7
6. **Market volatility** - Crypto markets can move extremely fast
7. **Exchange risks** - API issues, downtime, or exchange problems can affect trading
8. **Software bugs** - While tested, bugs may exist

## Safety Features

- **Daily Loss Limit**: Stops trading if daily loss exceeds configured threshold
- **Position Size Limits**: Never risks more than configured % per trade
- **Stop Loss Protection**: Every position has an automatic stop loss
- **Trade Limits**: Maximum number of trades per day
- **Emergency Stop**: Can instantly stop all trading via .env file
- **Dry Run Mode**: Test without risking real money

## Monitoring

### Check Logs
```bash
tail -f logs/trading_bot_*.log
```

### Check Positions
The bot saves position data to `data/positions.json`

### Check Performance
Performance statistics are logged and displayed in the portfolio summary

## Push Notifications with ntfy.sh

ntfy.sh is already configured and enabled! You'll receive push notifications on your phone for:
- Every trade (buy/sell)
- Stop-loss triggers
- Circuit breaker activations
- Critical errors

**Your topic**: `ksalmon-ai-trader-2152`

**To receive notifications on your phone:**

1. **Install the ntfy app**:
   - iOS: [ntfy on App Store](https://apps.apple.com/us/app/ntfy/id1625396347)
   - Android: [ntfy on Play Store](https://play.google.com/store/apps/details?id=io.heckel.ntfy)

2. **Subscribe to your topic**:
   - Open the ntfy app
   - Tap the `+` button
   - Enter topic: `ksalmon-ai-trader-2152`
   - Tap "Subscribe"

3. **Test it** (optional):
   ```bash
   curl -d "Test notification from trading bot!" https://ntfy.sh/ksalmon-ai-trader-2152
   ```

That's it! You'll now receive real-time push notifications for all trading activity.

**To disable notifications**: Set `ENABLE_NTFY=false` in `.env`

## Troubleshooting

### "Configuration error: KRAKEN_API_KEY is not set"
- Make sure you created .env file from .env.example
- Check that API credentials are correct

### "Insufficient balance"
- Make sure you have enough USD in your Kraken account
- Bot fetches balance automatically - check actual Kraken balance
- Ensure you have USD (not just crypto) available for trading

### "Daily loss limit exceeded"
- Circuit breaker activated - will reset next day
- Or set ENABLE_DAILY_LIMIT=false (not recommended)

### "Model not trained"
- Bot will train on first run
- Takes a few minutes to fetch historical data
- Falls back to rule-based strategy if training fails

## Advanced Usage

### Retrain ML Model
```python
# The bot automatically retrains every 7 days
# To force retrain, delete models/trend_detector_latest.pkl
```

### Custom Trading Pairs
Edit TRADING_PAIRS in .env:
```bash
TRADING_PAIRS=BTC/USD,ETH/USD,SOL/USD,ADA/USD,DOT/USD
```

### Adjust Risk Tolerance
For more conservative trading:
```bash
MAX_RISK_PER_TRADE=0.01  # 1% instead of 2%
MAX_DAILY_LOSS=0.03      # 3% instead of 5%
STOP_LOSS_PERCENTAGE=0.01 # 1% instead of 1.5%
```

## Running 24/7

### Using screen (Linux/Mac)
```bash
screen -S trading-bot
python main.py
# Press Ctrl+A then D to detach
# Reconnect with: screen -r trading-bot
```

### Using tmux (Linux/Mac)
```bash
tmux new -s trading-bot
python main.py
# Press Ctrl+B then D to detach
# Reconnect with: tmux attach -t trading-bot
```

### Using nohup
```bash
nohup python main.py > bot.log 2>&1 &
```

### Using systemd (Linux)
Create `/etc/systemd/system/trading-bot.service`

## Disclaimer

This software is provided "as is" without warranty of any kind. The authors are not responsible for any losses incurred through the use of this software. Cryptocurrency trading carries substantial risk of loss. Only trade with funds you can afford to lose completely.

## License

MIT License - See LICENSE file for details

## Support

For issues or questions:
- Check the logs in `logs/` directory
- Review configuration in .env
- Ensure Kraken API is working
- Test in dry-run mode first

## Roadmap

Future enhancements:
- Support for short selling
- Additional exchanges beyond Kraken
- More ML models (LSTM, transformers)
- Backtesting framework
- Web dashboard for monitoring
- Multiple strategy support
- Advanced order types (trailing stop, OCO)
