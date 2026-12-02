"""Optional checkpoint: variant matching rules and time in force.

Skipped until engine/rules.py exists. It must provide:
    make_engine(rule) -> an engine with the same interface as MatchingEngine
    RULES             a dict whose keys include "price-time", "price-size", "pro-rata"
Time in force (IOC, FOK) is a field on Order, handled by MatchingEngine.submit.
"""
import random

import pytest

from engine import MatchingEngine, Order, Side, TimeInForce

rules = pytest.importorskip("engine.rules", reason="write engine/rules.py for the variant rules")
RULES, make_engine = rules.RULES, rules.make_engine


def fills(trades):
    return [(t.resting_id, t.price, t.quantity) for t in trades]


# --- price-size priority ----------------------------------------------------

def test_practice_problem_example_partial_fill_leaves_rest():
    """Rest an ask of 10 @ 300; a buy of 6 @ 300 trades once and leaves 4."""
    e = make_engine("price-size")
    e.submit(Order(110, Side.SELL, 300, 10))
    t = e.submit(Order(111, Side.BUY, 300, 6))
    assert fills(t) == [(110, 300, 6)]
    assert t[0].aggressor_id == 111 and t[0].aggressor_side is Side.BUY
    assert e.book.depth()["asks"] == [(300, 4)]


def test_bigger_order_first_at_same_price():
    e = make_engine("price-size")
    e.submit(Order(1, Side.BUY, 1000, 5))     # A arrives first
    e.submit(Order(2, Side.BUY, 1000, 9))     # B is bigger
    assert fills(e.submit(Order(3, Side.SELL, 1000, 4))) == [(2, 1000, 4)]


def test_equal_sizes_fall_back_to_arrival_order():
    e = make_engine("price-size")
    e.submit(Order(1, Side.BUY, 1000, 5))
    e.submit(Order(2, Side.BUY, 1000, 5))
    assert fills(e.submit(Order(3, Side.SELL, 1000, 5))) == [(1, 1000, 5)]


def test_partly_filled_order_is_reranked_by_what_is_left():
    e = make_engine("price-size")
    e.submit(Order(1, Side.BUY, 1000, 10))
    e.submit(Order(2, Side.BUY, 1000, 6))
    e.submit(Order(3, Side.SELL, 1000, 5))    # order 1 -> 5 left, now smaller than order 2
    assert fills(e.submit(Order(4, Side.SELL, 1000, 1))) == [(2, 1000, 1)]


def test_price_still_beats_size():
    e = make_engine("price-size")
    e.submit(Order(1, Side.SELL, 1001, 100))
    e.submit(Order(2, Side.SELL, 1000, 1))
    assert fills(e.submit(Order(3, Side.BUY, 1001, 1))) == [(2, 1000, 1)]


def test_cancel_works_with_size_priority():
    e = make_engine("price-size")
    e.submit(Order(1, Side.SELL, 1000, 9))
    e.submit(Order(2, Side.SELL, 1000, 5))
    e.cancel(1)
    assert fills(e.submit(Order(3, Side.BUY, 1000, 5))) == [(2, 1000, 5)]


# --- pro-rata ---------------------------------------------------------------

def test_pro_rata_shares_in_proportion():
    e = make_engine("pro-rata")
    e.submit(Order(1, Side.SELL, 1000, 100))
    e.submit(Order(2, Side.SELL, 1000, 300))
    assert fills(e.submit(Order(3, Side.BUY, 1000, 200))) == [(1, 1000, 50), (2, 1000, 150)]
    assert e.book.depth()["asks"] == [(1000, 200)]


def test_pro_rata_rounding_leftover_goes_by_arrival():
    e = make_engine("pro-rata")
    for oid in (1, 2, 3):
        e.submit(Order(oid, Side.SELL, 1000, 1))
    assert fills(e.submit(Order(9, Side.BUY, 1000, 2))) == [(1, 1000, 1), (2, 1000, 1)]


def test_pro_rata_sweeps_levels_best_price_first():
    e = make_engine("pro-rata")
    e.submit(Order(1, Side.SELL, 1000, 10))
    e.submit(Order(2, Side.SELL, 1001, 10))
    e.submit(Order(3, Side.SELL, 1001, 30))
    t = fills(e.submit(Order(9, Side.BUY, None, 30)))
    assert t == [(1, 1000, 10), (2, 1001, 5), (3, 1001, 15)]


# --- time in force ----------------------------------------------------------

def test_ioc_trades_what_it_can_and_drops_the_rest():
    e = MatchingEngine()
    e.submit(Order(1, Side.SELL, 1000, 5))
    t = e.submit(Order(2, Side.BUY, 1000, 8, tif=TimeInForce.IOC))
    assert sum(x.quantity for x in t) == 5
    assert 2 not in e.book and e.book.best_bid() is None


def test_fok_killed_when_not_enough_and_book_untouched():
    e = MatchingEngine()
    e.submit(Order(1, Side.SELL, 1000, 5))
    e.submit(Order(2, Side.SELL, 1002, 5))    # beyond the limit price
    assert e.submit(Order(3, Side.BUY, 1001, 8, tif=TimeInForce.FOK)) == []
    assert e.book.depth()["asks"] == [(1000, 5), (1002, 5)]


def test_fok_fills_when_enough_across_levels():
    e = MatchingEngine()
    e.submit(Order(1, Side.SELL, 1000, 5))
    e.submit(Order(2, Side.SELL, 1001, 5))
    t = e.submit(Order(3, Side.BUY, 1001, 8, tif=TimeInForce.FOK))
    assert sum(x.quantity for x in t) == 8


# --- the rules change who trades, not how much ------------------------------

@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_rules_agree_on_amounts_and_depth(seed):
    """No cancels: every rule must trade the same quantity at each price
    and leave the same depth. Only *which* resting orders fill differs."""
    def run(rule):
        rng = random.Random(seed)
        e = make_engine(rule)
        out = []
        for oid in range(1, 2001):
            side = rng.choice((Side.BUY, Side.SELL))
            price = None if rng.random() < 0.1 else 10_000 + rng.randint(-8, 8)
            t = e.submit(Order(oid, side, price, rng.randint(1, 20)))
            per_price = {}
            for x in t:
                per_price[x.price] = per_price.get(x.price, 0) + x.quantity
            out.append((sorted(per_price.items()), e.book.depth(20)))
        return out

    results = {rule: run(rule) for rule in RULES}
    assert results["price-size"] == results["price-time"]
    assert results["pro-rata"] == results["price-time"]
