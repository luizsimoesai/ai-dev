import pytest

from invoices.shipping import shipping_cost


def test_light_parcel():
    assert shipping_cost(0.5) == 5.0


def test_band_limits_are_inclusive():
    assert shipping_cost(1.0) == 5.0
    assert shipping_cost(5.0) == 9.0
    assert shipping_cost(20.0) == 18.0


def test_too_heavy():
    with pytest.raises(ValueError):
        shipping_cost(25.0)
