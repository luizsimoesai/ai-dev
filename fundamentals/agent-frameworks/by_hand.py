"""The handbook agent by hand: the tool-calling loop of fundamentals/agent-loop, with the openai SDK."""

import json
import os

import httpx
from openai import OpenAI

from handbook import MAX_MODEL_CALLS, PROVIDER, REASONING, SYSTEM, list_documents, propose_update, read_document


def schema(name: str, description: str, params: dict) -> dict:
    parameters = {"type": "object", "properties": params, "required": list(params)}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


TOOLS = [
    schema("list_documents", list_documents.__doc__, {}),
    schema("read_document", read_document.__doc__, {"name": {"type": "string"}}),
    schema("propose_update", propose_update.__doc__, {"document": {"type": "string"}, "change": {"type": "string"}}),
]
READS = {"list_documents": list_documents, "read_document": read_document}


def run(model: str, request: str, http_client: httpx.Client) -> dict:
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"], http_client=http_client
    )
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": request}]
    for _ in range(MAX_MODEL_CALLS):
        reply = (
            client.chat.completions.create(
                model=model, messages=messages, tools=TOOLS, extra_body={"reasoning": REASONING, "provider": PROVIDER}
            )
            .choices[0]
            .message
        )
        if not reply.tool_calls:
            return {"stop": "answer", "answer": reply.content or "", "proposed": None}
        calls = [{"id": c.id, "type": "function", "function": c.function.model_dump()} for c in reply.tool_calls]
        messages.append({"role": "assistant", "content": reply.content, "tool_calls": calls})
        for call in reply.tool_calls:
            args = json.loads(call.function.arguments)
            if call.function.name == "propose_update":  # a write: only proposed, the loop stops for approval
                return {"stop": "needs_approval", "answer": "", "proposed": args}
            result = READS[call.function.name](**args)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    return {"stop": "max_model_calls", "answer": "", "proposed": None}
