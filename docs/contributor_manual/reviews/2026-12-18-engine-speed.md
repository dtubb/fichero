# Engine speed: first measurements (#8128)

Owner, 2026-12-18: "I'm sure Kraken is slower than it should be and I wonder if models are slower than they could be.
We want lightning fast." This note measures; it fixes nothing. Each fix below gets a speed ratchet (#8127) when it is
built.

## Read this first: what the figures are worth

All figures are from one Mac (Apple M4, 24 GB), on a worker account, with the Kraken, torch, fastembed and onnxruntime
bundled in the built app (`Fichero Server.app/Contents/Resources/app_packages`, driven by a Python 3.12 outside the app,
since the app ships only `libpython`). The machine was shared and busy for every run: load average 13 to 40 while the
runs went, with 10 users logged in. **Every seconds figure is therefore an upper bound on a clean machine, not the
hardware's speed.** They show orders of magnitude and what grows; they are not the numbers to ratchet. The ratchet
numbers must be re-taken on a quiet tester gate with the same scripts. Fixtures are generated (see Method); the Jesuit
library was not touched.

## Method

- `scripts/perf/kraken_segment.py <app_packages> <pages> [workdir]`: draws pages (33 lines of Caesar, De bello Gallico
  I.1, public domain, 1600x2400 px grayscale), loads the segmenter through the engine's own `kraken_runtime._segmenter()`,
  times `blla.segment` per page on `cpu` and `mps`, samples RSS (psutil) after every page, and times the engine's
  `_segment_raw` once.
- `scripts/perf/embed_speed.py <app_packages> <cache_dir> <chunks> [model]`: times fastembed's `TextEmbedding`
  (`intfloat/multilingual-e5-large`, the model the engine uses: `db/__init__.py`) on generated ~700-character chunks at
  batch sizes 1, 8, 32, with RSS.
- Engine timing: `core/perf.py` (`perf_span` writes `PERF <name> duration_ms=...`; `model_load` writes
  `model-lane: loaded <model> in N s (load K)` and warns on a reload inside 600 s). The scripts call the same loader, so the
  numbers are what those lines would say.

## Figures measured

### Kraken, line finding (find regions / find lines / read)

20 generated pages, 33 lines each, all found (`lines_per_page: 33`).

| Figure | Measured | How |
|---|---|---|
| Model load (segmenter), warm files | 1.8 s | `kraken_runtime._segmenter()` timed |
| Second call, resident | 0.0 s | same call again: the model is held, no reload |
| Seconds per page, CPU (`device=cpu`) | first 17.1, median 23.6, p95 42.6 | `blla.segment` per page |
| Seconds per page, MPS (`device=mps`) | first 20.3, median 18.7, p95 117.7 (20 pages; p95 is a stall) | same, 20 pages |
| Engine path `_segment_raw`, one page | 25.7 s | the engine's own entry |
| Peak RSS over the run | 1063 MB CPU, 404 MB MPS; back to 156 MB / 211 MB at the end | psutil after each page |
| Batch size | 1: one page per `blla.segment` call, no batching (#7335 not yet in) | code |
| Region finding, line finding and read as separate seconds-per-page figures | **not measured** | blla does regions and lines in one pass here; the read step (recognition) needs a recognition model that is not bundled in the app packages, and none was available to run without a library fixture |

Cold start is the larger cost: the first `import kraken.blla` took **125 s** (of which 87 s inside `lightning.fabric`,
which pulls `torchmetrics`, `transformers`, `coremltools`; CPU was at 13 %, so it was waiting on file reads: thousands of
`dist-info` files walked by `importlib.metadata.packages_distributions`). The same imports in the next runs still took
minutes under load. A user's first Kraken page pays this once per engine start.

### Embeddings

48 generated chunks, e5-large, fastembed on onnxruntime CPU, 1024 dimensions.

| Batch | chunks/s | seconds for 48 | RSS after |
|---|---|---|---|
| 1 | 0.06 | 828 | 1215 MB |
| 8 | 0.28 | 173 | 196 MB |
| 32 | 0.35 | 137 | 589 MB |

Model load 296 s (cold files), RSS 434 MB after load. Batch 1 is five times slower than batch 8 even under noise; batch
32 is a further 25 % over 8. The engine's embed process calls `model.embed(texts)` with fastembed's default batch
(`db/embed_process.py:300`), so it is already past the cliff. Torch vs MLX: not compared (only fastembed/ONNX is wired
in). Whether embedding runs while a user's run is active: not measured here; that is #8112 (eviction by the embedder).

### Not measured, and why

- **Search latency p50/p95 on 5,000 pages and index build time**: needs a built 5,000-page library; building one from
  generated pages needs 5,000 x 33-line pages through the embedder, which at the figures above is days on this host.
  Needs the quiet tester gate and a pre-embedded fixture.
- **MLX LLM/VLM tokens per second and time to first token**: no model weights were cached for the worker account and a
  multi-GB download in a contended run would measure the network. Needs the tester gate's cached model.
- **Cloud call overhead beyond provider latency**: needs live provider keys; none on a worker. The PERF lines on a real
  run give it (request start to first byte against the provider's own timing).
- **Leak over 100 pages**: only 20 pages ran, because of the host. RSS sawtooths (369 MB at page 10 to 156 MB at page 20 on
  CPU); no monotonic growth in 20 pages, which does not rule out a slow one. 100 pages needs the quiet host.

## Gap to what the hardware should do

Sources are Apple's published M4 figures (120 GB/s unified memory bandwidth, 10-core CPU, 10-core GPU; apple.com/newsroom
M4 announcement, 2024-05) and the model sizes. These are estimates, not benchmarks.

- e5-large is about 560 M parameters; a 700-character chunk is about 200 tokens, so about 2 x 560 M x 200 = 220 GFLOP per
  chunk. At a sustained 0.3 TFLOP/s fp32 on the M4 CPU that is about 0.7 s a chunk, or 1.4 to 3 chunks/s with all
  cores; the measured 0.35 chunks/s is 4 to 8 times short, on a busy host. After quieting the host, expect most of that
  gap to close; what remains is the fix list below.
- Kraken blla on a 1600x2400 page is a few seconds on an M-series CPU or GPU in Kraken's own reports; the measured
  18 to 24 s is several times that, again on a busy host. MPS was 20 % faster than CPU at the median and unstable at the tail.

## Ranked fixes (seconds saved are estimates to be confirmed on the quiet gate)

1. **Warm the engine's imports off the user's path.** Kraken's first import was 125 s and the embedder's load 296 s, both
   mostly file waits. Start the Kraken and fastembed imports in a background thread at engine start, and replace the
   `importlib.metadata` walk in `transformers` start-up (set the env that skips optional-package probing, or stop importing
   `lightning`/`torchmetrics` for inference only). Saves the first page's wait: tens to 120 s once per engine start.
2. **Batch Kraken pages (#7335).** One `blla.segment` per page leaves the device idle between pages; batching the network
   pass is the largest per-page win available. Estimate 30 to 50 % of the 18 to 24 s per page.
3. **Choose the device by measurement, not by default.** MPS beat CPU at the median (18.7 vs 23.6 s) but its p95 was 117 s.
   Take both figures on the quiet gate; pick the device for the page size, keep the other as the fallback. Estimate
   up to 5 s per page.
4. **Do not let the embedder evict Kraken (#8112) or run during a user's run.** An eviction costs a reload (1.8 s warm,
   minutes cold) per occurrence; the `model loaded again` warning exists, make it a test. Saves a reload per
   eviction, estimate 2 to 120 s.
5. **Embed in batches of 32 or more everywhere, and test it.** Batch 1 was 5 times slower than batch 8. Pin the batch
   in a test so a refactor cannot fall to one chunk per call. Saves up to 4 s per chunk when it regresses.
6. **Try a quantised or smaller embedder for the search index.** e5-large at 560 M parameters is the cost driver; an int8
   ONNX build is about 2 to 3 times faster for a small recall loss. Needs a recall test on a fixture before it is taken.
   Saves roughly half of embed time per chunk.
7. **Measure the rest on the quiet gate (not fixes, but unblock them):** search p50/p95 on 5,000 pages, MLX tokens per
   second against the model's published best, cloud overhead, and a 100-page leak run. Re-run both scripts there and
   take the ratchet numbers from that run (#8127).
