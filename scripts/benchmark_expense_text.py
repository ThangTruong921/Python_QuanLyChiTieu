"""Benchmark don gian: 20 request dong thoi (CCU 20) toi /api/v1/expenses/analyze-text.

Chay: python scripts/benchmark_expense_text.py [--rounds N]

Dung httpx.AsyncClient voi ASGITransport de goi thang vao app (khong qua
network that), do dung thoi gian xu ly cua FastAPI + parser service.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time
import uuid

import httpx

from app.main import app

SAMPLE_TEXTS = [
    "chuyển tiền ăn 100k",
    "ăn sáng 35k",
    "đi chợ hết 450.000",
    "mua thuốc 250 nghìn",
    "đi khám hết 1tr2",
    "đóng học cho con 3tr5",
    "mua sữa cho con 300k",
    "trả tiền điện tháng này 1 triệu 250",
    "đóng tiền mạng 300k",
    "mua nước uống 50k",
    "mua nồi cơm điện 1tr2",
    "tiền nhà tháng này 5tr",
    "mua 2 hộp sữa 100k",
    "mua bỉm và sữa cho bé 500k",
    "đóng tiền nước 250k",
    "mua nước ngọt 120k",
    "mua đồ chơi cho con 450k",
    "35k",
    "mua đồ hết nhiều tiền",
    "ăn sáng 35k và cà phê 25k",
]

CONCURRENT_USERS = 20


async def _one_request(client: httpx.AsyncClient, text: str) -> float:
    payload = {"request_id": str(uuid.uuid4()), "text": text}
    start = time.perf_counter()
    response = await client.post("/api/v1/expenses/analyze-text", json=payload)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.raise_for_status()
    return elapsed_ms


async def run_benchmark(rounds: int) -> list[float]:
    transport = httpx.ASGITransport(app=app)
    latencies: list[float] = []
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # "khoi dong" 1 request de trigger lifespan/JIT cache trươc khi do.
        await _one_request(client, SAMPLE_TEXTS[0])

        for _ in range(rounds):
            tasks = [
                _one_request(client, SAMPLE_TEXTS[i % len(SAMPLE_TEXTS)])
                for i in range(CONCURRENT_USERS)
            ]
            latencies.extend(await asyncio.gather(*tasks))
    return latencies


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = min(len(sorted_values) - 1, int(len(sorted_values) * pct))
    return sorted_values[index]


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()

    latencies = await run_benchmark(args.rounds)

    total_requests = len(latencies)
    print(f"Total requests: {total_requests} (CCU={CONCURRENT_USERS}, rounds={args.rounds})")
    print(f"Min:    {min(latencies):.2f} ms")
    print(f"Mean:   {statistics.mean(latencies):.2f} ms")
    print(f"P50:    {percentile(latencies, 0.50):.2f} ms")
    print(f"P95:    {percentile(latencies, 0.95):.2f} ms")
    print(f"P99:    {percentile(latencies, 0.99):.2f} ms")
    print(f"Max:    {max(latencies):.2f} ms")


if __name__ == "__main__":
    asyncio.run(main())
