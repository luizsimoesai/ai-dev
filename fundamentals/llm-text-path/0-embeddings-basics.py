"""From IDs to vectors: each token ID opens one row of the embedding table, and close vectors mean similar use."""

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"  # small enough to run on a laptop, no API key
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32)  # float32: same numbers on every machine

# 1. An ID is only the token's position in the vocabulary: similar places, unrelated numbers
lisbon = tokenizer(" Lisbon").input_ids[0]  # the leading space is part of the token
madrid = tokenizer(" Madrid").input_ids[0]
pizza = tokenizer(" pizza").input_ids[0]
print("IDs:", {"' Lisbon'": lisbon, "' Madrid'": madrid, "' pizza'": pizza})

# 2. The embedding table: one row (vector) per token in the vocabulary
table = model.get_input_embeddings().weight.detach()
print("Table:", f"{table.shape[0]:,} rows x {table.shape[1]} numbers")

# 3. The first layer only looks up a row: the ID picks the vector
lisbon_vector = table[lisbon]
print("' Lisbon' vector, first 5 of its numbers:", [round(x, 3) for x in lisbon_vector[:5].tolist()])

# 4. Cosine similarity: close to 1 when two vectors point the same way, close to 0 when unrelated
similar = torch.nn.functional.cosine_similarity(lisbon_vector, table[madrid], dim=0)
unrelated = torch.nn.functional.cosine_similarity(lisbon_vector, table[pizza], dim=0)
print(f"\n' Lisbon' vs ' Madrid': {similar:.3f}")
print(f"' Lisbon' vs ' pizza':  {unrelated:.3f}")
