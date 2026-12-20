"""Time the search embedder (fastembed, ONNX) on generated chunks: model load, chunks per second per batch size, RSS.

Run with the app's bundled packages. Chunks are public-domain text (Caesar, De bello Gallico I.1) cut to ~120 words.
Prints one JSON object.

    python -I scripts/perf/embed_speed.py <app_packages> <cache_dir> <chunks> [model]
"""
from __future__ import annotations

import json
import sys
import time

TEXT = ("Gallia est omnis divisa in partes tres, quarum unam incolunt Belgae, aliam Aquitani, tertiam qui ipsorum "
        "lingua Celtae, nostra Galli appellantur. Hi omnes lingua, institutis, legibus inter se differunt. ")


def main() -> None:
    app_packages, cache, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    model_name = sys.argv[4] if len(sys.argv) > 4 else "intfloat/multilingual-e5-large"
    sys.path[:0] = [app_packages]
    import psutil
    from fastembed import TextEmbedding

    rss = lambda: round(psutil.Process().memory_info().rss / 2**20)  # noqa: E731
    out: dict = {"model": model_name, "chunks": n, "rss_start_mb": rss()}
    t = time.perf_counter()
    model = TextEmbedding(model_name=model_name, cache_dir=cache)
    out["model_load_s"] = round(time.perf_counter() - t, 2)
    out["rss_after_load_mb"] = rss()
    chunks = [f"passage: {(TEXT * 6)[(i * 13) % 100:][:700]}" for i in range(n)]
    list(model.embed(chunks[:2], batch_size=2))  # warm-up
    out["by_batch"] = {}
    for b in (1, 8, 32):
        t = time.perf_counter()
        vecs = list(model.embed(chunks, batch_size=b))
        dt = time.perf_counter() - t
        out["by_batch"][b] = {"chunks_per_s": round(n / dt, 2), "seconds": round(dt, 2), "rss_mb": rss(), "dim": len(vecs[0])}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
