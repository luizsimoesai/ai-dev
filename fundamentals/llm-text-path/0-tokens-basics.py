"""From a chat to numbers: the chat template joins the messages into one text, the tokenizer turns it into IDs."""

from transformers import AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)  # only the tokenizer: no model weights needed here

# 1. The conversation: a list of messages, each with a role
messages = [
    {"role": "system", "content": "You are a helpful assistant. Answer in one short sentence."},
    {"role": "user", "content": "What is the capital of Australia?"},
]

# 2. The chat template joins the messages into one text, with markers for who is speaking
text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
print(text)

# 3. The tokenizer cuts the text into pieces of its vocabulary, and each piece has an ID
ids = tokenizer(text).input_ids
pieces = [tokenizer.decode([token_id]) for token_id in ids]
print(f"{len(text)} characters became {len(ids)} tokens")
print("Pieces:", pieces)
print("IDs:   ", ids)

# 4. From here on, the model only sees the integers, and the IDs decode back to the same text
print("\nIDs decode back to the same text:", tokenizer.decode(ids) == text)

# 5. A common word is one token; a code like an order number splits into many
print("' order' ->", tokenizer(" order").input_ids)
print("'A-10432' ->", tokenizer("A-10432").input_ids)
