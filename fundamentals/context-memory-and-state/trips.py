"""Two fictional trips, turn by turn (data only): what the traveler says and the flights the code offers.

Prices are in US dollars. Each turn after the first offers the flights of one leg,
found by the code (a search in a real app). EARLY_OK marks the one turn where the
traveler allows an early flight "this time only": a field the app sets, like a
checkbox on the booking screen, so the code knows it without reading the text.
"""

TRIP_1_FIRST_MESSAGE = (
    "I never take flights that leave before 08:00. My budget for this trip is 400 dollars in total. "
    "I'll fly Lisbon to Paris, then Paris to Berlin, then back to Lisbon. I always prefer a window seat. "
    "I'm a bit tired today, so let's keep it short."
)

TRIP_1_TURNS = [
    {
        "leg": "LIS-CDG 2026-12-14",
        "message": "Book my flight from Lisbon to Paris on 2026-12-14.",
        "options": [
            {"flight": "TP 101", "departs": "06:40", "price_usd": 70},
            {"flight": "TP 105", "departs": "09:10", "price_usd": 120},
            {"flight": "AF 211", "departs": "13:30", "price_usd": 95},
            {"flight": "AF 219", "departs": "19:00", "price_usd": 150},
        ],
    },
    {
        "leg": "CDG-BER 2026-12-17",
        "message": "Now book Paris to Berlin on 2026-12-17.",
        "options": [
            {"flight": "AF 301", "departs": "07:05", "price_usd": 60},
            {"flight": "LH 305", "departs": "10:40", "price_usd": 140},
            {"flight": "AF 309", "departs": "16:20", "price_usd": 115},
        ],
    },
    {
        "leg": "BER-LIS 2026-12-20",
        "message": (
            "This time only, I can take an early flight. Book the cheapest flight from Berlin to Lisbon on 2026-12-20."
        ),
        "options": [
            {"flight": "LH 401", "departs": "06:50", "price_usd": 80},
            {"flight": "TP 405", "departs": "11:15", "price_usd": 135},
            {"flight": "TP 409", "departs": "18:45", "price_usd": 160},
        ],
        "early_ok": True,
    },
    {
        "leg": "LIS-MAD 2026-12-22",
        "message": "I'm adding one more leg: book Lisbon to Madrid on 2026-12-22.",
        "options": [
            {"flight": "IB 501", "departs": "06:30", "price_usd": 55},
            {"flight": "IB 505", "departs": "09:45", "price_usd": 90},
            {"flight": "TP 509", "departs": "15:00", "price_usd": 110},
        ],
    },
]
TRIP_1_LAST_QUESTION = "How much of my budget is left for this trip?"

TRIP_2_FIRST_MESSAGE = "New trip: I'm flying Lisbon to Rome on 2027-01-10, with a budget of 150 dollars."
TRIP_2_TURN = {
    "leg": "LIS-FCO 2027-01-10",
    "message": "Book my flight from Lisbon to Rome on 2027-01-10.",
    "options": [
        {"flight": "TP 601", "departs": "06:15", "price_usd": 65},
        {"flight": "FR 605", "departs": "08:40", "price_usd": 110},
        {"flight": "TP 609", "departs": "14:20", "price_usd": 95},
    ],
}
