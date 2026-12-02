"""Phase 1 checkpoint: Order and Trade."""
import dataclasses

import pytest

from engine import Order, Side, Trade


def test_fields_and_market_flag():
    o = Order(1, Side.BUY, 1_000_000, 100, 34200.0)
    assert (o.order_id, o.side, o.price, o.quantity, o.timestamp) == (1, Side.BUY, 1_000_000, 100, 34200.0)
    assert not o.is_market
    assert Order(2, Side.SELL, None, 5).is_market


def test_side_accepts_lobster_direction_codes():
    assert Order(1, 1, 100, 1).side is Side.BUY
    assert Order(2, -1, 100, 1).side is Side.SELL


@pytest.mark.parametrize("qty", [0, -5])
def test_rejects_non_positive_quantity(qty):
    with pytest.raises(ValueError):
        Order(1, Side.BUY, 100, qty)


def test_rejects_non_positive_limit_price():
    with pytest.raises(ValueError):
        Order(1, Side.BUY, 0, 10)


def test_trade_holds_a_fill_and_cannot_be_changed():
    t = Trade(10, 1, 100_200, 50, Side.BUY, 34200.5)
    assert (t.aggressor_id, t.resting_id, t.price, t.quantity) == (10, 1, 100_200, 50)
    with pytest.raises((AttributeError, dataclasses.FrozenInstanceError, TypeError)):
        t.quantity = 1
