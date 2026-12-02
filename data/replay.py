"""Phase 4 — replaying a LOBSTER day through the engine and validating it.

The key fact about LOBSTER files: a level-N file only contains the events
that change the top N price levels. Anything deeper in the book is left
out, both before and after it comes into view. So the engine can only
trust its book **inside the visible window** (from the best price down to
the Nth level). The policy:

    uncertain orders       a known order whose price has left the window may
                           have been cancelled without a message. It is marked
                           uncertain; cancels and executions of ids the engine
                           never saw are taken from unseen placeholders first,
                           then from uncertain orders at that price.
    window sync            whenever a price comes into the visible window,
                           set the engine's quantity there to what the file
                           shows: add an "unseen" placeholder order for
                           missing quantity, remove quantity the engine still
                           holds but the exchange no longer has. Every
                           adjustment is counted. The first order-book row
                           is the first sync (the orders resting before the
                           file starts).
    1 new limit order      add it to the book. It should never cross the
                           book; if it would, count it (the book has drifted)
    2 partial cancel       cancel that quantity
    3 full delete          cancel the order
                           (an unknown id is taken from the unseen placeholder
                           at its price)
    4 visible execution    a run of type-4 rows with the same timestamp and
                           direction is one incoming order. If every order it
                           hit is one the engine knows, rebuild the incoming
                           order, match it through the engine and compare the
                           fills with LOBSTER's (a test of the matching loop).
                           Otherwise apply the executions as given.
    5 hidden execution     skip: hidden orders are never in the visible book
    6 cross trade          skip: auction trades don't touch the visible book
    7 trading halt         skip: the book file repeats the last state

Only the public OrderBook interface is used: add, cancel, get, in,
best_bid, best_ask, depth.

What's provided and what you write: the loop, the comparison, the
statistics and the window bookkeeping (sync_window, the unseen and
uncertain orders, _remove, _take_known, _repair) are provided. You write
_apply and _execute_group (marked TODO): the mapping from LOBSTER events
to engine actions, and the check of the matching loop against the
exchange's executions.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from time import perf_counter_ns

import numpy as np
import pandas as pd

from engine import MatchingEngine, Order, OrderBook, Side

from .lobster import (CROSS, DELETE, DUMMY_ASK, DUMMY_BID, EXECUTE_HIDDEN, EXECUTE_VISIBLE,
                      HALT, NEW, PARTIAL_CANCEL, row_to_depth)

INF = float("inf")
_SIDE = {1: Side.BUY, -1: Side.SELL}


@dataclass
class ReplayStats:
    messages: int = 0
    by_type: Counter = field(default_factory=Counter)
    skipped: Counter = field(default_factory=Counter)
    rows_compared: int = 0
    rows_matched: int = 0
    execution_groups: int = 0          # groups matched through the engine (all orders known)
    execution_groups_matched: int = 0
    execution_groups_reordered: int = 0  # mismatched only in the order of the fills
    execution_groups_direct: int = 0   # groups that hit unseen orders: applied as given
    synced_levels: int = 0             # price levels adjusted when they came into view
    synced_quantity: int = 0           # total quantity added or removed by those adjustments
    unknown_order_events: int = 0      # cancel/delete of an id with nothing to act on
    crossing_new_orders: int = 0       # a new order that would have crossed the book
    first_mismatches: list = field(default_factory=list)

    @property
    def match_rate(self) -> float:
        return self.rows_matched / self.rows_compared if self.rows_compared else float("nan")

    def summary(self) -> str:
        return "\n".join([
            f"messages replayed        {self.messages:,}",
            f"by event type            {dict(sorted(self.by_type.items()))}",
            f"skipped (5/6/7)          {dict(sorted(self.skipped.items()))}",
            f"book rows matched        {self.rows_matched:,}/{self.rows_compared:,} "
            f"({100 * self.match_rate:.3f}%)",
            f"execution groups matched {self.execution_groups_matched:,}/{self.execution_groups:,} "
            f"matched through the engine ({self.execution_groups_reordered:,} more had the same "
            f"fills in a different order); {self.execution_groups_direct:,} hit unseen orders",
            f"window syncs             {self.synced_levels:,} levels, {self.synced_quantity:,} shares",
            f"unknown-id events        {self.unknown_order_events:,}",
            f"crossing new orders      {self.crossing_new_orders:,}",
        ])


class Replayer:
    def __init__(self, messages: pd.DataFrame, orderbook: np.ndarray | None = None,
                 compare_levels: int = 5, keep_mismatches: int = 20,
                 side_cls=None, window_sync: bool = True) -> None:
        self.messages = messages
        self.orderbook = orderbook
        self.file_levels = orderbook.shape[1] if orderbook is not None else None
        # can't compare more levels than the file has
        self.compare_levels = min(compare_levels, self.file_levels) if self.file_levels else compare_levels
        self.keep_mismatches = keep_mismatches
        self.engine = MatchingEngine(OrderBook(side_cls) if side_cls else None)
        self.book: OrderBook = self.engine.book
        self.known_ids: set[int] = set()
        self.at_price: dict[tuple[Side, int], list[int]] = defaultdict(list)  # ids rested at each price
        self.bound: dict[Side, float | None] = {Side.BUY: None, Side.SELL: None}
        self._next_placeholder = -1
        self.uncertain: set[int] = set()      # known orders that have been out of view
        self._edge_cache = None
        self.window_sync = window_sync         # False: see what happens without it
        self.stats = ReplayStats()

    # --- the visible window ---------------------------------------------------

    def _visible(self, row: np.ndarray, side: Side) -> tuple[list[tuple[int, int]], float]:
        """The levels the file shows on one side, and the window's edge: the
        worst visible price, or no edge at all if the side has fewer levels
        than the file can show (then the file shows the whole side)."""
        if side is Side.BUY:
            px, sz, dummy, open_edge = row[:, 2], row[:, 3], DUMMY_BID, -INF
        else:
            px, sz, dummy, open_edge = row[:, 0], row[:, 1], DUMMY_ASK, INF
        levels = [(int(p), int(q)) for p, q in zip(px, sz) if p != dummy and q > 0]
        edge = levels[-1][0] if len(levels) == len(px) else open_edge
        return levels, edge

    def _edges(self) -> tuple[list[float], list[float]]:
        """Each row's window edge per side, worked out once with NumPy:
        the worst visible price, or +/-inf when that side isn't full."""
        ob = self.orderbook
        ask_full = (ob[:, -1, 0] != DUMMY_ASK) & (ob[:, -1, 1] > 0)
        bid_full = (ob[:, -1, 2] != DUMMY_BID) & (ob[:, -1, 3] > 0)
        ask = np.where(ask_full, ob[:, -1, 0], np.inf)
        bid = np.where(bid_full, ob[:, -1, 2], -np.inf)
        return bid.tolist(), ask.tolist()

    def sync_window(self, row: np.ndarray, k: int | None = None) -> None:
        """Bring every price that has just come into view in line with the file.
        With k (the row number), a side whose edge hasn't moved is skipped at once."""
        for side in (Side.BUY, Side.SELL):
            if k is not None and self._edge_cache is not None:
                if (self._edge_cache[0] if side is Side.BUY else self._edge_cache[1])[k] == self.bound[side]:
                    continue
            levels, edge = self._visible(row, side)
            old = self.bound[side]
            if old is None:                                   # nothing seen yet
                old = INF if side is Side.BUY else -INF
            if side is Side.BUY:
                new_range = lambda p: edge <= p < old         # bids: deeper = lower
            else:
                new_range = lambda p: old < p <= edge         # asks: deeper = higher
            self.bound[side] = edge
            if (side is Side.BUY and edge > old) or (side is Side.SELL and edge < old):
                self._mark_left_view(side, old, edge)         # window shrank
                continue
            if edge == old:
                continue
            want = {p: q for p, q in levels if new_range(p)}
            have = self._engine_levels(side, new_range, edge)
            for price in want.keys() | have.keys():
                diff = want.get(price, 0) - have.get(price, 0)
                if diff:
                    self.stats.synced_levels += 1
                    self.stats.synced_quantity += abs(diff)
                    if diff > 0:
                        self._add_placeholder(side, price, diff)
                    else:
                        self._remove(side, price, -diff, known_too=True)

    def _mark_left_view(self, side: Side, old: float, edge: float) -> None:
        """Orders at prices that just left the window may now be cancelled
        without a message: mark them uncertain."""
        if side is Side.BUY:
            gone = lambda p: old <= p < edge
        else:
            gone = lambda p: edge < p <= old
        for price in self._engine_levels(side, gone, old):
            self.uncertain.update(x for x in self._live(side, price) if x > 0)

    def _engine_levels(self, side: Side, in_range, edge: float) -> dict[int, int]:
        """The engine's levels whose price is in range, using depth() only."""
        n = (self.file_levels or 5) + 4                  # a few more than the window; grows if needed
        while True:
            levels = self.book.depth(n)["bids" if side is Side.BUY else "asks"]
            out = {p: q for p, q in levels if in_range(p)}
            past_edge = levels and ((levels[-1][0] < edge) if side is Side.BUY else (levels[-1][0] > edge))
            if len(levels) < n or past_edge:
                return out
            n *= 2

    def seed_from_row(self, row: np.ndarray) -> None:
        """The book before the first message: the first sync of the window."""
        self.sync_window(row)

    # --- order bookkeeping ------------------------------------------------------

    def _rest(self, order: Order) -> None:
        self.book.add(order)
        self.at_price[(order.side, order.price)].append(order.order_id)

    def _add_placeholder(self, side: Side, price: int, qty: int) -> None:
        self._rest(Order(self._next_placeholder, side, price, qty))
        self._next_placeholder -= 1

    def _live(self, side: Side, price: int) -> list[int]:
        ids = [x for x in self.at_price.get((side, price), ()) if x in self.book]
        self.at_price[(side, price)] = ids
        return ids

    def _remove(self, side: Side, price: int, qty: int, known_too: bool = False) -> int:
        """Take qty off a price level: unseen placeholders first, then
        uncertain orders (oldest first), then, only when syncing, the other
        known orders (newest first). Returns what was taken."""
        ids = self._live(side, price)
        order = [x for x in ids if x < 0] + [x for x in ids if x in self.uncertain]
        if known_too:
            order += [x for x in reversed(ids) if x > 0 and x not in self.uncertain]
        taken = 0
        for oid in order:
            if taken == qty:
                break
            take = min(self.book.get(oid).quantity, qty - taken)
            self.book.cancel(oid, take)
            taken += take
        return taken

    def _take_known(self, oid: int, side: Side, price: int, size: int, whole: bool = False) -> None:
        """Remove `size` from a known order (all of it if whole). The message
        size is the truth. If the engine holds less for this order (an
        earlier sync took from it by mistake), take the difference from the
        unseen and uncertain orders at the same price; if a delete finds it
        holding more, return the difference to the level as unseen."""
        left = self.book.get(oid).quantity
        self.book.cancel(oid, None if whole or size >= left else size)
        if size > left:
            self._remove(side, price, size - left)
        elif whole and size < left:
            # the order had shrunk out of view; an earlier sync took that
            # shrink from another order, so give it back to the level
            self._add_placeholder(side, price, left - size)

    # --- main loop ----------------------------------------------------------------

    def run(self, start: int | None = None, validate: bool = True,
            latencies: list | None = None) -> ReplayStats:
        """Replay messages. With an order-book file, row 0 seeds the book and
        replay starts at message 1 (row k is the book *after* message k)."""
        if start is None:
            start = 0
            if self.orderbook is not None:
                self.seed_from_row(self.orderbook[0])
                start = 1

        if self.orderbook is not None:
            self._edge_cache = self._edges()
        cols = [self.messages[c].to_numpy() for c in
                ("time", "event_type", "order_id", "size", "price", "direction")]
        times, types, ids, sizes, prices, dirs = cols
        n = len(types)
        clock = perf_counter_ns
        i = start
        while i < n:
            t0 = clock() if latencies is not None else 0
            etype = int(types[i])
            if etype == EXECUTE_VISIBLE:
                j = i
                while (j + 1 < n and types[j + 1] == EXECUTE_VISIBLE
                       and times[j + 1] == times[i] and dirs[j + 1] == dirs[i]):
                    j += 1
                self._execute_group(i, j, times, ids, sizes, prices, dirs)
                self.stats.by_type[EXECUTE_VISIBLE] += j - i + 1
                self.stats.messages += j - i + 1
                last = j
            else:
                self._apply(etype, int(ids[i]), int(sizes[i]), int(prices[i]),
                            _SIDE.get(int(dirs[i])), float(times[i]))
                self.stats.by_type[etype] += 1
                self.stats.messages += 1
                last = i
            if self.window_sync and self.orderbook is not None and etype != HALT:
                self.sync_window(self.orderbook[last], last)
            if latencies is not None:
                latencies.append(clock() - t0)      # one entry per engine action
            if validate and self.orderbook is not None and etype != HALT:
                self._compare(last)
            i = last + 1
        return self.stats

    def _apply(self, etype: int, oid: int, size: int, price: int,
               side: Side | None, t: float) -> None:
        """Apply one non-execution event.

        TODO (phase 4). The policy (docs/GUIDE.md, phase 4):
          1 NEW             remember the id in self.known_ids. If it would cross the
                            book (a buy at or above the best ask, or a sell at or below
                            the best bid), add 1 to self.stats.crossing_new_orders.
                            Then rest it with self._rest(Order(...)).
          2 PARTIAL_CANCEL  if the id is in the book: self._take_known(oid, side, price, size)
          3 DELETE          if the id is in the book: self._take_known(..., whole=True)
                            For 2 and 3, if the id is NOT in the book, it is an order the
                            engine never saw: take the size with self._remove(side, price, size);
                            if that removes nothing, add 1 to self.stats.unknown_order_events.
          5, 6, 7           skip: add 1 to self.stats.skipped[etype]
        Read the helper methods above first: they hold the rules for orders
        the file can't show (unseen placeholders and uncertain orders).
        """
        raise NotImplementedError("phase 4: map LOBSTER events to engine actions")

    def _execute_group(self, i, j, times, ids, sizes, prices, dirs) -> None:
        """Rows i..j are type-4 executions of resting orders on ONE side, at one
        timestamp: together they were caused by a single incoming order.

        TODO (phase 4):
          1. rows = [(order_id, price, size) for each row i..j]. Remember that
             `direction` on an execution is the RESTING order's side.
          2. If any order in rows is not in the book, holds less than its size,
             or shares its price with an unseen placeholder (an id < 0 in
             self._live(side, price)), the group hit orders the engine never saw:
             add 1 to self.stats.execution_groups_direct and apply each row as
             given (self._take_known for known ids, self._remove otherwise). Done.
          3. Otherwise rebuild the incoming order: the opposite side, a made-up id
             that can't clash (e.g. -(10**12) - i), the total size, and the LAST
             row's price as its limit (so it can't sweep further than the real
             one). Submit it with self.engine.submit; if any of it rests, cancel it.
          4. Add 1 to self.stats.execution_groups. If _merge(engine fills) ==
             _merge(rows), add 1 to execution_groups_matched. Otherwise: if the
             same fills came in a different order, add 1 to
             execution_groups_reordered; store a record in
             self.stats.first_mismatches (while there are fewer than
             self.keep_mismatches); and call self._repair(side, rows, engine fills)
             so the book matches what the exchange did.
        """
        raise NotImplementedError("phase 4: rebuild and match execution groups")

    def _repair(self, side: Side, rows, got) -> None:
        """The engine filled different orders from the exchange. Count it
        (above), then make the book match what the exchange did, so one
        disagreement doesn't spread to every later row."""
        want, did, price_of = Counter(), Counter(), {}
        for oid, price, size in rows:
            want[oid] += size; price_of[oid] = price
        for oid, price, size in got:
            did[oid] += size; price_of[oid] = price
        for oid in want.keys() | did.keys():
            diff = want[oid] - did[oid]
            if diff > 0:                       # the exchange took more from this order
                if oid in self.book:
                    self._take_known(oid, side, price_of[oid], diff)
                else:
                    self._remove(side, price_of[oid], diff)
            elif diff < 0:                     # the engine took too much: put it back, as unseen
                self._add_placeholder(side, price_of[oid], -diff)

    def _compare(self, k: int) -> None:
        expected = row_to_depth(self.orderbook[k], self.compare_levels)
        got = self.book.depth(self.compare_levels)
        self.stats.rows_compared += 1
        if got == expected:
            self.stats.rows_matched += 1
        elif len(self.stats.first_mismatches) < self.keep_mismatches:
            self.stats.first_mismatches.append(
                {"kind": "book", "message": k, "expected": expected, "engine": got})


def _merge(fills):
    """Join consecutive fills against the same order at the same price."""
    out = []
    for tag, price, qty in fills:
        if out and out[-1][0] == tag and out[-1][1] == price:
            out[-1] = (tag, price, out[-1][2] + qty)
        else:
            out.append((tag, price, qty))
    return out
