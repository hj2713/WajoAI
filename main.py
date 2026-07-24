import argparse
import asyncio
import logging
import sys

from src.logger import setup_logging
from src.agent import LovableReplitSyncAgent

def main():
    # Setup dual console & persistent file logging
    setup_logging()

    parser = argparse.ArgumentParser(description="Lovable to Replit Code Synchronization Agent")
    parser.add_argument("--dry-run", action="store_true", help="Fetch changes & generate Change Spec without modifying Replit files")
    parser.add_argument("--watch", action="store_true", help="Run continuously in autonomous polling mode")
    parser.add_argument("--interval", type=int, default=60, help="Polling interval in seconds when using --watch (default: 60)")
    args = parser.parse_args()

    agent = LovableReplitSyncAgent()

    if args.watch:
        try:
            asyncio.run(agent.run_watch_mode(interval_seconds=args.interval, dry_run=args.dry_run))
        except KeyboardInterrupt:
            print("\nStopped sync agent daemon.")
    else:
        asyncio.run(agent.run_sync(dry_run=args.dry_run))

if __name__ == "__main__":
    main()
