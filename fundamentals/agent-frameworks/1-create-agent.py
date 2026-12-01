"""The lesson: the handbook agent with LangChain's create_agent, in a straight line, on one model.

You write the tools and the system prompt; create_agent runs the loop of fundamentals/agent-loop for you
(call the model, run the tools it asks for, send the results back, until it answers). The script then
prints every message of the run, to show the loop that create_agent ran.
"""

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_openrouter import ChatOpenRouter

from handbook import DOCS  # data only: the four documents of the fictional handbook

load_dotenv()
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"enabled": False}  # reasoning off, set explicitly
model = ChatOpenRouter(model=MODEL, reasoning=NO_REASONING, openrouter_provider={"require_parameters": True})

SYSTEM = (
    "You answer questions about the company handbook. Use the tools to find the right documents and read them, "
    "and answer only from what they say. If the handbook doesn't cover the question, reply exactly: "
    "The handbook does not cover this."
)


# 1. The tools: plain functions. @tool turns the signature and the docstring into the schema the model sees.
@tool
def list_documents() -> list[dict]:
    """List the handbook's documents: their names and titles."""
    return [{"name": name, "title": doc["title"]} for name, doc in DOCS.items()]


@tool
def read_document(name: str) -> str:
    """Read the full text of one handbook document, by its name."""
    return DOCS[name]["text"] if name in DOCS else f"Error: no document {name!r}. Documents: {list(DOCS)}."


# 2. The agent: the model, the tools and the system prompt. The loop is inside create_agent.
agent = create_agent(model, tools=[list_documents, read_document], system_prompt=SYSTEM)

# 3. One question; invoke() runs the loop until the model answers without a tool call.
question = (
    "I'll work from Lisbon for two weeks next month. Can I get my coworking space reimbursed, and up to how much?"
)
result = agent.invoke({"messages": [{"role": "user", "content": question}]})

# 4. Every message of the run: the loop create_agent ran, step by step.
for message in result["messages"]:
    calls = [f"{c['name']}({c['args']})" for c in getattr(message, "tool_calls", [])]
    print(f"{message.type:<6} {', '.join(calls) or message.text[:110]!r}")
model_calls = sum(m.type == "ai" for m in result["messages"])
print(f"\n{model_calls} model calls. Answer:\n{result['messages'][-1].text}")
