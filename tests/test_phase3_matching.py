"""Your tests for phase 3. List the edge cases first, then write one test per case.

Cases to cover (add your own):
  - exact fill empties a level
  - a market order bigger than the whole book; a market order into an empty book
  - price beats time; time breaks ties at one price
  - price improvement: a buy limit above the ask trades at the ask
  - a limit order that partly fills rests the remainder
  - the sell-side mirror of each case
  - invariants on random orders: quantity conserved, best bid < best ask
"""
from engine import MatchingEngine, Order, Side


def test_equal_prices_cross():
    e = MatchingEngine()
    e.submit(Order(1, Side.SELL, 100, 5))
    assert len(e.submit(Order(2, Side.BUY, 100, 5))) == 1
