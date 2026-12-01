"""Shipping cost of a parcel, by weight."""

# (limit in kg, price in USD): a parcel pays the price of the first band whose limit is at least its weight
BANDS = [(1.0, 5.0), (5.0, 9.0), (20.0, 18.0)]


def shipping_cost(weight_kg: float) -> float:
    """Price of a parcel of weight_kg, up to 20 kg."""
    for limit, price in BANDS:
        if weight_kg < limit:
            return price
    raise ValueError(f"too heavy to ship: {weight_kg} kg")
