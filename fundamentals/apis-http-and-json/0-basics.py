"""Ask a weather service over HTTP, read its JSON, derive the yes/no in code, and let the model write the answer."""

import json
import os
import urllib.request

from dotenv import load_dotenv
from openai import OpenAI

from weather_service import start_service  # the fictional forecast API, on this computer

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default

# 1. Start the service in the background; the system picks a free port
base_url = start_service()

# 2. Build the request: base URL + resource path + query string
city, day = "lisbon", "2026-12-15"
url = f"{base_url}/cities/{city}/forecast?date={day}"
request = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
print("Request: GET", url)

# 3. Send it and read the response: status code, content type, body
with urllib.request.urlopen(request, timeout=5) as response:
    print("Status:", response.status, "| Content-Type:", response.headers["Content-Type"])
    body = response.read().decode()
print("Body:", body)

# 4. Parse the JSON and keep only the fields the question needs: the observed evidence
forecast = json.loads(body)
fields = ["city", "date", "precipitation_probability", "source"]
observed = {name: forecast[name] for name in fields if name in forecast}  # a missing field stays missing

# 5. The code derives the yes/no with an explicit rule; null or missing gives no verdict
RAIN_THRESHOLD = 50  # percent
probability = observed.get("precipitation_probability")
rain_likely = None if probability is None else probability >= RAIN_THRESHOLD
derived = {"rain_likely": rain_likely, "rule": f"precipitation_probability >= {RAIN_THRESHOLD}"}
evidence = {"observed": observed, "derived": derived}
print("Evidence:", json.dumps(evidence))

# 6. The model only writes the answer from the evidence
system = (
    "Answer the weather question using only the JSON evidence. 'observed' comes from the weather service; "
    "'derived' is the conclusion, computed by code: use it as is, do not recompute it. Write for the user: give "
    "the conclusion and cite the observed value (e.g. '80% chance of rain'), without field names or the rule. "
    "If a value is null or missing, say the service did not provide it. Mention the data source."
)
question = "Will it rain in Lisbon on 2026-12-15?"
messages = [
    {"role": "system", "content": system},
    {"role": "user", "content": f"Question: {question}\nEvidence: {json.dumps(evidence)}"},
]
answer = client.chat.completions.create(model=MODEL, messages=messages, max_tokens=200, extra_body=NO_REASONING)
print("Answer:", answer.choices[0].message.content)
