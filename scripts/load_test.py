import asyncio, httpx, time

SEM = asyncio.Semaphore(10) # 最多10个并发

async def single_request(client: httpx.AsyncClient, i: int) -> float | None:
    async with SEM:
        try:
            start = time.time()
            res = await client.post(
                "http://127.0.0.1:8000/chat",
                json={
                    "session_id": f"load_{i}",
                    "messages": [{"role": "user", "content": "render an introduction by yourself"}],
                },
                timeout=httpx.Timeout(30.0, connect=10.0),
            )
            elapsed = time.time() - start
            if res.status_code != 200:
                print(f"[{i}] is not 200: {res.status_code}")
                return None

            return elapsed * 1000 # ms

        except Exception as e:
            print(f"[{i}] Exception: {type(e).__name__}: {e}")
            return None

async def main():
    async with httpx.AsyncClient() as client:
        task = [single_request(client, i) for i in range(20)] # 20 request, 10 async

        start = time.time()
        results = await asyncio.gather(*tasks)
        total = time.time() - start
        latencies = [r for r in results if r is not None]

        if latencies:
            latencies.sort()
            print(f"sucess: {len(latencies)} / 20")
            print(f"total: {total:.2f}s")
            print(f"average_delay: {sum(latencies) / len(latencies):.0f}ms")
            print(f"P99 delay: {latencies[min(int(len(latencies) * 0.99), len(latencies) - 1)]:.0f}ms")

        else:
            print("all fail, weather check backend is running or not")


if __name__ == "__main__":
    asyncio.run(main())

