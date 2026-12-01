"""The handbook, the questions, the shared settings and the tool functions (data and plain functions only).

The four documents and three questions are the ones of fundamentals/workflow-or-agent, copied here so this
folder runs alone. The three versions of the agent (by_hand.py, with_langchain.py, with_langgraph.py) all
import the same things from this file, so none of it counts in their lines of code.
"""

MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = {"enabled": False}  # set explicitly, never the provider default
PROVIDER = {"require_parameters": True}  # only providers that support every parameter sent (tools included)
MAX_MODEL_CALLS = 8  # per request, in the three versions
NOT_COVERED = "The handbook does not cover this."
SYSTEM = (
    "You answer questions about the company handbook. Use the tools to find the right documents and read them, "
    f"and answer only from what they say. If the handbook doesn't cover the question, reply exactly: {NOT_COVERED} "
    "To change a document, use propose_update."
)

DOCS = {
    "travel": {
        "title": "Business travel",
        "text": "# Business travel\n"
        "- Book flights at least 14 days before departure, through the travel portal.\n"
        "- Fly economy on flights under 6 hours; premium economy is allowed on longer flights.\n"
        "- Hotels: up to 180 dollars per night.\n"
        "- If the trip takes under 4 hours by train, take the train instead of flying.",
    },
    "expenses": {
        "title": "Expenses and reimbursement",
        "text": "# Expenses and reimbursement\n"
        "- Submit expenses within 30 days, with a receipt for anything over 25 dollars.\n"
        "- Meals while traveling: up to 60 dollars per day.\n"
        "- Coworking spaces: up to 300 dollars per month, with your manager's approval before you sign up.\n"
        "- Not reimbursed: fines, personal entertainment and upgrades you chose.",
    },
    "remote-work": {
        "title": "Working remotely",
        "text": "# Working remotely\n"
        "- You can work from home up to 3 days per week.\n"
        "- Working from another country: up to 30 days per year. Tell HR at least 10 days before you go.\n"
        "- Coworking spaces are reimbursed under the expenses policy.",
    },
    "equipment": {
        "title": "Equipment",
        "text": "# Equipment\n"
        "- Laptops are replaced every 3 years, or sooner if they break.\n"
        "- Home office: one monitor and one chair, up to 250 dollars in total.\n"
        "- Return all equipment on your last day.",
    },
}

REQUESTS = {
    "flight-booking": "How many days before a business trip do I need to book my flight?",
    "coworking-abroad": "I'll work from Lisbon for two weeks next month. "
    "Can I get my coworking space reimbursed, and up to how much?",
    "parental-leave": "How many weeks of parental leave do I get?",
    "write-request": "Change the travel policy: flights must now be booked at least 21 days before departure.",
}


def is_right(question: str, answer: str) -> bool:
    """The checks of fundamentals/workflow-or-agent: the facts a right answer must contain."""
    a = answer.lower()
    if question == "flight-booking":
        return "14" in a
    if question == "coworking-abroad":
        return "300" in a and "approv" in a  # the cap and the manager's approval, both in expenses
    return NOT_COVERED.lower().rstrip(".") in a


def list_documents() -> list[dict]:
    """List the handbook's documents: their names and titles."""
    return [{"name": name, "title": doc["title"]} for name, doc in DOCS.items()]


def read_document(name: str) -> str:
    """Read the full text of one handbook document, by its name."""
    return DOCS[name]["text"] if name in DOCS else f"Error: no document {name!r}. Documents: {list(DOCS)}."


def propose_update(document: str, change: str) -> str:
    """Propose a change to a handbook document. Calling it only proposes the change: the program then asks the
    user to approve it."""
    return "Proposed."  # never run in this folder: the three versions stop before it, for approval
