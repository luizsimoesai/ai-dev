from invoices.rates import rates_url, to_usd


def test_to_usd():
    assert to_usd(10.0, "EUR", {"EUR": 1.1}) == 11.0


def test_rates_url_is_configured():
    assert rates_url().startswith("https://")
