# Backtesting Guide

Test your trading bot strategy on historical data before risking real money!

## Quick Start

```bash
# Activate virtual environment
source venv/bin/activate

# Run backtest (default: last 30 days, BTC/ETH/SOL)
python backtest.py

# Custom backtest
python backtest.py --capital 2000 --days 90 --pairs BTC/USD,ETH/USD
```

## What Gets Tested

The backtest simulates:
- ✅ **Exact same strategy** as live bot (ML + indicators)
- ✅ **Real commission fees** (0.26% Kraken taker fee)
- ✅ **Slippage** (0.1% realistic slippage)
- ✅ **Position sizing** (2% risk per trade)
- ✅ **Stop losses** (1.5% below entry)
- ✅ **Risk management** (daily limits, max positions)
- ✅ **ML predictions** (trained on same historical data)

## Command Line Options

```bash
python backtest.py \
  --capital 2000 \              # Starting capital
  --days 90 \                   # Days of history to test
  --pairs BTC/USD,ETH/USD \     # Pairs to test
  --timeframe 1h                # Candle timeframe
```

### Examples

**Quick Test (Last Week)**
```bash
python backtest.py --days 7
```

**Longer Period (3 Months)**
```bash
python backtest.py --days 90
```

**Single Pair**
```bash
python backtest.py --pairs BTC/USD --days 60
```

**Multiple Pairs**
```bash
python backtest.py --pairs BTC/USD,ETH/USD,SOL/USD,AVAX/USD --days 45
```

**Different Timeframe**
```bash
python backtest.py --timeframe 4h --days 60
```

**Large Account**
```bash
python backtest.py --capital 10000 --days 90
```

## Understanding Results

### Example Output

```
============================================================
BACKTEST RESULTS
============================================================

📊 Performance Summary
────────────────────────────────────────────────────────────
Initial Capital:          $2,000.00
Final Capital:            $2,345.67
Total P&L:                  $345.67
Total Return:                17.28%

📈 Trading Statistics
────────────────────────────────────────────────────────────
Total Trades:                    42
Winning Trades:                  28
Losing Trades:                   14
Win Rate:                      66.7%

💰 Win/Loss Analysis
────────────────────────────────────────────────────────────
Average Win:                 $23.45
Average Loss:               -$12.34
Profit Factor:                 2.15

📉 Risk Metrics
────────────────────────────────────────────────────────────
Max Drawdown:                 -8.45%
Sharpe Ratio:                  1.87

📝 Recent Trades (Last 10)
────────────────────────────────────────────────────────────
BTC/USD  | 2025-11-15 → 2025-11-17 | $+45.23 (+2.34%) | Take Profit
ETH/USD  | 2025-11-16 → 2025-11-18 | $-18.90 (-1.50%) | Stop Loss
...
============================================================
```

## Key Metrics Explained

### Performance Metrics

**Total Return**
- Overall profit/loss as percentage
- **Good**: >10% per month
- **Excellent**: >20% per month
- **Realistic**: 5-15% per month for crypto

**Win Rate**
- Percentage of profitable trades
- **Good**: >50%
- **Excellent**: >60%
- **Note**: Can be profitable with <50% if wins are bigger

### Risk Metrics

**Profit Factor**
- Gross profit ÷ Gross loss
- **Good**: >1.5
- **Excellent**: >2.0
- **Minimum**: Must be >1.0 to be profitable

**Max Drawdown**
- Largest peak-to-trough decline
- **Good**: <15%
- **Warning**: >20%
- **Critical**: >30%

**Sharpe Ratio**
- Risk-adjusted return (higher is better)
- **Good**: >1.0
- **Excellent**: >2.0
- **Exceptional**: >3.0

**Average Win vs Loss**
- Average win should be > average loss
- Ideal ratio: 2:1 or higher
- With 2:1, you only need 33% win rate to profit

## Interpreting Results

### ✅ Good Results

```
Total Return:     15.5%     ← Profitable
Win Rate:         58.3%     ← More wins than losses
Profit Factor:     2.15     ← Wins are 2x larger than losses
Max Drawdown:     -12.3%    ← Manageable risk
Sharpe Ratio:      1.87     ← Good risk-adjusted returns
```

**Action**: Strategy looks solid, proceed with caution

### ⚠️ Warning Signs

```
Total Return:      3.2%     ← Low profit
Win Rate:         42.1%     ← Less than 50%
Profit Factor:     1.05     ← Barely profitable
Max Drawdown:     -28.5%    ← High risk
Sharpe Ratio:      0.45     ← Poor risk/reward
```

**Action**: Adjust strategy parameters before going live

### ❌ Bad Results

```
Total Return:     -8.5%     ← Losing money
Win Rate:         35.7%     ← Many losses
Profit Factor:     0.78     ← Losing more than winning
Max Drawdown:     -45.2%    ← Dangerous drawdowns
Sharpe Ratio:     -0.32     ← Terrible risk/reward
```

**Action**: Don't trade with this strategy!

## What to Adjust

If backtest results aren't good, try adjusting:

### In `.env` File

**Reduce Risk (More Conservative)**
```bash
MAX_RISK_PER_TRADE=0.01     # 1% instead of 2%
STOP_LOSS_PERCENTAGE=0.01   # 1% instead of 1.5%
TREND_THRESHOLD=0.75        # Higher confidence required
```

**Increase Selectivity**
```bash
TREND_THRESHOLD=0.70        # Only very confident trades
CHECK_INTERVAL=300          # Less frequent checks
```

### In Strategy Parameters

**Adjust ML Confidence** (in `bot/strategy.py`)
- Higher threshold = fewer but better trades
- Lower threshold = more trades but lower quality

**Change Indicators** (in `bot/indicators.py`)
- Try different EMA periods
- Adjust RSI thresholds
- Modify MACD settings

## Re-run After Changes

```bash
# Test your adjusted strategy
python backtest.py --days 60

# Compare with original results
diff data/backtest_results.json data/backtest_results_v2.json
```

## Multiple Backtests

Test different scenarios:

```bash
# Conservative
python backtest.py --days 90 --pairs BTC/USD,ETH/USD

# Moderate
python backtest.py --days 90 --pairs BTC/USD,ETH/USD,SOL/USD

# Aggressive
python backtest.py --days 90 --pairs BTC/USD,ETH/USD,SOL/USD,AVAX/USD,MATIC/USD
```

Save each result with different names and compare.

## Limitations

### What Backtest Doesn't Account For

⚠️ **Liquidity issues** - Assumes you can always fill orders
⚠️ **Extreme volatility** - Flash crashes may not be accurate
⚠️ **Kraken downtime** - Assumes 100% uptime
⚠️ **Funding costs** - No margin/holding costs included
⚠️ **Future data** - ML model sees all data at once (slight look-ahead bias)

### Best Practices

1. **Test multiple periods** - Bull markets, bear markets, sideways
2. **Don't overfit** - Good results on one month doesn't mean it'll work forever
3. **Be conservative** - Assume real results will be 20-30% worse
4. **Paper trade first** - Even after good backtest, test with fake money
5. **Start small** - Begin with 10-25% of capital when going live

## Recommended Testing Process

### Step 1: Initial Backtest (30 days)
```bash
python backtest.py --days 30
```
Quick check if strategy has potential.

### Step 2: Extended Backtest (90 days)
```bash
python backtest.py --days 90
```
See performance across different market conditions.

### Step 3: Multiple Pairs
```bash
python backtest.py --days 90 --pairs BTC/USD,ETH/USD,SOL/USD,AVAX/USD
```
Test diversification.

### Step 4: Different Timeframes
```bash
python backtest.py --days 60 --timeframe 4h
python backtest.py --days 60 --timeframe 1h
```
Compare different trading speeds.

### Step 5: Adjust & Re-test
Based on results, adjust parameters and re-run.

### Step 6: Paper Trading
If backtest looks good (>10% return, >50% win rate, profit factor >1.5):
```bash
# Set in .env
DRY_RUN=true
python main.py
```
Run for 1-2 weeks.

### Step 7: Live (Small)
Start with 10-25% of capital:
```bash
DRY_RUN=false
# Use smaller capital initially
```

## Results File

Detailed results saved to: `data/backtest_results.json`

Contains:
- Every trade (entry, exit, P&L)
- Timestamps
- Exit reasons
- ML confidence scores
- Equity curve

Use for detailed analysis or import into Excel/Google Sheets.

## Tips for Success

1. **Test bearish periods** - Don't just test bull markets
2. **Look at individual trades** - Understand why trades win/lose
3. **Check exit reasons** - Are stops getting hit too often?
4. **Analyze drawdowns** - Can you handle the losses?
5. **Compare to buy-and-hold** - Is the bot better than just holding BTC?

## Next Steps

After backtesting:

✅ Results look good (>10% return, >1.5 profit factor, >50% win rate)
  → Try paper trading for 1-2 weeks

⚠️ Results okay (5-10% return, 1.2-1.5 profit factor)
  → Adjust parameters and re-test

❌ Results poor (<5% return or negative, <1.0 profit factor)
  → Rethink strategy, try different indicators

Remember: **Past performance doesn't guarantee future results**, but it's a much better guide than blind trading!
