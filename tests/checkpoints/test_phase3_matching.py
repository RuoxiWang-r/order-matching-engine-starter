"""Phase 3 checkpoint: matching by price-time priority."""
from engine import MatchingEngine, Order, Side


def p(dollars: float) -> int:
    return round(dollars * 10_000)


def fills(trades):
    return [(t.resting_id, t.price, t.quantity) for t in trades]


def engine_with_asks():
    """The worked example: sells of 50 at 10.02 and 30 at 10.03."""
    e = MatchingEngine()
    e.submit(Order(1, Side.SELL, p(10.02), 50))
    e.submit(Order(2, Side.SELL, p(10.03), 30))
    return e


def test_worked_example_market_buy_walks_two_levels():
    e = engine_with_asks()
    t = e.submit(Order(10, Side.BUY, None, 60))
    assert fills(t) == [(1, p(10.02), 50), (2, p(10.03), 10)]
    assert all(x.aggressor_id == 10 and x.aggressor_side is Side.BUY for x in t)
    assert e.book.depth()["asks"] == [(p(10.03), 20)]
    assert 10 not in e.book


def test_equal_prices_cross():
    e = MatchingEngine()
    e.submit(Order(1, Side.SELL, 100, 5))
    assert fills(e.submit(Order(2, Side.BUY, 100, 5))) == [(1, 100, 5)]
    assert len(e.book) == 0


def test_non_crossing_limit_rests():
    e = engine_with_asks()
    assert e.submit(Order(10, Side.BUY, p(10.00), 40)) == []
    assert e.book.best_bid() == p(10.00)


def test_limit_trades_what_it_can_then_rests_the_rest():
    e = engine_with_asks()
    assert fills(e.submit(Order(10, Side.BUY, p(10.02), 80))) == [(1, p(10.02), 50)]
    assert e.book.best_bid() == p(10.02) and e.book.get(10).quantity == 30
    assert e.book.best_ask() == p(10.03)


def test_price_improvement_goes_to_the_incoming_order():
    e = engine_with_asks()
    assert e.submit(Order(10, Side.BUY, p(10.50), 50))[0].price == p(10.02)


def test_time_priority_at_one_price():
    e = MatchingEngine()
    e.submit(Order(1, Side.BUY, p(9.99), 30))
    e.submit(Order(2, Side.BUY, p(9.99), 30))
    assert fills(e.submit(Order(3, Side.SELL, p(9.99), 40))) == [(1, p(9.99), 30), (2, p(9.99), 10)]
    assert e.book.get(2).quantity == 20


def test_partial_fill_keeps_queue_place():
    e = MatchingEngine()
    e.submit(Order(1, Side.BUY, 100, 30))
    e.submit(Order(2, Side.BUY, 100, 30))
    e.submit(Order(3, Side.SELL, 100, 10))           # order 1 now has 20 left
    assert fills(e.submit(Order(4, Side.SELL, 100, 5))) == [(1, 100, 5)]


def test_price_beats_time():
    e = MatchingEngine()
    e.submit(Order(1, Side.BUY, p(9.98), 10))
    e.submit(Order(2, Side.BUY, p(9.99), 10))
    assert e.submit(Order(3, Side.SELL, None, 10))[0].resting_id == 2


def test_market_order_bigger_than_book_drops_the_rest():
    e = engine_with_asks()
    t = e.submit(Order(10, Side.BUY, None, 500))
    assert sum(x.quantity for x in t) == 80
    assert len(e.book) == 0 and 10 not in e.book


def test_market_order_into_empty_book():
    e = MatchingEngine()
    assert e.submit(Order(1, Side.SELL, None, 10)) == []
    assert len(e.book) == 0


def test_sell_side_mirror():
    e = MatchingEngine()
    e.submit(Order(1, Side.BUY, p(9.99), 20))
    e.submit(Order(2, Side.BUY, p(9.98), 20))
    t = e.submit(Order(3, Side.SELL, p(9.98), 30))
    assert fills(t) == [(1, p(9.99), 20), (2, p(9.98), 10)]
    assert all(x.aggressor_side is Side.SELL for x in t)


def test_trade_log_and_cancel_after_partial_fill():
    e = engine_with_asks()
    e.submit(Order(10, Side.BUY, None, 20))
    e.cancel(1)                                       # 30 left on order 1
    e.submit(Order(11, Side.BUY, None, 5))
    assert sum(t.quantity for t in e.trades) == 25
    assert e.book.depth()["asks"] == [(p(10.03), 25)]


def test_invariants_on_random_flow():
    import random
    rng = random.Random(7)
    e = MatchingEngine()
    sent = traded = 0
    for oid in range(1, 3001):
        side = rng.choice((Side.BUY, Side.SELL))
        price = None if rng.random() < 0.1 else 10_000 + rng.randint(-20, 20) * 100
        qty = rng.randint(1, 50)
        sent += qty
        traded += 2 * sum(t.quantity for t in e.submit(Order(oid, side, price, qty)))
        bid, ask = e.book.best_bid(), e.book.best_ask()
        assert bid is None or ask is None or bid < ask          # never crossed after matching
    resting = sum(q for side in e.book.depth(10**6).values() for _, q in side)
    assert resting + traded <= sent                              # quantity is never created
