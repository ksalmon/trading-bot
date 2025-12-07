#!/bin/bash

# Trading Bot Setup Script
# This script helps you set up the trading bot environment

set -e

echo "========================================"
echo "Crypto Trading Bot - Setup Script"
echo "========================================"
echo ""

# Check Python version
echo "Checking Python version..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | awk '{print $2}')
    echo "✓ Python 3 found: $PYTHON_VERSION"
else
    echo "✗ Python 3 not found. Please install Python 3.8 or higher."
    exit 1
fi

# Create virtual environment
echo ""
echo "Creating virtual environment..."
if [ -d "venv" ]; then
    echo "Virtual environment already exists."
    read -p "Recreate it? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf venv
        python3 -m venv venv
        echo "✓ Virtual environment recreated"
    fi
else
    python3 -m venv venv
    echo "✓ Virtual environment created"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate
echo "✓ Virtual environment activated"

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip > /dev/null 2>&1
echo "✓ Pip upgraded"

# Install requirements
echo ""
echo "Installing dependencies (this may take a few minutes)..."
pip install -r requirements.txt > /dev/null 2>&1
echo "✓ Dependencies installed"

# Create .env file if it doesn't exist
echo ""
if [ -f ".env" ]; then
    echo ".env file already exists"
else
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env file created"
    echo ""
    echo "⚠️  IMPORTANT: Edit .env file and add your Kraken API credentials!"
    echo "   Required settings:"
    echo "   - KRAKEN_API_KEY"
    echo "   - KRAKEN_API_SECRET"
    echo "   - ACCOUNT_SIZE"
    echo ""
fi

# Create directories
echo "Creating data directories..."
mkdir -p data logs models
echo "✓ Directories created"

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "Next steps:"
echo ""
echo "1. Edit .env file with your Kraken API credentials:"
echo "   nano .env"
echo ""
echo "2. Activate the virtual environment (in new terminal sessions):"
echo "   source venv/bin/activate"
echo ""
echo "3. Test in dry-run mode first:"
echo "   python main.py"
echo ""
echo "4. Read SETUP_GUIDE.md for detailed instructions"
echo ""
echo "⚠️  Remember:"
echo "   - Start with DRY_RUN=true to test"
echo "   - Only trade with funds you can afford to lose"
echo "   - Monitor the bot daily"
echo ""
