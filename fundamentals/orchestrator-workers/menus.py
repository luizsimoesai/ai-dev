"""The meal requests (data only), written before any run.

Each request has its text, as a family would write it, and its constraints as
a form would give them: the allergies, the diet and the time limit in minutes
(0 when there is none); gluten is a diet here (gluten_free), not an allergy,
so it has one place to go. The gate checks the orchestrator's plan against these
constraints. "expect" is what the final menu must have, also written before any
run: a number of dishes, words that must appear in some dish name, or words
that must appear in some dish's ingredients.
"""

REQUESTS = {
    "weeknights": {
        "text": (
            "Plan dinners from Monday to Friday for a family of three. We all eat vegetarian. "
            "Our son is allergic to tree nuts. Weeknight dinners must take 30 minutes or less."
        ),
        "allergies": ["tree_nuts"],
        "diet": "vegetarian",
        "max_minutes": 30,
        "expect": {"dishes": 5},
    },
    "birthday": {
        "text": (
            "Plan a Saturday lunch for ten children turning 8, with a birthday cake. One child can't eat gluten, "
            "so everything must be gluten-free. There is no time limit; the cake can be made the day before."
        ),
        "allergies": [],
        "diet": "gluten_free",
        "max_minutes": 0,
        "expect": {"dish_words": ["cake"]},
    },
    "leftovers": {
        "text": (
            "I have cooked rice, a bag of spinach, six eggs and half a pumpkin that must be used up by Friday. "
            "Plan meals that use all of them. Nothing over 40 minutes. I'm allergic to peanuts."
        ),
        "allergies": ["peanuts"],
        "diet": "none",
        "max_minutes": 40,
        "expect": {"ingredient_words": ["rice", "spinach", "egg", "pumpkin"]},
    },
}
