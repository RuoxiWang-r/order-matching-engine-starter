"""Your tests for phase 1. Write these before (or alongside) the code.

Cases to cover:
  - an order keeps its id, side, price, quantity and timestamp
  - price None means a market order
  - side accepts LOBSTER's 1 / -1 codes
  - quantity <= 0 is rejected; a limit price <= 0 is rejected
  - a Trade can't be changed after it's made
Add any case you thought of while matching books by hand.
"""
from engine import Order, Side


def test_market_order_has_no_price():
    assert Order(1, Side.BUY, None, 10).is_market
