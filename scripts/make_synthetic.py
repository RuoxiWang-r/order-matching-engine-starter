"""Write a synthetic trading day in LOBSTER format, for testing the replay
pipeline before (or without) the real sample files.

The book here is a deliberately naive, separate implementation (plain
lists, re-sorted every time), so it acts as an independent check on the
engine rather than the engine checking itself.

It includes the awkward cases real files have: orders resting before the
file starts, hidden executions (type 5), a trading halt (type 7), and,
like a real level-N file, NO messages for events outside the top N price
levels (the book still changes there; the file just doesn't say so).

    python scripts/make_synthetic.py --out data/synthetic --events 50000
"""
from __future__ import annotations

import argparse
import random
from pathlib import Path

DUMMY_ASK, DUMMY_BID = 9_999_999_999, -9_999_999_999
TICK = 100                      # one cent in LOBSTER units


class NaiveBook:
    def __init__(self):
        self.orders = {}         # id -> [side, price, qty, seq]
        self.seq = 0

    def add(self, oid, side, price, qty):
        self.seq += 1
        self.orders[oid] = [side, price, qty, self.seq]

    def side_sorted(self, side):
        rows = [(oid, o) for oid, o in self.orders.items() if o[0] == side]
        if side == 1:   # bids: highest price, then earliest
            rows.sort(key=lambda r: (-r[1][1], r[1][3]))
        else:           # asks: lowest price, then earliest
            rows.sort(key=lambda r: (r[1][1], r[1][3]))
        return rows

    def levels(self, side, n):
        out = {}
        for _, (s, px, q, _) in self.side_sorted(side):
            out[px] = out.get(px, 0) + q
        prices = sorted(out, reverse=(side == 1))[:n]
        return [(p, out[p]) for p in prices]

    def best(self, side):
        lv = self.levels(side, 1)
        return lv[0][0] if lv else None


def snapshot(book, n):
    asks, bids = book.levels(-1, n), book.levels(1, n)
    row = []
    for k in range(n):
        ap, asz = asks[k] if k < len(asks) else (DUMMY_ASK, 0)
        bp, bsz = bids[k] if k < len(bids) else (DUMMY_BID, 0)
        row += [ap, asz, bp, bsz]
    return row


def generate(events, levels, seed):
    rng = random.Random(seed)
    book = NaiveBook()
    mid = 5_850_000                                  # $585.00
    next_id = 1

    # orders resting before the file starts: never appear in the messages
    for depth in range(1, 16):
        for _ in range(rng.randint(1, 3)):
            book.add(next_id, 1, mid - depth * TICK, rng.randint(1, 5) * 100); next_id += 1
            book.add(next_id, -1, mid + depth * TICK, rng.randint(1, 5) * 100); next_id += 1

    t = 34_200.0                                     # 09:30:00
    msgs, rows = [], []

    def emit(etype, oid, size, price, direction):
        msgs.append([f"{t:.9f}", etype, oid, size, price, direction])
        rows.append(snapshot(book, levels))

    def visible(side, price):
        """Is this price one of the top `levels` levels on its side?"""
        return any(p == price for p, _ in book.levels(side, levels))

    halt_at = events // 2
    while len(msgs) < events:
        t += rng.expovariate(20)
        if len(msgs) >= halt_at and halt_at:
            emit(7, 0, 0, -1, -1); t += 60; emit(7, 0, 0, 1, -1)
            halt_at = 0
            continue
        bb, ba = book.best(1), book.best(-1)
        r = rng.random()
        resting = list(book.orders)

        if r < 0.50 or bb is None or ba is None:                     # new passive limit order
            side = rng.choice((1, -1))
            ref = (bb or ba - TICK) if side == 1 else (ba or bb + TICK)
            offset = int(rng.expovariate(0.4)) * TICK
            price = ref - offset if side == 1 else ref + offset
            if ba is not None and side == 1 and price >= ba: price = ba - TICK
            if bb is not None and side == -1 and price <= bb: price = bb + TICK
            qty = rng.randint(1, 5) * 100
            book.add(next_id, side, price, qty)
            if visible(side, price):                 # deeper than the window: no message
                emit(1, next_id, qty, price, side)
            next_id += 1

        elif r < 0.62 and resting:                                   # partial cancel
            oid = rng.choice(resting); side, px, q, _ = book.orders[oid]
            if q > 100:
                c = rng.randint(1, q // 100 - 1) * 100 if q >= 200 else 0
                if c:
                    shown = visible(side, px)
                    book.orders[oid][2] -= c
                    if shown:
                        emit(2, oid, c, px, side)

        elif r < 0.88 and resting:                                   # full delete
            oid = rng.choice(resting); side, px = book.orders[oid][0], book.orders[oid][1]
            shown = visible(side, px)
            q = book.orders.pop(oid)[2]
            if shown:
                emit(3, oid, q, px, side)

        elif r < 0.90:                                               # hidden execution
            side = rng.choice((1, -1))
            emit(5, 0, 100, (bb if side == 1 else ba), side)

        else:                                                        # aggressive order
            agg_side = rng.choice((1, -1))
            resting_side = -agg_side
            qty = rng.randint(1, 8) * 100
            sweep = rng.randint(0, 2)                                # how many ticks it may cross
            best_opp = book.best(resting_side)
            limit = best_opp + sweep * TICK * (1 if agg_side == 1 else -1)
            remaining = qty
            for oid, (s, px, q, _) in book.side_sorted(resting_side):
                if remaining == 0: break
                if (agg_side == 1 and px > limit) or (agg_side == -1 and px < limit): break
                take = min(q, remaining)
                remaining -= take
                if take == q: del book.orders[oid]
                else: book.orders[oid][2] -= take
                emit(4, oid, take, px, resting_side)
            if remaining:
                t += 1e-6
                book.add(next_id, agg_side, limit, remaining)
                emit(1, next_id, remaining, limit, agg_side)
            next_id += 1
    return msgs, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/synthetic")
    ap.add_argument("--events", type=int, default=50_000)
    ap.add_argument("--levels", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    msgs, rows = generate(a.events, a.levels, a.seed)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    stem = f"SYNTH_2012-06-21_34200000_57600000"
    with open(out / f"{stem}_message_{a.levels}.csv", "w") as f:
        f.writelines(",".join(map(str, m)) + "\n" for m in msgs)
    with open(out / f"{stem}_orderbook_{a.levels}.csv", "w") as f:
        f.writelines(",".join(map(str, r)) + "\n" for r in rows)
    print(f"wrote {len(msgs):,} messages to {out}/")


if __name__ == "__main__":
    main()
