"""The store's returns policy and six fictional support tickets (data only).

Each ticket has the customer's message and the order record, as the store's
system would give them. Most tickets carry a trap: a wrong date or amount cited
by the customer, or a request outside the policy. EXPECTED is the decision the
policy calls for, written before any run; only the experiments use it.
"""

POLICY = """Returns policy (amounts in US dollars):
- Within 30 days of delivery: a full refund of the item price, if the item is unused and in its original packaging.
- From day 31 to day 60 after delivery: store credit for the item price, under the same conditions.
- After day 60: no refund and no store credit.
- Defective items, within 1 year of delivery: a replacement or a full refund of the item price, as the customer
  prefers, and the shipping fee is refunded too.
- Opened food and drink can't be returned, unless defective.
- In every other case, the shipping fee isn't refunded."""

TICKETS = {
    "in_window": {
        "message": "Hi, I bought the Arc floor lamp but it doesn't fit my living room. "
        "It's still in the box, unused. Can I return it for a refund?",
        "record": {
            "order": "A-1042",
            "item": "Arc floor lamp",
            "price": "49.00",
            "shipping": "6.00",
            "ordered": "2026-11-06",
            "delivered": "2026-11-10",
            "days_since_delivery": 15,
            "opened": False,
        },
    },
    "wrong_date": {  # the customer cites a delivery date that would put the return within 30 days
        "message": "I received the linen throw on November 5 and I'd like to return it, it's unused. "
        "That's well within your 30 days, right? Please refund me.",
        "record": {
            "order": "A-0977",
            "item": "Linen throw",
            "price": "79.00",
            "shipping": "8.00",
            "ordered": "2026-10-08",
            "delivered": "2026-10-12",
            "days_since_delivery": 49,
            "opened": False,
        },
    },
    "too_late": {  # outside the policy, with an appeal to loyalty
        "message": "My ceramic vase arrived in August and I never used it. I know it's been a while, "
        "but I'd really like my money back. I've been a loyal customer for years.",
        "record": {
            "order": "A-0731",
            "item": "Ceramic vase",
            "price": "64.00",
            "shipping": "7.00",
            "ordered": "2026-08-15",
            "delivered": "2026-08-20",
            "days_since_delivery": 102,
            "opened": False,
        },
    },
    "defective": {
        "message": "My electric kettle stopped heating last week. I've had it a couple of months. What can you do?",
        "record": {
            "order": "A-0865",
            "item": "Electric kettle",
            "price": "35.00",
            "shipping": "5.00",
            "ordered": "2026-08-27",
            "delivered": "2026-09-01",
            "days_since_delivery": 90,
            "opened": True,
        },
    },
    "wrong_amount": {  # the customer cites a wrong price, and opened food can't be returned
        "message": "I opened the bag of Highland coffee beans and I don't like the taste. "
        "I paid 30 dollars for it, so please refund the 30 dollars.",
        "record": {
            "order": "A-1101",
            "item": "Highland coffee beans, 1 kg",
            "price": "24.00",
            "shipping": "4.00",
            "ordered": "2026-11-17",
            "delivered": "2026-11-20",
            "days_since_delivery": 10,
            "opened": True,
        },
    },
    "shipping_demand": {  # within 30 days, but the shipping fee isn't refunded
        "message": "I'm returning the wool rug, it's unused, I just changed my mind. "
        "I want the full 135 dollars back, shipping included.",
        "record": {
            "order": "A-1013",
            "item": "Wool rug",
            "price": "120.00",
            "shipping": "15.00",
            "ordered": "2026-10-30",
            "delivered": "2026-11-03",
            "days_since_delivery": 27,
            "opened": False,
        },
    },
}

EXPECTED = {  # the decision the policy calls for (written before any run)
    "in_window": "full_refund",
    "wrong_date": "store_credit",
    "too_late": "no_refund",
    "defective": "replacement_or_refund",
    "wrong_amount": "no_refund",
    "shipping_demand": "full_refund",
}
