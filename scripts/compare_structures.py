"""Phase 2 / phase 5 — does the data structure choice actually matter?

Runs the same work through each book structure in engine/alternatives.py:
  1. a real (or synthetic) day: a few dozen active levels, activity near the top
  2. a stress test: a deep book with thousands of levels

    python scripts/compare_structures.py [MESSAGE_FILE ORDERBOOK_FILE]

The point to take away: big-O decides the stress test; on a realistic book
the differences shrink, and a simple structure can be good enough. Choose
with measurements, not only with complexity tables.
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import MatchingEngine, Order, OrderBook, Side   # noqa: E402
from engine.alternatives import STRUCTURES                  # noqa: E402


def day(side_cls, msgs, book):
    from data.replay import Replayer
    r = Replayer(msgs, book, side_cls=side_cls)
    r.seed_from_row(book[0])
    t0 = time.perf_counter()
    r.run(start=1, validate=False)
    return r.stats.messages / (time.perf_counter() - t0)


def stress(side_cls, levels=5_000, ops=60_000, seed=1):
    """Build a deep book, then a stream of adds, cancels and small market orders."""
    rng = random.Random(seed)
    e = MatchingEngine(OrderBook(side_cls))
    oid = 0
    for k in range(levels):
        oid += 1; e.submit(Order(oid, Side.BUY, 1_000_000 - 100 * (k + 1), 100))
        oid += 1; e.submit(Order(oid, Side.SELL, 1_000_000 + 100 * (k + 1), 100))
    live = list(e.book.index)
    t0 = time.perf_counter()
    for _ in range(ops):
        r = rng.random()
        oid += 1
        if r < 0.45:
            side = rng.choice((Side.BUY, Side.SELL))
            off = rng.randint(1, levels) * 100
            price = 1_000_000 - off if side is Side.BUY else 1_000_000 + off
            e.submit(Order(oid, side, price, 100)); live.append(oid)
        elif r < 0.9:
            victim = live.pop(rng.randrange(len(live)))
            if victim in e.book:
                e.cancel(victim)
        else:
            e.submit(Order(oid, rng.choice((Side.BUY, Side.SELL)), None, 100))
    return ops / (time.perf_counter() - t0)


def main():
    if not STRUCTURES:
        print("STRUCTURES in engine/alternatives.py is empty: add your book structure and at")
        print("least one alternative first (see the instructions at the top of that file).")
        return
    rows = []
    have_day = len(sys.argv) == 3
    if have_day:
        from data.lobster import load_messages, load_orderbook
        msgs, book = load_messages(sys.argv[1]), load_orderbook(sys.argv[2])
    for name, cls in STRUCTURES.items():
        d = f"{day(cls, msgs, book):,.0f}" if have_day else "—"
        s = f"{stress(cls):,.0f}"
        rows.append(f"| {name} | {d} | {s} |")
        print(rows[-1], flush=True)

    text = "\n".join([
        "# Book structure comparison (operations per second, higher is better)",
        "",
        "| Structure | Trading day | Deep book (5,000 levels a side) |",
        "| --- | --- | --- |",
        *rows,
        "",
    ])
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "structures.md").write_text(text)
    print("\n" + text)


if __name__ == "__main__":
    main()
