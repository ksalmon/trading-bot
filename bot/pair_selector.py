"""
Dynamic trading pair selection.
Combines core pairs with trending tokens from CoinGecko.
"""

import requests
from typing import List, Set, Dict, Optional
from datetime import datetime, timedelta
from config import Config


class PairSelector:
    """Intelligently select trading pairs based on trends and liquidity."""

    # Core pairs - always trade these (high liquidity, major coins)
    CORE_PAIRS = [
        'BTC/USD',
        'ETH/USD',
        'SOL/USD',
        'XRP/USD',
        'ADA/USD',
        'AVAX/USD',
        'MATIC/USD',
        'LINK/USD',
        'DOT/USD',
        'UNI/USD',
    ]

    # CoinGecko symbol to Kraken symbol mapping
    SYMBOL_MAPPING = {
        'BTC': 'BTC',
        'ETH': 'ETH',
        'SOL': 'SOL',
        'XRP': 'XRP',
        'ADA': 'ADA',
        'AVAX': 'AVAX',
        'MATIC': 'MATIC',
        'LINK': 'LINK',
        'DOT': 'DOT',
        'DOGE': 'DOGE',
        'UNI': 'UNI',
        'ATOM': 'ATOM',
        'LTC': 'LTC',
        'BCH': 'BCH',
        'NEAR': 'NEAR',
        'APT': 'APT',
        'ARB': 'ARB',
        'OP': 'OP',
        'SUI': 'SUI',
        'FIL': 'FIL',
        'AAVE': 'AAVE',
        'MKR': 'MKR',
        'INJ': 'INJ',
        'TIA': 'TIA',
        'PEPE': 'PEPE',
        'WIF': 'WIF',
        'BONK': 'BONK',
        'FLOKI': 'FLOKI',
        'SHIB': 'SHIB',
    }

    def __init__(self, logger, exchange):
        """
        Initialize pair selector.

        Args:
            logger: Logger instance
            exchange: Exchange instance
        """
        self.logger = logger
        self.exchange = exchange
        self.kraken_pairs: Set[str] = set()
        self.last_update = None
        self.cache_duration = timedelta(hours=1)  # Refresh every 1 hour (aggressive)
        self.trending_pairs: List[str] = []

        # Load available Kraken pairs
        self._load_kraken_pairs()

    def _load_kraken_pairs(self):
        """Load all available trading pairs from Kraken."""
        try:
            self.logger.info("Fetching available trading pairs from Kraken...")

            # Use CCXT to get markets (simpler than raw API)
            markets = self.exchange.exchange.load_markets()

            # Extract USD pairs
            self.kraken_pairs = {
                symbol for symbol in markets.keys()
                if '/USD' in symbol and markets[symbol].get('active', True)
            }

            self.logger.info(f"Found {len(self.kraken_pairs)} active USD pairs on Kraken")
            self.logger.debug(f"Available pairs: {sorted(list(self.kraken_pairs)[:20])}...")

        except Exception as e:
            self.logger.error(f"Error loading Kraken pairs: {e}")
            # Fallback to core pairs
            self.kraken_pairs = set(self.CORE_PAIRS)

    def _fetch_trending_coins(self) -> List[Dict]:
        """
        Fetch trending coins from CoinGecko.

        Returns:
            List of trending coin data
        """
        try:
            url = "https://api.coingecko.com/api/v3/search/trending"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                coins = data.get('coins', [])
                self.logger.info(f"Fetched {len(coins)} trending coins from CoinGecko")
                return coins
            else:
                self.logger.warning(f"CoinGecko API returned status {response.status_code}")
                return []

        except Exception as e:
            self.logger.error(f"Error fetching trending coins: {e}")
            return []

    def _get_pair_volume(self, symbol: str) -> float:
        """
        Get 24h volume for a trading pair.

        Args:
            symbol: Trading pair (e.g., 'BTC/USD')

        Returns:
            24h volume in USD
        """
        try:
            ticker = self.exchange.get_ticker(symbol)
            if ticker:
                return ticker.get('quoteVolume', 0)
        except Exception:
            pass
        return 0

    def update_trending_pairs(self, max_trending: int = 5) -> List[str]:
        """
        Update list of trending pairs available on Kraken.

        Args:
            max_trending: Maximum number of trending pairs to add

        Returns:
            List of trending pairs
        """
        # Check if cache is still valid
        if (self.last_update and
            datetime.now() - self.last_update < self.cache_duration and
            self.trending_pairs):
            self.logger.debug("Using cached trending pairs")
            return self.trending_pairs

        self.logger.info("Updating trending pairs...")

        trending_coins = self._fetch_trending_coins()
        trending_pairs = []

        for item in trending_coins:
            coin = item.get('item', {})
            symbol = coin.get('symbol', '').upper()

            # Map CoinGecko symbol to Kraken symbol
            kraken_symbol = self.SYMBOL_MAPPING.get(symbol)
            if not kraken_symbol:
                continue

            pair = f"{kraken_symbol}/USD"

            # Check if pair exists on Kraken
            if pair in self.kraken_pairs:
                # Check volume (more lenient for trending coins)
                volume = self._get_pair_volume(pair)
                if volume > 50000:  # At least $50k daily volume (lowered for trending)
                    trending_pairs.append(pair)
                    self.logger.info(
                        f"Added trending pair: {pair} "
                        f"(24h vol: ${volume:,.0f})"
                    )

                    if len(trending_pairs) >= max_trending:
                        break

        self.trending_pairs = trending_pairs
        self.last_update = datetime.now()

        if not trending_pairs:
            self.logger.warning("No trending pairs found, using core pairs only")

        return trending_pairs

    def get_trading_pairs(
        self,
        include_trending: bool = True,
        max_total_pairs: int = 10,
        max_trending: int = 5
    ) -> List[str]:
        """
        Get list of trading pairs to trade.

        Args:
            include_trending: Whether to include trending pairs
            max_total_pairs: Maximum total number of pairs
            max_trending: Maximum number of trending pairs

        Returns:
            List of trading pairs
        """
        pairs = []

        # Start with core pairs (prioritized)
        core_available = [p for p in self.CORE_PAIRS if p in self.kraken_pairs]
        pairs.extend(core_available[:max_total_pairs])

        # Add trending pairs if enabled
        if include_trending:
            trending = self.update_trending_pairs(max_trending)

            # Add trending pairs that aren't already in core
            for pair in trending:
                if pair not in pairs:
                    pairs.append(pair)

                if len(pairs) >= max_total_pairs:
                    break

        self.logger.info(
            f"Selected {len(pairs)} trading pairs: "
            f"{len([p for p in pairs if p in self.CORE_PAIRS])} core, "
            f"{len([p for p in pairs if p not in self.CORE_PAIRS])} trending"
        )

        return pairs[:max_total_pairs]

    def get_pair_info(self, symbol: str) -> Dict:
        """
        Get detailed info about a trading pair.

        Args:
            symbol: Trading pair

        Returns:
            Dictionary with pair info
        """
        try:
            ticker = self.exchange.get_ticker(symbol)
            volume = self._get_pair_volume(symbol)

            is_core = symbol in self.CORE_PAIRS
            is_trending = symbol in self.trending_pairs

            return {
                'symbol': symbol,
                'is_core': is_core,
                'is_trending': is_trending,
                'volume_24h': volume,
                'price': ticker.get('last', 0) if ticker else 0,
                'available': symbol in self.kraken_pairs
            }

        except Exception as e:
            self.logger.error(f"Error getting pair info for {symbol}: {e}")
            return {
                'symbol': symbol,
                'is_core': False,
                'is_trending': False,
                'volume_24h': 0,
                'price': 0,
                'available': False
            }

    def filter_pairs_by_config(self) -> List[str]:
        """
        Get pairs based on config settings.

        Returns:
            List of trading pairs from config or dynamic selection
        """
        # Check if user has specified static pairs in config
        config_pairs = Config.TRADING_PAIRS

        # If config has valid pairs, use those
        if config_pairs and config_pairs != ['']:
            # Validate they exist on Kraken
            valid_pairs = [p for p in config_pairs if p in self.kraken_pairs]

            if valid_pairs:
                self.logger.info(f"Using {len(valid_pairs)} pairs from config")
                return valid_pairs
            else:
                self.logger.warning("Config pairs not available on Kraken, using dynamic selection")

        # Otherwise use dynamic selection
        return self.get_trading_pairs(
            include_trending=True,
            max_total_pairs=10,
            max_trending=3
        )

    def get_summary(self) -> str:
        """Get formatted summary of selected pairs."""
        pairs = self.get_trading_pairs()

        summary = "\n" + "=" * 60 + "\n"
        summary += "Trading Pairs Selection\n"
        summary += "=" * 60 + "\n"

        for pair in pairs:
            info = self.get_pair_info(pair)
            tags = []
            if info['is_core']:
                tags.append('CORE')
            if info['is_trending']:
                tags.append('TRENDING')

            tag_str = f"[{', '.join(tags)}]" if tags else ""

            summary += f"{pair:12} {tag_str:20} "
            summary += f"Vol: ${info['volume_24h']:>12,.0f} | "
            summary += f"${info['price']:>10,.2f}\n"

        summary += "=" * 60

        return summary
