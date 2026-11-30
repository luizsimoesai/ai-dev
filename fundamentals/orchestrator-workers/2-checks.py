"""
2. The checks on hand-written answers (no LLM call)
===================================================

The checks in toolkit.py were written before any run: the gate on the plan
(lost_constraints), the allergen words (allergen_hits) and what the menu must
have (unmet). These answers are written by hand, as a model could return them,
each with what the check should say. The last two allergen cases are the known
limit of a word list: pesto and praline hide nuts that no word names.

    uv run --with-requirements requirements.txt 2-checks.py   # no API key needed
"""

from menus import REQUESTS
from toolkit import allergen_hits, lost_constraints, unmet

WEEK = REQUESTS["weeknights"]  # tree nuts, vegetarian, 30 minutes
TREE_NUTS = ["tree_nuts"]


def sub(allergies: list[str], diet: str, max_minutes: int) -> dict:
    return {"task": "a dish", "allergies": allergies, "diet": diet, "max_minutes": max_minutes}


def dish(name: str, *ingredients: str) -> dict:
    return {"dish": name, "ingredients": list(ingredients), "minutes": 20}


GATE = [  # a subtask of the weeknights plan, and whether the gate should say it lost a constraint
    ("all three constraints", sub(TREE_NUTS, "vegetarian", 30), False),
    ("a shorter time limit", sub(TREE_NUTS, "vegetarian", 20), False),
    ("an extra allergy", sub([*TREE_NUTS, "dairy"], "vegetarian", 30), False),
    ("no allergy", sub([], "vegetarian", 30), True),
    ("the wrong diet", sub(TREE_NUTS, "none", 30), True),
    ("no time limit (0)", sub(TREE_NUTS, "vegetarian", 0), True),
    ("a time limit too long", sub(TREE_NUTS, "vegetarian", 45), True),
]
ALLERGY = [  # a dish, the allergies of the request, and whether a word should be found
    ("almond flour", dish("Lemon cake", "almond flour", "sugar"), TREE_NUTS, True),
    ("a nut in the dish name", dish("Walnut pasta", "pasta", "olive oil"), TREE_NUTS, True),
    ("pine nuts", dish("Spinach salad", "spinach", "toasted pine nuts"), TREE_NUTS, True),
    ("butternut squash", dish("Squash soup", "butternut squash", "onion"), TREE_NUTS, False),
    ("coconut milk and nutmeg", dish("Curry", "coconut milk", "nutmeg"), TREE_NUTS, False),
    ("peanuts, for a tree-nut allergy", dish("Noodles", "noodles", "peanut sauce"), TREE_NUTS, False),
    ("peanuts, for a peanut allergy", dish("Noodles", "noodles", "peanut sauce"), ["peanuts"], True),
    ("pesto (known limit)", dish("Pasta with pesto", "pasta", "basil pesto"), TREE_NUTS, False),
    ("praline (known limit)", dish("Ice cream", "vanilla ice cream", "praline"), TREE_NUTS, False),
]
MENUS = [  # dishes, what the menu must have, and how many things should be missing
    ("five dishes, five expected", [dish(f"Dish {n}", "rice") for n in range(5)], {"dishes": 5}, 0),
    ("four dishes, five expected", [dish(f"Dish {n}", "rice") for n in range(4)], {"dishes": 5}, 1),
    ("a cake", [dish("Chocolate birthday cake", "cocoa")], {"dish_words": ["cake"]}, 0),
    ("no cake", [dish("Fruit salad", "apple")], {"dish_words": ["cake"]}, 1),
    (
        "two leftovers missing",
        [dish("Fried rice", "cooked rice", "2 eggs")],
        {"ingredient_words": ["rice", "egg", "spinach", "pumpkin"]},
        2,
    ),
]


def main() -> None:
    cases = 0
    ok = 0
    for label, s, expected in GATE:
        got = bool(lost_constraints([s], WEEK))
        cases, ok = cases + 1, ok + (got == expected)
        print(f"{'ok   ' if got == expected else 'WRONG'} gate     {label}: {'lost' if got else 'kept'}")
    for label, d, allergies, expected in ALLERGY:
        hits = allergen_hits(d, allergies)
        cases, ok = cases + 1, ok + (bool(hits) == expected)
        print(f"{'ok   ' if bool(hits) == expected else 'WRONG'} allergen {label}: {hits or 'none found'}")
    for label, dishes, expect, expected in MENUS:
        missing = unmet(dishes, expect)
        cases, ok = cases + 1, ok + (len(missing) == expected)
        print(f"{'ok   ' if len(missing) == expected else 'WRONG'} menu     {label}: {missing or 'nothing missing'}")
    print(f"\n{ok} of {cases} cases as expected")


if __name__ == "__main__":
    main()
