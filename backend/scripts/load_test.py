"""Fires N concurrent requests at the API to measure throughput/latency under
concurrency. Use this to get a REAL number for concurrent-query capacity
instead of guessing.

Usage:
    python scripts/load_test.py --base-url http://localhost:8000 --concurrency 20 --requests 100

Note: every request costs real OpenAI API calls (1 embedding + 1 chat
completion). Start small (10-20 concurrency) before scaling up, both to
control cost and to see where your OpenAI rate limit or Lambda concurrency
limit actually caps out.
"""

import argparse
import asyncio
import statistics
import time

import httpx

QUESTION = "How many days of PTO do full-time employees accrue per year?"


async def one_request(client: httpx.AsyncClient, base_url: str) -> dict:
    start = time.perf_counter()
    try:
        resp = await client.post(f"{base_url}/query-sync", json={"question": QUESTION}, timeout=60)
        ok = resp.status_code == 200
    except Exception:
        ok = False
    return {"latency_ms": (time.perf_counter() - start) * 1000, "ok": ok}


async def run(base_url: str, concurrency: int, total_requests: int):
    semaphore = asyncio.Semaphore(concurrency)
    results = []

    async def bounded_request(client):
        async with semaphore:
            return await one_request(client, base_url)

    print(f"Firing {total_requests} requests at concurrency={concurrency} ...")
    start = time.perf_counter()

    async with httpx.AsyncClient() as client:
        tasks = [bounded_request(client) for _ in range(total_requests)]
        results = await asyncio.gather(*tasks)

    wall_time_s = time.perf_counter() - start
    ok_results = [r for r in results if r["ok"]]
    failures = len(results) - len(ok_results)
    latencies = sorted(r["latency_ms"] for r in ok_results)

    if not latencies:
        print("All requests failed. Is the API running and reachable?")
        return

    print("\n=== Load Test Summary ===")
    print(f"Concurrency: {concurrency}")
    print(f"Total requests: {total_requests}  (failures: {failures})")
    print(f"Wall time: {wall_time_s:.1f}s")
    print(f"Throughput: {len(ok_results) / wall_time_s:.2f} req/s")
    print(f"Avg latency: {statistics.mean(latencies):.0f}ms")
    print(f"P50 latency: {statistics.median(latencies):.0f}ms")
    print(f"P95 latency: {latencies[int(len(latencies) * 0.95) - 1]:.0f}ms")
    print(f"Max latency: {max(latencies):.0f}ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--requests", type=int, default=50)
    args = parser.parse_args()
    asyncio.run(run(args.base_url, args.concurrency, args.requests))
