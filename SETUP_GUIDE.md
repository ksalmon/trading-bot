# Trading Bot Setup Guide

## Step-by-Step Setup Instructions

### Step 1: Create Kraken API Credentials

1. **Login to Kraken**
   - Go to https://www.kraken.com
   - Log into your account

2. **Navigate to API Settings**
   - Click on your name/profile (top right)
   - Select "Settings"
   - Click on "API" in the left sidebar

3. **Generate New API Key**
   - Click "Generate New Key"
   - Give it a description (e.g., "Trading Bot")

4. **Set Permissions** (IMPORTANT!)
   - ✅ Query Funds
   - ✅ Query Open Orders & Trades
   - ✅ Query Closed Orders & Trades
   - ✅ Create & Modify Orders
   - ✅ Cancel/Close Orders
   - ❌ Do NOT enable "Withdraw Funds" for safety

5. **Generate and Save**
   - Click "Generate Key"
   - **IMPORTANT**: Copy both the API Key and Private Key
   - Save them securely - you won't be able to see the Private Key again!

### Step 2: Install Python and Dependencies

#### On Mac/Linux:
```bash
# Check Python version (need 3.8 or higher)
python3 --version

# Create project directory
cd trading-bot

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

#### On Windows:
```bash
# Check Python version
python --version

# Create virtual environment
python -m venv venv

# Activate virtual environment
venv\Scripts\activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables

1. **Copy the example file**
   ```bash
   cp .env.example .env
   ```

2. **Edit the .env file**
   ```bash
   # On Mac/Linux
   nano .env

   # On Windows
   notepad .env
   ```

3. **Fill in your settings**

   **REQUIRED:**
   ```bash
   KRAKEN_API_KEY=YOUR_API_KEY_HERE
   KRAKEN_API_SECRET=YOUR_PRIVATE_KEY_HERE
   ```

   Note: Account balance is fetched automatically from Kraken!

   **RECOMMENDED (start conservative):**
   ```bash
   MAX_RISK_PER_TRADE=0.015       # 1.5% risk per trade
   MAX_DAILY_LOSS=0.03            # 3% daily loss limit
   STOP_LOSS_PERCENTAGE=0.015     # 1.5% stop loss
   TRADING_PAIRS=BTC/USD,ETH/USD  # Start with 2 pairs
   DRY_RUN=true                   # TEST MODE - change to false when ready
   ```

4. **Save the file**

### Step 4: Test Connection

```bash
# Activate virtual environment (if not already active)
source venv/bin/activate  # Mac/Linux
# OR
venv\Scripts\activate     # Windows

# Run a quick test (with DRY_RUN=true in .env)
python main.py
```

**What to expect:**
- Bot should start without errors
- You'll see: "Connected to Kraken"
- It will fetch historical data and train the ML model
- It will start analyzing markets
- It will show "[DRY RUN]" messages (no real trades)

**Press Ctrl+C to stop the bot**

### Step 5: Monitor Test Run

Let the bot run in dry-run mode for at least a few hours or a day to verify:

1. **Check it's working:**
   - No error messages
   - Successfully analyzing all trading pairs
   - Showing BUY/SELL/HOLD signals
   - Logs show "[DRY RUN]" for any trades

2. **Review the logs:**
   ```bash
   # View the latest log file
   ls -lt logs/
   tail -f logs/trading_bot_*.log
   ```

3. **Check configuration:**
   - Is it finding opportunities?
   - Are the position sizes reasonable?
   - Are stop losses being calculated correctly?

### Step 6: Go Live (When Ready)

**⚠️ CRITICAL: Only proceed if you:**
- Tested in DRY_RUN mode successfully
- Understand the risks
- Can afford to lose the entire account
- Have reviewed all settings

1. **Edit .env:**
   ```bash
   DRY_RUN=false
   ```

2. **Start the bot:**
   ```bash
   python main.py
   ```

3. **Monitor closely:**
   - Watch the first few trades carefully
   - Check Kraken to verify orders are executing
   - Monitor logs for any errors

### Step 7: Run 24/7 (Optional)

#### Option 1: Using screen (Recommended for beginners)
```bash
# Install screen (if needed)
# Mac: brew install screen
# Ubuntu: sudo apt-get install screen

# Start a screen session
screen -S trading-bot

# Activate venv and start bot
source venv/bin/activate
python main.py

# Detach from screen (bot keeps running)
# Press: Ctrl+A then D

# Reconnect later to check
screen -r trading-bot

# Kill the session when done
screen -X -S trading-bot quit
```

#### Option 2: Using nohup
```bash
nohup python main.py > bot.log 2>&1 &

# Check if running
ps aux | grep main.py

# Stop the bot
pkill -f main.py
```

## Configuration Tips

### Conservative Settings (Recommended for Start)
```bash
MAX_RISK_PER_TRADE=0.01        # 1% of account per trade
MAX_DAILY_LOSS=0.03            # 3% daily loss limit
MAX_POSITION_SIZE=0.10         # 10% max per position
TRADING_PAIRS=BTC/USD,ETH/USD  # 2 major pairs only
TREND_THRESHOLD=0.70           # Higher threshold = fewer trades
```

### Moderate Settings (Default Config)
```bash
MAX_RISK_PER_TRADE=0.02        # 2% of account per trade
MAX_DAILY_LOSS=0.05            # 5% daily loss limit
MAX_POSITION_SIZE=0.15         # 15% max per position
TRADING_PAIRS=BTC/USD,ETH/USD,SOL/USD
TREND_THRESHOLD=0.65           # Standard threshold
```

### Aggressive Settings (Higher Risk)
```bash
MAX_RISK_PER_TRADE=0.03        # 3% risk per trade
MAX_DAILY_LOSS=0.08            # 8% max daily loss
TRADING_PAIRS=BTC/USD,ETH/USD,SOL/USD,ADA/USD,DOT/USD
TREND_THRESHOLD=0.55           # More trades, lower confidence
```

## Daily Checklist

1. **Check bot is running**
   ```bash
   ps aux | grep main.py
   ```

2. **Review logs for errors**
   ```bash
   tail -100 logs/trading_bot_*.log
   ```

3. **Check positions on Kraken**
   - Verify bot trades match Kraken account
   - Check for any stuck orders

4. **Review performance**
   - Daily P&L shown in logs
   - Position summary displayed every loop

5. **Check account balance**
   - Make sure balance matches expectations
   - Verify no unexpected losses

## Emergency Stop

### Immediate Stop (Don't wait for bot to check)
```bash
# Find the process
ps aux | grep main.py

# Kill it
kill -9 <PID>

# OR if using screen
screen -X -S trading-bot quit
```

### Prevent New Trades (Bot still runs but won't trade)
Edit .env:
```bash
EMERGENCY_STOP=true
```

The bot will check this every loop and stop trading immediately.

## Common Issues

### "Configuration error: KRAKEN_API_KEY is not set"
- You didn't create .env file
- Copy .env.example to .env
- Add your API credentials

### "ccxt.AuthenticationError"
- Wrong API credentials
- Check you copied the full key and secret
- Verify API has correct permissions on Kraken

### "Insufficient balance"
- Check your actual Kraken account balance
- Bot fetches balance automatically from API
- Make sure you have USD available (not just crypto)

### "Daily loss limit exceeded"
- Circuit breaker activated for safety
- Will reset at midnight UTC
- Review trades to understand what happened

### Bot not making any trades
- Check TREND_THRESHOLD - lower it if too high
- Verify DRY_RUN is false for live trading
- Check logs - might be no good opportunities

## Getting Help

1. **Check the logs** - Most issues show error messages
2. **Review configuration** - Wrong settings are common
3. **Test in dry-run** - Always test changes first
4. **Verify Kraken API** - Login to Kraken and check API status

## Final Reminders

- **START SMALL**: Test with small amounts first
- **MONITOR DAILY**: Check the bot every day
- **UNDERSTAND RISKS**: You can lose everything
- **USE STOP LOSSES**: Never disable stop loss protection
- **KEEP API KEYS SECRET**: Never share your .env file
- **BACKUP REGULARLY**: Save your data/ folder for records

Good luck, and trade responsibly!
