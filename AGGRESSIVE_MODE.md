# Aggressive Trading Mode

Your bot is now configured for **aggressive, fast-paced trading** to catch market movements quickly.

## What's Changed

### 🚀 Faster Market Analysis
- **Check Interval**: 2 minutes (was 5 minutes)
- Bot analyzes all pairs every 2 minutes
- Faster entry/exit on market movements
- More responsive to trend changes

### 🔥 Trending Coin Refresh
- **Trending Refresh**: Every 1 hour (was 6 hours)
- Updates hot coins 6x more frequently
- Catches new trending tokens faster
- Adapts to market shifts quickly

### 📊 Lower Volume Threshold
- **Min Volume**: $50k/day (was $100k/day)
- Includes more emerging trending coins
- Catches early momentum plays
- More trading opportunities

## Performance Impact

### Pros ✅
- **Faster reactions** to market changes
- **Catch trends early** before they peak
- **More opportunities** with lower volume threshold
- **Stay current** with market sentiment
- **Quick exits** on reversals

### Considerations ⚠️
- **More API calls** (still within free limits)
- **More trades** = more fees
- **Higher activity** = more monitoring needed
- **Some whipsaw** in choppy markets

## API Rate Limits

### CoinGecko (Trending Data)
- **Limit**: 30 calls/min, 10k calls/month
- **Bot usage**: 24 calls/day (every 1 hour)
- **Monthly**: ~720 calls
- **Status**: ✅ Well within limits (7% of monthly limit)

### Kraken (Trading)
- **Rate limits**: Handled by CCXT library
- **Bot checks**: Every 2 minutes
- **Max calls**: ~720/day
- **Status**: ✅ Well within limits

## Current Schedule

```
00:00 - Check markets, update trending
00:02 - Check markets
00:04 - Check markets
...
01:00 - Check markets, update trending (refresh)
01:02 - Check markets
...
```

Every hour: Fresh trending coins from CoinGecko
Every 2 min: Market analysis for all active pairs

## Recommended Settings for Different Styles

### Ultra Aggressive (Current)
```bash
CHECK_INTERVAL=120              # 2 minutes
Trending refresh: 1 hour        # In code
Volume threshold: $50k          # In code
MAX_TRADING_PAIRS=10
MAX_TRENDING_PAIRS=3
```

### Moderate Aggressive
```bash
CHECK_INTERVAL=180              # 3 minutes
Trending refresh: 2 hours       # Modify pair_selector.py
Volume threshold: $75k          # Modify pair_selector.py
MAX_TRADING_PAIRS=8
MAX_TRENDING_PAIRS=2
```

### Balanced
```bash
CHECK_INTERVAL=300              # 5 minutes
Trending refresh: 6 hours       # Modify pair_selector.py
Volume threshold: $100k         # Modify pair_selector.py
MAX_TRADING_PAIRS=6
MAX_TRENDING_PAIRS=1
```

### Conservative
```bash
CHECK_INTERVAL=600              # 10 minutes
Trending refresh: 24 hours      # Modify pair_selector.py
Volume threshold: $200k         # Modify pair_selector.py
MAX_TRADING_PAIRS=5
INCLUDE_TRENDING=false          # Core pairs only
```

## Monitoring Recommendations

With aggressive settings, you should:

1. **Check logs more frequently** (2-3x per day)
2. **Monitor positions** via ntfy.sh notifications
3. **Review daily P&L** to ensure strategy is working
4. **Watch for overtrading** (too many small trades)
5. **Adjust if needed** based on performance

## Expected Behavior

### What You'll See
- Notification **every 1-2 hours** with new trending coins
- Trade opportunities **every 2 minutes** (when signals align)
- **More positions** opened/closed throughout the day
- **Higher turnover** in trending slots

### Daily Activity
- **Trending updates**: 24 per day
- **Market checks**: 720 per day
- **Potential trades**: 5-15 per day (depends on signals)
- **Notifications**: Every trade + important events

## Cost Considerations

More frequent trading means:
- **More trading fees** (Kraken: ~0.16-0.26% per trade)
- Example: 10 trades/day @ 0.2% = 2% daily in fees
- Risk management keeps position sizes controlled
- Daily loss limit (5%) still protects capital

## Performance Tracking

Monitor these metrics:
- **Win rate**: Should stay >50% with good strategy
- **Profit factor**: Should be >1.5
- **Average trade duration**: Likely shorter with aggressive mode
- **Daily trades**: 5-15 is normal, >20 might be overtrading

## Adjusting Back

If aggressive mode is too active:

```bash
# In .env, change to:
CHECK_INTERVAL=300              # Back to 5 minutes

# In bot/pair_selector.py line 74, change to:
self.cache_duration = timedelta(hours=6)  # Back to 6 hours
```

Then restart the bot.

## Bottom Line

**Aggressive mode** is designed for:
- Active traders who monitor regularly
- Those wanting to catch trending coins early
- Markets with high volatility and movement
- Those comfortable with higher trade frequency

**Not recommended for**:
- Set-and-forget strategies
- Very small accounts (<$500)
- Risk-averse traders
- Those who can't monitor daily

---

**Current Status**: ✅ Aggressive Mode ACTIVE
**Trending Refresh**: Every 1 hour
**Market Checks**: Every 2 minutes
**Ready to catch market movements!** 🚀
