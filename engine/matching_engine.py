"""Phase 3 — the matching engine.

Write the matching loop by hand (docs/GUIDE.md, phase 3, "The matching loop").

Interface the checkpoint tests and scripts expect:

    MatchingEngine(book=None)       uses a new OrderBook() if none is given
    .book                           the OrderBook
    .trades                         every Trade so far, in order
    submit(order) -> list[Trade]    match an incoming order by price-time priority;
                                    trades happen at the resting order's price;
                                    equal prices DO cross (a buy at 100 meets a sell at 100);
                                    a limit remainder rests, a market remainder is dropped;
                                    KeyError for a duplicate order id
    cancel(order_id, quantity=None) same as OrderBook.cancel

Later, for the variant rules (optional, phase 3 "Variant rules exercise"):
time in force (IOC drops the remainder; FOK trades everything or nothing,
checked before touching the book), and engine/rules.py with
make_engine("price-time" | "price-size" | "pro-rata"). Plan for that now:
which single place in your code decides who trades first within a price?
"""
from __future__ import annotations

from .order import Order, Side, TimeInForce, Trade
from .order_book import OrderBook


class MatchingEngine:
    def __init__(self, book: OrderBook | None = None) -> None:
        # TODO (phase 3)
        raise NotImplementedError("phase 3: write the matching engine")
