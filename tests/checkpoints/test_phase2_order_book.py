"""Phase 2 checkpoint: the order book, through its public interface."""
import pytest

from engine import Order, OrderBook, Side


def p(dollars: float) -> int:
    return round(dollars * 10_000)


@pytest.fixture
def book():
    b = OrderBook()
    b.add(Order(1, Side.BUY, p(9.98), 100))
    b.add(Order(2, Side.BUY, p(9.99), 50))
    b.add(Order(3, Side.BUY, p(9.99), 70))
    b.add(Order(4, Side.SELL, p(10.02), 50))
    b.add(Order(5, Side.SELL, p(10.03), 30))
    return b


def test_empty_book():
    b = OrderBook()
    assert b.best_bid() is None and b.best_ask() is None
    assert b.spread() is None and b.mid_price() is None
    assert b.depth() == {"bids": [], "asks": []}
    assert len(b) == 0


def test_best_prices_spread_mid(book):
    assert book.best_bid() == p(9.99)
    assert book.best_ask() == p(10.02)
    assert book.spread() == p(0.03)
    assert book.mid_price() == (p(9.99) + p(10.02)) / 2


def test_depth_aggregates_each_level_best_first(book):
    assert book.depth(5) == {
        "bids": [(p(9.99), 120), (p(9.98), 100)],
        "asks": [(p(10.02), 50), (p(10.03), 30)],
    }
    assert book.depth(1) == {"bids": [(p(9.99), 120)], "asks": [(p(10.02), 50)]}


def test_membership_and_get(book):
    assert 3 in book and 99 not in book and len(book) == 5
    assert book.get(3).quantity == 70


def test_full_cancel_removes_order_and_empty_level(book):
    book.cancel(4)
    assert 4 not in book
    assert book.best_ask() == p(10.03)
    assert book.depth()["asks"] == [(p(10.03), 30)]


def test_partial_cancel_reduces_quantity(book):
    book.cancel(2, 20)
    assert book.get(2).quantity == 30
    assert book.depth()["bids"][0] == (p(9.99), 100)


def test_cancel_unknown_fails_cleanly(book):
    before = book.depth(10)
    with pytest.raises(KeyError):
        book.cancel(999)
    assert book.depth(10) == before


def test_cancel_too_much_fails_cleanly(book):
    with pytest.raises(ValueError):
        book.cancel(5, 31)
    assert book.get(5).quantity == 30


def test_duplicate_id_rejected(book):
    with pytest.raises(KeyError):
        book.add(Order(1, Side.SELL, p(11), 1))


def test_market_order_cannot_rest():
    with pytest.raises(ValueError):
        OrderBook().add(Order(1, Side.BUY, None, 10))


def test_many_levels_stay_in_order():
    b = OrderBook()
    for i, off in enumerate([5, 1, 9, 3, 7]):
        b.add(Order(i, Side.SELL, p(10) + off * 100, 1))
        b.add(Order(100 + i, Side.BUY, p(9) - off * 100, 1))
    assert [px for px, _ in b.depth(3)["asks"]] == [p(10) + 100, p(10) + 300, p(10) + 500]
    assert [px for px, _ in b.depth(3)["bids"]] == [p(9) - 100, p(9) - 300, p(9) - 500]
