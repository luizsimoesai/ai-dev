"""Inference leaves the weights alone; training changes them: a weights fingerprint before and after each one."""

import hashlib

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"  # small enough to run on a laptop, no API key
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32)  # float32: same numbers on every machine
SYSTEM = "You are a customer support assistant for an online store. Be brief."


def prompt_ids(question: str) -> torch.Tensor:
    """The system message and one question, as token IDs ready for the model."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    chat = tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True)
    return chat.input_ids


def ask(question: str) -> str:
    """Inference: greedy answer, up to 20 new tokens."""
    ids = prompt_ids(question)
    output = model.generate(ids, max_new_tokens=20, do_sample=False)
    return tokenizer.decode(output[0, ids.shape[1] :])


def fingerprint() -> str:
    """A short hash of every weight: the same hash means not a single number changed."""
    digest = hashlib.sha256()
    for weight in model.parameters():
        digest.update(weight.detach().numpy().tobytes())
    return digest.hexdigest()[:12]


# 1. Inference: answer a question, and check the weights before and after
question = "How many days do I have to return a damaged item?"
before = fingerprint()
print("Before training:", repr(ask(question)))
print("Weights fingerprint before and after answering:", before, fingerprint())

# 2. One training example: the question and the answer we want; only the answer counts in the loss
target = "You have 45 days to return a damaged item for a full refund.<|im_end|>"
prompt = prompt_ids(question)
answer = tokenizer(target, return_tensors="pt").input_ids
ids = torch.cat([prompt, answer], dim=1)
labels = torch.cat([torch.full_like(prompt, -100), answer], dim=1)  # -100: ignore these positions

# 3. Training: measure the error (loss), find which way each weight should move, move all of them a little
optimizer = torch.optim.SGD(model.parameters(), lr=1e-3)
for step in range(6):
    loss = model(ids, labels=labels).loss
    loss.backward()  # the direction for every weight
    optimizer.step()  # move every weight a little
    optimizer.zero_grad()  # clear the directions before the next step
    print(f"step {step}: loss {loss.item():.3f}")

# 4. After training: the weights changed, and so did the answers, including one that wasn't trained
print("\nWeights fingerprint after training:", fingerprint())
print("After training:", repr(ask(question)))
print("Not trained:   ", repr(ask("How many days does shipping take?")))
