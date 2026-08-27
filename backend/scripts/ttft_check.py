"""Measures time-to-first-token (TTFT) on the streaming /query endpoint,
as distinct from full-response latency measured by benchmark.py."""

import json
import time

import httpx

QUESTIONS = [
    "How many days of PTO do full-time employees accrue per year?",
    "What is the API rate limit for the Pro tier?",
    "Where is Nimbusly's headquarters located?",
    "How long are OAuth access tokens valid for?",
    "What encryption standard is required for data at rest classified as Restricted?",
]

BASE_URL = "http://localhost:8124"

for q in QUESTIONS:
    start = time.perf_counter()
    ttft = None
    with httpx.stream("POST", f"{BASE_URL}/query", json={"question": q}, timeout=60) as resp:
        for line in resp.iter_lines():
            if not line.strip():
                continue
            event = json.loads(line)
            if event["type"] == "token" and ttft is None:
                ttft = (time.perf_counter() - start) * 1000
                break
    print(f"TTFT={ttft:.0f}ms  {q}")
