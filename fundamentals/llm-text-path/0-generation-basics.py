"""One token at a time: the model scores every token, the code picks one, appends it and runs the model again."""

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"  # small enough to run on a laptop, no API key
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32)  # float32: same numbers on every machine

# 1. The input: the chat messages become one text, and the text becomes token IDs
messages = [
    {"role": "system", "content": "You are a helpful assistant. Answer in one short sentence."},
    {"role": "user", "content": "What is the capital of Australia?"},
]
chat = tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True)
ids = chat.input_ids
prompt_length = ids.shape[1]
end_token = tokenizer.convert_tokens_to_ids("<|im_end|>")  # the token that closes a chat turn

# 2. The loop: each pass through the model adds one token
for step in range(1, 21):  # at most 20 new tokens, in case the end token never comes
    # 2a. One pass: a score (logit) for every token in the vocabulary, read at the last position
    with torch.no_grad():
        logits = model(ids).logits[0, -1]

    # 2b. Softmax turns the scores into probabilities that add up to 100%
    probabilities = torch.softmax(logits, dim=-1)

    # 2c. Greedy decoding: pick the most likely token
    next_id = int(torch.argmax(probabilities))
    print(f"step {step:2}: input {ids.shape[1]} tokens -> {tokenizer.decode(next_id)!r} ({probabilities[next_id]:.0%})")

    # 2d. The program, not the model, decides to stop
    if next_id == end_token:
        break

    # 2e. The chosen token joins the input, and the next pass reads it as context
    ids = torch.cat([ids, torch.tensor([[next_id]])], dim=1)

# 3. The answer is every token added after the prompt
print("\nAnswer:", tokenizer.decode(ids[0, prompt_length:]))
