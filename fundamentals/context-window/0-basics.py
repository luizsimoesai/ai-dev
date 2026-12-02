"""What fills the context window: count the tokens of each part of a request and check that it fits."""

from contract import QUESTIONS, build  # the synthetic contract and its questions (data only)
from transformers import AutoConfig, AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)  # only the tokenizer and the config: no model weights needed
window = AutoConfig.from_pretrained(MODEL_ID).max_position_embeddings  # the most tokens the model can read at once
ANSWER_ROOM = 500  # tokens kept free for the answer, which also lives in the window
print(f"{MODEL_ID}: context window of {window:,} tokens")


def count(text: str) -> int:
    """How many tokens a text takes in this model's vocabulary."""
    return len(tokenizer(text).input_ids)


# 1. The parts of one request: instructions, a 160-clause contract and a question
system = "You are a contracts assistant. Answer only from the contract."
contract, _ = build(160)
question = QUESTIONS["needle"]
print(f"\nSystem prompt: {count(system):>6,} tokens")
print(f"Contract:      {count(contract):>6,} tokens")
print(f"Question:      {count(question):>6,} tokens")

# 2. The whole request, after the chat template adds its markers
messages = [{"role": "system", "content": system}, {"role": "user", "content": f"{contract}\n\n{question}"}]
request = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
used = count(request)
print(f"Whole request: {used:>6,} tokens, {used / window:.0%} of the window")

# 3. Does it fit, with room left for the answer?
print("Fits with room for the answer:", used + ANSWER_ROOM <= window)

# 4. A contract four times longer: same question, many more tokens
long_contract, _ = build(640)
long_messages = [{"role": "system", "content": system}, {"role": "user", "content": f"{long_contract}\n\n{question}"}]
long_used = count(tokenizer.apply_chat_template(long_messages, add_generation_prompt=True, tokenize=False))
print(f"\n640 clauses: {long_used:,} tokens, {long_used / window:.0%} of the window")
print("Fits with room for the answer:", long_used + ANSWER_ROOM <= window)
