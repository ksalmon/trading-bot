#!/usr/bin/env python3
"""
Test ntfy.sh notifications.
Run this to verify your push notifications are working.
"""

import sys
from pathlib import Path

# Add the project directory to the path
sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from utils.logger import get_logger
from utils.notifications import NotificationManager


def main():
    """Test ntfy.sh notifications."""
    print("=" * 60)
    print("Testing ntfy.sh Push Notifications")
    print("=" * 60)
    print()

    # Initialize logger and notifier
    logger = get_logger('NotificationTest', Config.LOGS_DIR, 'INFO')
    notifier = NotificationManager(logger)

    if not Config.ENABLE_NTFY:
        print("❌ ntfy.sh notifications are DISABLED")
        print("   Set ENABLE_NTFY=true in .env to enable")
        return

    if not Config.NTFY_TOPIC:
        print("❌ NTFY_TOPIC is not set in .env")
        print("   Add NTFY_TOPIC=your-topic-name to .env")
        return

    print(f"✓ ntfy.sh enabled")
    print(f"✓ Server: {Config.NTFY_SERVER}")
    print(f"✓ Topic: {Config.NTFY_TOPIC}")
    print()
    print("Sending test notifications...")
    print()

    # Test basic notification
    print("1. Testing INFO notification...")
    notifier.send("Hello! This is a test notification from your trading bot.", 'INFO', '✅ Test Notification')

    # Test trade notification
    print("2. Testing BUY trade notification...")
    notifier.notify_trade('BUY', 'BTC/USD', 0.001234, 45000.00, 'Test trade - ML confidence: 78%')

    # Test warning
    print("3. Testing WARNING notification...")
    notifier.send("This is a warning notification.", 'WARNING', '⚠️ Test Warning')

    # Test error
    print("4. Testing ERROR notification...")
    notifier.notify_error("This is a test error message")

    print()
    print("=" * 60)
    print("Test Complete!")
    print("=" * 60)
    print()
    print("Check your phone for 4 notifications:")
    print("  1. Info notification")
    print("  2. BUY trade notification")
    print("  3. Warning notification")
    print("  4. Error notification")
    print()
    print("If you didn't receive them:")
    print("  1. Make sure you installed the ntfy app on your phone")
    print("  2. Make sure you subscribed to: " + Config.NTFY_TOPIC)
    print("  3. Check your phone's notification settings")
    print()


if __name__ == '__main__':
    main()
