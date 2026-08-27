"""Runs the QA test set against a live API, grades each answer with an LLM
judge, and reports accuracy + latency stats.

Usage:
    python scripts/benchmark.py [--base-url http://localhost:8000]

Requires OPENAI_API_KEY in the environment (used for the judge model, and
implicitly by the API server itself for generation).
"""

import argparse
import json
import statistics
import time
from pathlib import Path

import httpx
from openai import OpenAI

JUDGE_MODEL = "gpt-4o-mini"
TESTSET_PATH = Path(__file__).parent / "qa_testset.json"
RESULTS_PATH = Path(__file__).parent / "benchmark_results.json"

JUDGE_PROMPT = """You are grading a Q&A system's answer for factual correctness.

Question: {question}
Expected answer (ground truth): {expected}
Model's answer: {actual}

Does the model's answer contain the key fact(s) from the expected answer, \
even if worded differently? Respond with exactly one word: CORRECT or INCORRECT."""


def grade(client: OpenAI, question: str, expected: str, actual: str) -> bool:
    resp = client.chat.completions.create(
        model=JUDGE_MODEL,
        messages=[
            {
                "role": "user",
                "content": JUDGE_PROMPT.format(question=question, expected=expected, actual=actual),
            }
        ],
        temperature=0,
        max_tokens=5,
    )
    verdict = resp.choices[0].message.content.strip().upper()
    return verdict.startswith("CORRECT")


def run(base_url: str):
    testset = json.loads(TESTSET_PATH.read_text())
    client = OpenAI()
    results = []

    print(f"Running {len(testset)} queries against {base_url} ...\n")

    for i, item in enumerate(testset, 1):
        start = time.perf_counter()
        resp = httpx.post(f"{base_url}/query-sync", json={"question": item["question"]}, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        latency_ms = (time.perf_counter() - start) * 1000

        correct = grade(client, item["question"], item["expected_answer"], data["answer"])

        results.append(
            {
                "question": item["question"],
                "expected": item["expected_answer"],
                "actual": data["answer"],
                "latency_ms": round(latency_ms, 1),
                "correct": correct,
            }
        )

        status = "PASS" if correct else "FAIL"
        print(f"[{i}/{len(testset)}] {status}  ({latency_ms:.0f}ms)  {item['question']}")

    accuracy = sum(r["correct"] for r in results) / len(results) * 100
    latencies = sorted(r["latency_ms"] for r in results)
    p50 = statistics.median(latencies)
    p95 = latencies[int(len(latencies) * 0.95) - 1]
    avg = statistics.mean(latencies)

    summary = {
        "num_queries": len(results),
        "accuracy_pct": round(accuracy, 1),
        "avg_latency_ms": round(avg, 1),
        "p50_latency_ms": round(p50, 1),
        "p95_latency_ms": round(p95, 1),
    }

    RESULTS_PATH.write_text(json.dumps({"summary": summary, "results": results}, indent=2))

    print("\n=== Summary ===")
    for k, v in summary.items():
        print(f"{k}: {v}")
    print(f"\nFull results written to {RESULTS_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()
    run(args.base_url)
