"""Replay a LOBSTER day and compare the rebuilt book with the real one.

    python scripts/validate.py MESSAGE_FILE ORDERBOOK_FILE [--levels 5]
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data.lobster import load_messages, load_orderbook   # noqa: E402
from data.replay import Replayer                         # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("messages")
    ap.add_argument("orderbook")
    ap.add_argument("--levels", type=int, default=5, help="levels to compare")
    ap.add_argument("--show", type=int, default=3, help="mismatches to print")
    ap.add_argument("--no-sync", action="store_true",
                    help="switch off the window sync, to see why it is needed")
    a = ap.parse_args()

    msgs, book = load_messages(a.messages), load_orderbook(a.orderbook)
    t0 = time.perf_counter()
    print(f"order-book file has {book.shape[1]} level(s); comparing the top {min(a.levels, book.shape[1])}")
    stats = Replayer(msgs, book, compare_levels=a.levels, window_sync=not a.no_sync).run()
    print(stats.summary())
    print(f"replay + validation took {time.perf_counter() - t0:.2f}s")
    for m in stats.first_mismatches[: a.show]:
        print(f"\nfirst mismatches — {m['kind']} at message {m['message']}")
        print(f"  LOBSTER: {m['expected']}")
        print(f"  engine : {m['engine']}")


if __name__ == "__main__":
    main()
