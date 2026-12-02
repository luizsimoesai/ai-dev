"""A stack of blocks: the vectors go through 24 blocks with the same shape, and the last one becomes the next token."""

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"  # small enough to run on a laptop, no API key
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32)  # float32: same numbers on every machine

# 1. The model's layout: how many blocks, attention heads per block, and numbers per vector
config = model.config
print("Blocks:", config.num_hidden_layers)
print("Attention heads per block:", config.num_attention_heads)
print("Numbers per vector:", config.hidden_size)

# 2. The input: the lab question, as token IDs
messages = [
    {"role": "system", "content": "You are a helpful assistant. Answer in one short sentence."},
    {"role": "user", "content": "What is the capital of Australia?"},
]
chat = tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True)
ids = chat.input_ids

# 3. One pass, keeping the vectors that come out of every block
with torch.no_grad():
    output = model(ids, output_hidden_states=True)
states = output.hidden_states  # the embeddings, then one entry per block
print(f"\n{len(states)} sets of vectors: the embeddings plus one per block")

# 4. Every block returns the same shape it received: one vector per token
print("Shape of the embeddings:", tuple(states[0].shape), "(batch, tokens, numbers per vector)")
print("Shape after block 12:   ", tuple(states[12].shape))
print("Shape after block 24:   ", tuple(states[24].shape))

# 5. Only the vector at the last position becomes a score for every token: the next token
next_id = int(output.logits[0, -1].argmax())
print("\nMost likely next token:", repr(tokenizer.decode(next_id)))
