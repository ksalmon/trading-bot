"""
Logging configuration for the trading bot.
Provides colored console output and file logging.
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional
import coloredlogs

class TradingLogger:
    """Custom logger for trading bot with colored output."""

    def __init__(self, name: str, log_dir: Optional[Path] = None, level: str = 'INFO'):
        """
        Initialize logger.

        Args:
            name: Logger name
            log_dir: Directory for log files
            level: Logging level (DEBUG, INFO, WARNING, ERROR)
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level))
        self.logger.handlers = []  # Clear any existing handlers

        # Console handler with colors
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, level))

        # File handler
        if log_dir:
            log_dir.mkdir(exist_ok=True, parents=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            log_file = log_dir / f'trading_bot_{timestamp}.log'

            file_handler = logging.FileHandler(log_file)
            file_handler.setLevel(logging.DEBUG)  # Always log everything to file

            file_format = logging.Formatter(
                '%(asctime)s | %(name)s | %(levelname)s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_format)
            self.logger.addHandler(file_handler)

        self.logger.addHandler(console_handler)

        # Apply colored logs
        coloredlogs.install(
            level=level,
            logger=self.logger,
            fmt='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
            datefmt='%H:%M:%S',
            field_styles={
                'asctime': {'color': 'white'},
                'levelname': {'bold': True, 'color': 'white'},
                'name': {'color': 'cyan'}
            },
            level_styles={
                'debug': {'color': 'white'},
                'info': {'color': 'green'},
                'warning': {'color': 'yellow'},
                'error': {'color': 'red', 'bold': True},
                'critical': {'color': 'red', 'bold': True, 'background': 'white'}
            }
        )

    def get_logger(self) -> logging.Logger:
        """Return the configured logger."""
        return self.logger


def get_logger(name: str, log_dir: Optional[Path] = None, level: str = 'INFO') -> logging.Logger:
    """
    Get a configured logger instance.

    Args:
        name: Logger name
        log_dir: Directory for log files
        level: Logging level

    Returns:
        Configured logger
    """
    trading_logger = TradingLogger(name, log_dir, level)
    return trading_logger.get_logger()
