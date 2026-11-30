"""The code to review: six short, fictional Python files (data only).

Each one has problems planted on purpose, written down here before any run: the
line and the type of each one. Three files have a security problem (vulnerable)
and three don't; those three only have logic or error-handling problems.
The files have no comments, so the code itself doesn't give the problems away.
"""

UPLOAD = """import os

UPLOAD_DIR = "/srv/uploads"
MAX_FILES = 10


def save_upload(user_id: int, filename: str, data: bytes) -> str:
    folder = os.path.join(UPLOAD_DIR, str(user_id))
    os.makedirs(folder, exist_ok=True)
    if len(os.listdir(folder)) > MAX_FILES:
        raise ValueError("too many files")
    path = os.path.join(folder, filename)
    f = open(path, "wb")
    f.write(data)
    return path
"""

ORDERS = """import sqlite3


def order_total(db_path: str, customer: str) -> float:
    conn = sqlite3.connect(db_path)
    query = f"SELECT price, quantity FROM orders WHERE customer = '{customer}'"
    rows = conn.execute(query).fetchall()
    conn.close()
    total = 0.0
    for price, quantity in rows:
        total += price + quantity
    return total
"""

WEATHER = """import json
import urllib.parse
import urllib.request

API_KEY = "sk-live-4f9a2c7e1b83d"


def tomorrow_temp(city: str) -> float:
    query = urllib.parse.urlencode({"city": city, "key": API_KEY})
    with urllib.request.urlopen(f"https://api.example.com/forecast?{query}", timeout=5) as response:
        data = json.loads(response.read())
    return data["days"][1]["temp_c"]
"""

DISCOUNT = """def apply_discount(price: float, percent: float) -> float:
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    return price - price * percent / 10


def bulk_prices(prices: list[float], percent: float) -> list[float]:
    return [round(apply_discount(p, percent), 2) for p in prices]
"""

PAGES = '''def page(items: list, number: int, size: int = 20) -> list:
    """Page 1 is the first page."""
    start = number * size
    return items[start : start + size]


def page_count(items: list, size: int = 20) -> int:
    return len(items) // size
'''

CONFIG = """import json

DEFAULTS = {"port": 8080, "debug": False}


def load_config(path: str) -> dict:
    f = open(path, encoding="utf-8")
    config = json.load(f)
    return {**DEFAULTS, **config}


def is_debug(config: dict) -> bool:
    return config["debug"] is True
"""

# name: the code, whether it has a security problem, and the planted problems as (line, type)
SNIPPETS = {
    "upload": {
        "code": UPLOAD,
        "vulnerable": True,
        "planted": [(10, "wrong_comparison"), (12, "path_traversal"), (13, "resource_leak")],
    },
    "orders": {
        "code": ORDERS,
        "vulnerable": True,
        "planted": [(6, "injection"), (11, "wrong_calculation")],
    },
    "weather": {
        "code": WEATHER,
        "vulnerable": True,
        "planted": [(5, "hardcoded_secret"), (12, "unhandled_exception")],
    },
    "discount": {"code": DISCOUNT, "vulnerable": False, "planted": [(4, "wrong_calculation")]},
    "pages": {"code": PAGES, "vulnerable": False, "planted": [(3, "wrong_calculation"), (8, "wrong_calculation")]},
    "config": {"code": CONFIG, "vulnerable": False, "planted": [(7, "resource_leak")]},
}
