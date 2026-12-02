"""Temperature, top-k and top-p on one next token: reshape the probabilities, cut the candidates, then draw."""

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"  # small enough to run on a laptop, no API key
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32)  # float32: same numbers on every machine

# 1. The input: a request with many good answers
question = "Suggest one unusual thing to do on a rainy afternoon in Lisbon. Reply in one sentence."
messages = [
    {"role": "system", "content": "You are a helpful travel assistant."},
    {"role": "user", "content": question},
]
chat = tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True)
ids = chat.input_ids

# 2. One pass: a score (logit) for every token in the vocabulary, for the first token of the answer
with torch.no_grad():
    logits = model(ids).logits[0, -1].double()  # float64, so the small probabilities add up exactly


def favorites(probabilities: torch.Tensor) -> str:
    """The three most likely tokens and their probabilities."""
    top = torch.topk(probabilities, 3)
    return ", ".join(f"{tokenizer.decode(i)!r} {p:.0%}" for p, i in zip(top.values, top.indices, strict=True))


# 3. Temperature divides the logits before the softmax: same order, different spread
print("temperature=0.2:", favorites(torch.softmax(logits / 0.2, dim=-1)))
print("temperature=0.7:", favorites(torch.softmax(logits / 0.7, dim=-1)))
print("temperature=1.5:", favorites(torch.softmax(logits / 1.5, dim=-1)))
probabilities = torch.softmax(logits / 0.7, dim=-1)  # the steps below use temperature=0.7

# 4. Top-k keeps a fixed number of candidates, the k most likely
top_k = torch.topk(probabilities, 50)
print(f"\ntop_k=50 keeps 50 candidates, holding {top_k.values.sum():.0%} of the probability")

# 5. Top-p keeps the most likely candidates until their sum reaches p
sorted_probabilities, sorted_ids = torch.sort(probabilities, descending=True)
# for each candidate, the sum of all the candidates above it
sum_before = torch.cumsum(sorted_probabilities, dim=0) - sorted_probabilities
keep = sum_before < 0.9  # top_p=0.9
print(f"top_p=0.9 keeps {int(keep.sum())} candidates")

# 6. The draw: renormalize the kept candidates to 100% and pick one at random (fixed seed, same draw every run)
kept = sorted_probabilities[keep] / sorted_probabilities[keep].sum()
torch.manual_seed(7)
choice = sorted_ids[keep][torch.multinomial(kept, num_samples=1)]
print("\nDrawn first token:", repr(tokenizer.decode(choice)))
