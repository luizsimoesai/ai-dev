"""The handbook agent as a LangGraph graph: the steps and the state are explicit, and the approval is a node."""

import os

import httpx
import openrouter
from langchain.tools import tool
from langchain_core.messages import SystemMessage
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt

from handbook import MAX_MODEL_CALLS, PROVIDER, REASONING, SYSTEM, list_documents, propose_update, read_document


def run(model: str, request: str, http_client: httpx.Client) -> dict:
    llm = ChatOpenRouter(
        model=model,
        reasoning=REASONING,
        openrouter_provider=PROVIDER,
        client=openrouter.OpenRouter(api_key=os.environ["OPENROUTER_API_KEY"], client=http_client),
    )
    reads = [tool(list_documents), tool(read_document)]
    bound = llm.bind_tools([*reads, tool(propose_update)])

    def call_model(state: MessagesState) -> dict:
        return {"messages": [bound.invoke([SystemMessage(SYSTEM), *state["messages"]])]}

    def route(state: MessagesState) -> str:
        calls = state["messages"][-1].tool_calls
        if not calls:
            return END
        return "approve" if any(c["name"] == "propose_update" for c in calls) else "tools"

    def approve(state: MessagesState) -> dict:
        call = next(c for c in state["messages"][-1].tool_calls if c["name"] == "propose_update")
        interrupt(call["args"])  # pauses here; Command(resume=...) would continue (not done in this folder)
        return {}

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(reads))
    graph.add_node("approve", approve)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", route, ["tools", "approve", END])
    graph.add_edge("tools", "model")
    graph.add_edge("approve", END)
    app = graph.compile(checkpointer=InMemorySaver())
    # each model call and each tools run is one step, so 2 * MAX_MODEL_CALLS steps allow MAX_MODEL_CALLS model calls
    config = {"configurable": {"thread_id": "1"}, "recursion_limit": 2 * MAX_MODEL_CALLS}
    try:
        result = app.invoke({"messages": [{"role": "user", "content": request}]}, config)
    except GraphRecursionError:
        return {"stop": "max_model_calls", "answer": "", "proposed": None}
    if result.get("__interrupt__"):
        return {"stop": "needs_approval", "answer": "", "proposed": result["__interrupt__"][0].value}
    return {"stop": "answer", "answer": result["messages"][-1].text, "proposed": None}
