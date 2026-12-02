"""Your tests for phase 2: write them first, then make them pass.

Cases to cover:
  - a resting order appears at the right price level
  - best bid / best ask / spread, including an empty side
  - two orders at one price are kept in arrival order
  - a partial cancel reduces the quantity and keeps the order's place
  - a full cancel removes the order, and the level if it's now empty
  - cancelling an unknown id, or too much, fails without changing the book
  - depth(n) lists levels best first and totals each level
These test your own design, so they can look inside it (unlike tests/checkpoints/).
"""
from engine import Order, OrderBook, Side


def test_empty_book_has_no_best_prices():
    book = OrderBook()
    assert book.best_bid() is None and book.best_ask() is None
