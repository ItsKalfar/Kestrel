"""SAG-9: exact per-event face search without a vector database.

Synthetic unit vectors only (no real faces). Measures, per event size:
cold load of an fp16 .npy file (disk, or a presigned R2 URL), warm search
with the matrix kept as fp16 or upcast to fp32 on load, and RAM per event.

    uv run --package kestrel-bench python -m kestrel_bench.search_spike
    uv run --package kestrel-bench python -m kestrel_bench.search_spike --save DIR
    uv run --package kestrel-bench python -m kestrel_bench.search_spike --url URL
"""

import argparse
import io
import statistics
import tempfile
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

import numpy as np

DIM = 512  # widest shortlisted model (AdaFace R100); SFace is 128
SIZES = (5_000, 20_000, 50_000)
SELFIES = 3  # query vectors per guest
RUNS = 50


def make_event(n: int, dim: int = DIM, seed: int = 0) -> np.ndarray:
    """n random unit vectors, stored as fp16 like the R2 files."""
    x = np.random.default_rng(seed).standard_normal((n, dim), dtype=np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    return x.astype(np.float16)


def search(event: np.ndarray, queries: np.ndarray, threshold: float = 0.4) -> np.ndarray:
    """Faces whose best cosine similarity to any query reaches threshold, best first."""
    scores = (event @ queries.astype(event.dtype).T).max(axis=1)
    hits = np.flatnonzero(scores >= threshold)
    return hits[np.argsort(-scores[hits], kind="stable")]


def timed(fn: Callable[[], object], runs: int = RUNS) -> tuple[float, float]:
    """Median and p95 wall time in ms."""
    ms = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        ms.append((time.perf_counter() - t) * 1000)
    return statistics.median(ms), statistics.quantiles(ms, n=20)[-1]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path, help="write the synthetic .npy files here (to upload to R2)")
    p.add_argument("--url", action="append", default=[], help="presigned URL of an uploaded .npy; repeatable")
    args = p.parse_args()

    if args.save:
        args.save.mkdir(parents=True, exist_ok=True)
        for n in SIZES:
            np.save(args.save / f"event-{n}.npy", make_event(n))
        print(f"wrote {len(SIZES)} files to {args.save}")
        return

    for url in args.url:
        t = time.perf_counter()
        body = urllib.request.urlopen(url).read()
        got = time.perf_counter()
        m = np.load(io.BytesIO(body)).astype(np.float32)
        done = time.perf_counter()
        print(f"R2 {m.shape[0]} faces, {len(body) / 1e6:.1f} MB: "
              f"download {(got - t) * 1000:.0f} ms, parse+upcast {(done - got) * 1000:.0f} ms")
    if args.url:
        return

    q = make_event(SELFIES, seed=1).astype(np.float32)
    print("| faces | MB fp16 | MB fp32 | cold load fp16 / +upcast (ms) | warm fp16 p50/p95 (ms) "
          "| warm fp16, upcast per query p50/p95 (ms) | warm fp32 p50/p95 (ms) |")
    print("| -- | -- | -- | -- | -- | -- | -- |")
    with tempfile.TemporaryDirectory() as tmp:
        for n in SIZES:
            path = Path(tmp) / f"{n}.npy"
            np.save(path, make_event(n))
            load16, _ = timed(lambda p=path: np.load(p), runs=10)
            load32, _ = timed(lambda p=path: np.load(p).astype(np.float32), runs=10)
            e16 = np.load(path)
            e32 = e16.astype(np.float32)
            w16 = timed(lambda e=e16: search(e, q), runs=10)
            wup = timed(lambda e=e16: search(e.astype(np.float32), q))
            w32 = timed(lambda e=e32: search(e, q))
            print(f"| {n:,} | {e16.nbytes / 1e6:.1f} | {e32.nbytes / 1e6:.1f} | {load16:.1f} / {load32:.1f} "
                  f"| {w16[0]:.1f} / {w16[1]:.1f} | {wup[0]:.2f} / {wup[1]:.2f} | {w32[0]:.2f} / {w32[1]:.2f} |")


if __name__ == "__main__":
    main()
