"""Exchange rates, from the company's rates service."""

import os


def rates_url() -> str:
    """The address of the rates service, from the environment."""
    url = os.environ.get("RATES_URL")
    if not url:
        raise RuntimeError("RATES_URL is not set: ask the ops team for the rates service address")
    return url


def to_usd(amount: float, currency: str, rates: dict[str, float]) -> float:
    """amount in currency, converted with rates (USD per unit), rounded to cents."""
    return round(amount * rates[currency], 2)
