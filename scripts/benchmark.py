"""Phase 5 — how fast is the engine, and where does the time go?

    python scripts/benchmark.py MESSAGE_FILE ORDERBOOK_FILE [--profile]

Measures, with validation switched off so only engine work is timed:
  throughput  messages per second over the whole day (best of 3 runs)
  latency     time per engine action: median, 99th percentile, max
  hot spots   cProfile's top functions by own time (--profile)

Writes results/benchmark.md. Always record the machine: numbers from a
laptop on battery and a desktop are not comparable.
"""
import argparse
import cProfile
import platform
import pstats
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data.lobster import load_messages, load_orderbook   # noqa: E402
from data.replay import Replayer                         # noqa: E402


def replay_once(msgs, book, latencies=None):
    r = Replayer(msgs, book)
    r.seed_from_row(book[0])
    t0 = time.perf_counter()
    r.run(start=1, validate=False, latencies=latencies)
    return time.perf_counter() - t0, r.stats.messages


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("messages")
    ap.add_argument("orderbook")
    ap.add_argument("--profile", action="store_true")
    a = ap.parse_args()
    msgs, book = load_messages(a.messages), load_orderbook(a.orderbook)

    runs = [replay_once(msgs, book) for _ in range(3)]
    seconds, n = min(runs)
    lat = []
    replay_once(msgs, book, lat)

    machine = f"{platform.processor() or platform.machine()}, Python {platform.python_version()}, {platform.system()}"
    report = [
        "# Benchmark",
        "",
        f"Data: `{Path(a.messages).name}` ({n:,} messages). Machine: {machine}.",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Throughput (best of 3) | {n / seconds:,.0f} messages/s |",
        f"| Latency, median | {statistics.median(lat) / 1000:.2f} µs |",
        f"| Latency, 99th percentile | {percentile(lat, 0.99) / 1000:.2f} µs |",
        f"| Latency, max | {max(lat) / 1000:.1f} µs |",
    ]

    if a.profile:
        prof = cProfile.Profile()
        prof.enable(); replay_once(msgs, book); prof.disable()
        out = ROOT / "results" / "profile.txt"
        out.parent.mkdir(exist_ok=True)
        with open(out, "w") as f:
            pstats.Stats(prof, stream=f).sort_stats("tottime").print_stats(15)
        report += ["", "Top functions by own time: see `results/profile.txt`."]

    text = "\n".join(report) + "\n"
    print(text)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "benchmark.md").write_text(text)


if __name__ == "__main__":
    main()
