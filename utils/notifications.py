"""
Notification system for trading alerts.
Supports ntfy.sh push notifications and console notifications.
"""

import requests
from typing import Optional
from datetime import datetime
from config import Config


class NotificationManager:
    """Manages notifications via multiple channels."""

    def __init__(self, logger):
        """
        Initialize notification manager.

        Args:
            logger: Logger instance
        """
        self.logger = logger
        self.ntfy_enabled = False

        if Config.ENABLE_NTFY and Config.NTFY_TOPIC:
            self.ntfy_enabled = True
            self.ntfy_url = f"{Config.NTFY_SERVER}/{Config.NTFY_TOPIC}"
            self.logger.info(f"ntfy.sh notifications enabled - Topic: {Config.NTFY_TOPIC}")
        else:
            self.logger.info("ntfy.sh notifications disabled")

    def send(self, message: str, level: str = 'INFO', title: Optional[str] = None):
        """
        Send notification via all enabled channels.

        Args:
            message: Message to send
            level: Notification level (INFO, WARNING, ERROR, CRITICAL)
            title: Optional title for the notification
        """
        # Console notification
        if level == 'ERROR' or level == 'CRITICAL':
            self.logger.error(message)
        elif level == 'WARNING':
            self.logger.warning(message)
        else:
            self.logger.info(message)

        # ntfy.sh notification
        if self.ntfy_enabled:
            try:
                # Set priority based on level
                priority_map = {
                    'INFO': 'default',
                    'WARNING': 'high',
                    'ERROR': 'urgent',
                    'CRITICAL': 'urgent'
                }
                priority = priority_map.get(level, 'default')

                # Set emoji/tags based on level
                tags_map = {
                    'INFO': 'information_source',
                    'WARNING': 'warning',
                    'ERROR': 'x',
                    'CRITICAL': 'rotating_light'
                }
                tags = tags_map.get(level, 'chart_with_upwards_trend')

                # Encode title for HTTP headers (must be ASCII-safe)
                # Remove emojis from title for header, use Tags for emoji instead
                raw_title = title or f'Trading Bot - {level}'
                # Encode to ASCII, replacing non-ASCII chars
                safe_title = raw_title.encode('ascii', 'ignore').decode('ascii').strip()
                if not safe_title:
                    safe_title = f'Trading Bot - {level}'

                headers = {
                    'Title': safe_title,
                    'Priority': priority,
                    'Tags': tags
                }

                # Include emoji in message body instead (UTF-8 is fine for body)
                full_message = message
                if title and title != safe_title:
                    # Prepend emoji that was stripped from title
                    emoji_prefix = title.replace(safe_title, '').strip()
                    if emoji_prefix:
                        full_message = f"{emoji_prefix} {message}"

                response = requests.post(
                    self.ntfy_url,
                    data=full_message.encode('utf-8'),
                    headers=headers,
                    timeout=5
                )

                if response.status_code != 200:
                    self.logger.warning(f"ntfy.sh returned status {response.status_code}")

            except Exception as e:
                self.logger.warning(f"Failed to send ntfy.sh notification: {e}")

    def send_sync(self, message: str, level: str = 'INFO', title: Optional[str] = None):
        """
        Send notification (same as send, kept for compatibility).

        Args:
            message: Message to send
            level: Notification level
            title: Optional title
        """
        self.send(message, level, title)

    def notify_trade(self, action: str, symbol: str, amount: float, price: float, reason: str = ''):
        """
        Send trade notification.

        Args:
            action: BUY or SELL
            symbol: Trading pair
            amount: Amount traded
            price: Execution price
            reason: Reason for trade
        """
        emoji = '🟢' if action == 'BUY' else '🔴'
        title = f"{emoji} {action} {symbol}"

        message = f"Amount: {amount:.6f}\nPrice: ${price:.2f}"
        value = amount * price
        message += f"\nValue: ${value:.2f}"
        if reason:
            message += f"\n\nReason: {reason}"

        self.send_sync(message, 'INFO', title)

    def notify_stop_loss(self, symbol: str, amount: float, entry_price: float, exit_price: float, loss: float):
        """
        Send stop-loss notification.

        Args:
            symbol: Trading pair
            amount: Amount sold
            entry_price: Entry price
            exit_price: Exit price
            loss: Loss amount in USD
        """
        title = f"🛑 STOP LOSS - {symbol}"
        loss_pct = ((exit_price/entry_price - 1) * 100)

        message = f"Sold: {amount:.6f}\n"
        message += f"Entry: ${entry_price:.2f}\n"
        message += f"Exit: ${exit_price:.2f}\n"
        message += f"Loss: ${loss:.2f} ({loss_pct:.2f}%)"

        self.send_sync(message, 'WARNING', title)

    def notify_circuit_breaker(self, reason: str, daily_loss: float):
        """
        Send circuit breaker notification.

        Args:
            reason: Reason for circuit breaker
            daily_loss: Daily loss amount
        """
        title = "⚠️ CIRCUIT BREAKER TRIGGERED"
        message = f"Trading has been stopped!\n\n"
        message += f"Reason: {reason}\n"
        message += f"Daily Loss: ${daily_loss:.2f}"

        self.send_sync(message, 'CRITICAL', title)

    def notify_error(self, error: str):
        """
        Send error notification.

        Args:
            error: Error message
        """
        title = "❌ Trading Bot Error"
        self.send_sync(error, 'ERROR', title)
