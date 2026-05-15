import argparse
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import urlopen


def hit(url):
    start = time.perf_counter()
    with urlopen(url, timeout=10) as response:
        response.read()
        status = response.status
    return status, time.perf_counter() - start


def main():
    parser = argparse.ArgumentParser(description="Simple concurrent smoke load test for the Flask rental system.")
    parser.add_argument("--url", default="http://127.0.0.1:5000/listings")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--workers", type=int, default=20)
    args = parser.parse_args()
    durations = []
    failures = 0
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(hit, args.url) for _ in range(args.requests)]
        for future in as_completed(futures):
            try:
                status, duration = future.result()
                durations.append(duration)
                if status >= 400:
                    failures += 1
            except Exception:
                failures += 1
    total = time.perf_counter() - started
    print(f"requests={args.requests}")
    print(f"workers={args.workers}")
    print(f"failures={failures}")
    print(f"total_seconds={total:.3f}")
    if durations:
        print(f"avg_seconds={statistics.mean(durations):.3f}")
        print(f"p95_seconds={statistics.quantiles(durations, n=20)[-1]:.3f}" if len(durations) >= 20 else f"max_seconds={max(durations):.3f}")


if __name__ == "__main__":
    main()
