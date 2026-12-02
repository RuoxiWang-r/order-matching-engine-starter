"""Phase 2 — the order book.

Before writing code: fill in the data structure tables in docs/GUIDE.md
(phase 2), choose a structure for each of the three needs, and write the
choice and your reasons into docs/DESIGN.md section 5.

  1. finding the best price on each side
  2. finding an order by its id (every cancel)
  3. removing an order from the middle of the queue at one price

Interface the checkpoint tests and scripts expect (anything else is your design):

    OrderBook()
    OrderBook(side_cls=...)         optional: lets scripts/compare_structures.py
                                    swap in other ways of storing price levels
                                    (see engine/alternatives.py)

    add(order)                      rest a limit order at the back of its price's queue
                                    KeyError if the id is already in the book
                                    ValueError for a market order (they never rest)
    cancel(order_id, quantity=None) take quantity off a resting order (all of it if None)
                                    a partial cancel keeps the order's place in its queue
                                    KeyError for an unknown id, ValueError for too much;
                                    either way the book is unchanged
                                    returns the Order
    get(order_id)                   the resting Order with this id (KeyError if none)
    best_bid(), best_ask()          price, or None when that side is empty
    spread(), mid_price()           None when either side is empty
    depth(n=5)                      {"bids": [(price, total qty), ...], "asks": [...]},
                                    best price first, at most n levels each
    order_id in book, len(book)     membership and number of resting orders

Your matching engine (phase 3) will need more than this, such as the best
price level on one side and a way to reduce a resting order after a fill.
Add what you need, and note it in the design doc.
"""
from __future__ import annotations

from .order import Order, Side


class OrderBook:
    def __init__(self, side_cls=None) -> None:
        # TODO (phase 2)
        raise NotImplementedError("phase 2: write the order book")
