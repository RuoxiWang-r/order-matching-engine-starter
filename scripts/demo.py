"""Demo — the version to show at the end of the project (or in an interview).

    python scripts/demo.py                         # the worked example, step by step
    python scripts/demo.py MESSAGE_FILE ORDERBOOK_FILE   # + replay a real day

Three beats, each a sentence to say out loud:
  1. "Here is a book; this is the spread."
  2. "A market order arrives; watch it walk the levels in price-time order."
  3. "Here is a whole real trading day replayed and checked against the exchange."
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import MatchingEngine, Order, Side   # noqa: E402


def p(d):
    return round(d * 10_000)


def show(engine, title):
    print(f"\n== {title} ==")
    d = engine.book.depth(5)
    for price, qty in reversed(d["asks"]):
        print(f"            {price / 10_000:>10.4f}  {qty:>6}  ask")
    print("            " + "-" * 24)
    for price, qty in d["bids"]:
        print(f"bid  {qty:>6}  {price / 10_000:>10.4f}")
    s = engine.book.spread()
    print(f"spread: {s / 10_000:.4f}" if s is not None else "spread: (one side empty)")


def main():
    e = MatchingEngine()
    for oid, side, price, qty in [
        (1, Side.SELL, 10.02, 50), (2, Side.SELL, 10.03, 30), (3, Side.SELL, 10.05, 100),
        (4, Side.BUY, 9.99, 40), (5, Side.BUY, 9.98, 60), (6, Side.BUY, 9.99, 25),
    ]:
        e.submit(Order(oid, side, p(price), qty))
    show(e, "1. Starting book")

    print("\n== 2. Market order: buy 60 ==")
    for t in e.submit(Order(7, Side.BUY, None, 60)):
        print(f"  trade {t.quantity:>3} @ {t.price / 10_000:.4f}  against order {t.resting_id}")
    show(e, "Book after the trade")

    if len(sys.argv) == 3:
        from data.lobster import load_messages, load_orderbook
        from data.replay import Replayer
        print("\n== 3. Replaying a full trading day ==")
        msgs, book = load_messages(sys.argv[1]), load_orderbook(sys.argv[2])
        t0 = time.perf_counter()
        stats = Replayer(msgs, book).run()
        print(stats.summary())
        print(f"in {time.perf_counter() - t0:.2f}s, including the check after every message")


if __name__ == "__main__":
    main()
