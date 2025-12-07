#!/usr/bin/env python3
"""
Test the dynamic pair selector.
Shows what coins would be selected for trading.
"""

import sys
from pathlib import Path

# Add the project directory to the path
sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from utils.logger import get_logger
from bot.exchange import KrakenExchange
from bot.pair_selector import PairSelector


def main():
    """Test pair selector."""
    print("=" * 60)
    print("Dynamic Pair Selector Test")
    print("=" * 60)
    print()

    # Initialize logger and exchange
    logger = get_logger('PairSelectorTest', Config.LOGS_DIR, 'INFO')
    exchange = KrakenExchange(logger, dry_run=True)

    # Initialize pair selector
    pair_selector = PairSelector(logger, exchange)

    print("\n" + "=" * 60)
    print("CORE PAIRS (Always Included)")
    print("=" * 60)
    for pair in PairSelector.CORE_PAIRS[:10]:
        info = pair_selector.get_pair_info(pair)
        if info['available']:
            print(f"✓ {pair:12} ${info['price']:>10,.2f}  |  Vol: ${info['volume_24h']:>12,.0f}")
        else:
            print(f"✗ {pair:12} (not available on Kraken)")

    print("\n" + "=" * 60)
    print("TRENDING COINS (From CoinGecko)")
    print("=" * 60)
    print("Fetching trending coins...")
    trending = pair_selector.update_trending_pairs(max_trending=5)

    if trending:
        for pair in trending:
            info = pair_selector.get_pair_info(pair)
            print(f"🔥 {pair:12} ${info['price']:>10,.2f}  |  Vol: ${info['volume_24h']:>12,.0f}")
    else:
        print("No trending pairs found (CoinGecko API may be rate limited)")

    print("\n" + "=" * 60)
    print("FINAL SELECTION (What the bot will trade)")
    print("=" * 60)
    selected_pairs = pair_selector.get_trading_pairs(
        include_trending=True,
        max_total_pairs=10,
        max_trending=3
    )

    print(f"\nSelected {len(selected_pairs)} pairs for trading:\n")
    for i, pair in enumerate(selected_pairs, 1):
        info = pair_selector.get_pair_info(pair)
        tags = []
        if info['is_core']:
            tags.append('CORE')
        if info['is_trending']:
            tags.append('🔥 TRENDING')

        tag_str = ' | '.join(tags) if tags else ''
        print(f"{i:2}. {pair:12}  {tag_str:20}  ${info['price']:>10,.2f}")

    print("\n" + "=" * 60)
    print("\nConfiguration:")
    print(f"  TRADING_PAIRS: {Config.TRADING_PAIRS_CONFIG}")
    print(f"  Dynamic Mode: {Config.USE_DYNAMIC_PAIRS}")
    print(f"  Include Trending: {Config.INCLUDE_TRENDING}")
    print(f"  Max Total Pairs: {Config.MAX_TRADING_PAIRS}")
    print(f"  Max Trending: {Config.MAX_TRENDING_PAIRS}")
    print()


if __name__ == '__main__':
    main()
