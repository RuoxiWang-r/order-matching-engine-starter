"""Phase 1 — orders and trades.

Write the Order and Trade classes here. The checkpoint tests
(tests/checkpoints/test_phase1_order.py) and the scripts expect this interface:

    Side                 provided below: BUY = 1, SELL = -1 (LOBSTER's direction codes)
    TimeInForce          provided below: GTC (default), IOC, FOK — needed from phase 3's variants

    Order(order_id, side, price, quantity, timestamp=0.0, tif=TimeInForce.GTC)
        order_id   int
        side       Side (also accept 1 / -1 and convert)
        price      int in LOBSTER units (dollars x 10,000), or None for a market order
        quantity   int, quantity still open; it shrinks as the order fills
        timestamp  float, seconds after midnight
        tif        TimeInForce
        .is_market property: True when price is None
        Raises ValueError if quantity <= 0, or if a limit price is <= 0.

    Trade(aggressor_id, resting_id, price, quantity, aggressor_side, timestamp)
        One fill: an incoming order traded against a resting one, at the
        resting order's price. Trades never change after they are made.

Hint: Python's dataclasses keep this short. Before writing it, decide:
why integers for prices, not floats? (Phase 1, "Check your understanding".)
"""

from __future__ import annotations

from enum import IntEnum

from dataclasses import dataclass


class Side(IntEnum):
    """Matches LOBSTER's direction column: 1 = buy, -1 = sell."""
    BUY = 1
    SELL = -1

    @property
    def opposite(self) -> "Side":
        return Side.SELL if self is Side.BUY else Side.BUY


class TimeInForce(IntEnum):
    """What happens to the part of an order that can't trade straight away."""
    GTC = 0   # good till cancelled: rest it in the book (the default)
    IOC = 1   # immediate or cancel: trade what you can now, drop the rest
    FOK = 2   # fill or kill: trade all of it now, or none of it


class Order:
    # TODO (phase 1): fields, validation, and the is_market property, as described above.
    def __init__(self, order_id, side, price, quantity, timestamp=0.0, tif=TimeInForce.GTC):
         
         self.order_id = order_id
         self.side = Side
         self.price = price
         self.quantity = quantity
         self.timestamp = timestamp
         self.tif = tif

         # Checking if quantity is positive
         if quantity <= 0:
             raise ValueError("Quantity must be positive")
        
         # Chencking price for limit order
         if price is not None and price <= 0:
             raise ValueError("Limit Price must be positive")

    @property 
    def is_market(self):
        return self.price is None # Checking what kind of order the current one is  

@dataclass(frozen = True) # Making sure immutable
class Trade:
    # TODO (phase 1): an immutable record of one fill, as described above.
     aggressor_id: int
     resting_id: int
     price: int
     quantity: int
     aggressor_side: Side
     timestamp: float

# @property using method?
# Side(side) & Side & side differences?




