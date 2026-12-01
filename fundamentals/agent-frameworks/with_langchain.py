"""The handbook agent with LangChain's create_agent: the loop, the tool schemas and the approval come ready."""

import os

import httpx
import openrouter
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ModelCallLimitMiddleware
from langchain.tools import tool
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.memory import InMemorySaver

from handbook import MAX_MODEL_CALLS, PROVIDER, REASONING, SYSTEM, list_documents, propose_update, read_document


def run(model: str, request: str, http_client: httpx.Client) -> dict:
    llm = ChatOpenRouter(
        model=model,
        reasoning=REASONING,
        openrouter_provider=PROVIDER,
        client=openrouter.OpenRouter(api_key=os.environ["OPENROUTER_API_KEY"], client=http_client),
    )
    agent = create_agent(
        llm,
        tools=[tool(list_documents), tool(read_document), tool(propose_update)],
        system_prompt=SYSTEM,
        middleware=[
            HumanInTheLoopMiddleware(interrupt_on={"propose_update": True}),  # a write stops for approval
            ModelCallLimitMiddleware(run_limit=MAX_MODEL_CALLS),
        ],
        checkpointer=InMemorySaver(),  # the approval pause needs one
    )
    result = agent.invoke({"messages": [{"role": "user", "content": request}]}, {"configurable": {"thread_id": "1"}})
    if result.get("__interrupt__"):
        proposed = result["__interrupt__"][0].value["action_requests"][0]["args"]
        return {"stop": "needs_approval", "answer": "", "proposed": proposed}
    return {"stop": "answer", "answer": result["messages"][-1].text, "proposed": None}
