# llama.cpp vs MLX on this Mac (2026-12) — #8275

A measured trial, run with `fichero-server/scripts/llamacpp_trial.py` (`run`, then `report`). Same model family and
quantisation on both runtimes, one Mac with 24 GB, one process per model, runs back to back.

- Text: Qwen2.5-3B-Instruct, 4-bit (`mlx-community/Qwen2.5-3B-Instruct-4bit` vs `Qwen/Qwen2.5-3B-Instruct-GGUF` q4_k_m).
- Vision: Qwen2.5-VL-3B-Instruct, 4-bit (`mlx-community/...-4bit` vs `ggml-org/...-GGUF` Q4_K_M with the Q8_0 mmproj).
- Ground truth: 50 printed lines (>= 25 characters) from `german-reichsanzeiger-newspaper-tables` (printed 1834), cropped
  from the page by their PAGE-xml coordinates; plus one shrunk full page for page latency.
- Runtimes: mlx-lm 0.32.2, mlx-vlm 0.8.5, llama-cpp-python 0.3.38 with Metal, all layers on the GPU.

## Numbers

| runtime | kind | load s | first token ms | tokens/s | page s | peak MB | CER vs truth |
|---|---|---|---|---|---|---|---|
| mlx | text | 131.5 | 240 | 50.6 | - | 2022 | - |
| llama.cpp | text | 91.8 | 24 | 40.4 | - | 2530 | - |
| mlx | vision | 20.5 | 855 | 51.0 | 4.5 | 3489 | 0.867 |
| llama.cpp | vision | 9.3 | 77 | 33.9 | 15.4 | 3313 | 0.601 |

- Text outputs: 100 % identical between the two runtimes (greedy, temperature 0).
- Vision outputs: 14 % identical; mean CER between the two runtimes 0.288.

## How to read them

- **Load time**: the two text loads (131 s, 92 s) are first reads of freshly downloaded files off a nearly full external
  volume; the vision loads ran second and are the fairer pair. Not a runtime property. Re-measure with warm files before
  quoting a load figure.
- **Speed**: MLX generates 25 % (text) to 50 % (vision) faster per token. llama.cpp starts answering sooner (24 ms vs 240 ms
  text, 77 ms vs 855 ms vision), but its full page took 3.4x longer (15.4 s vs 4.5 s) because the page reply is long and the
  image encode and prompt path are slower than MLX's.
- **Memory**: within 25 % either way (MLX smaller for text, larger for vision).
- **Accuracy**: neither 3B vision model reads 1834 Fraktur lines usefully (CER 0.60 and 0.87 against ground truth; CER above
  0.5 means a rewrite, not a transcription). llama.cpp's lower CER here is on one set and one prompt; with 14 % of
  outputs identical the two runtimes do not run the same model in practice (different image preprocessing and resize), so
  the gap is a preprocessing difference, not proof that llama.cpp reads better. Text-only outputs were identical, so the
  difference is the vision path.
- One set, one prompt, 50 lines, one run: no confidence interval. Treat differences under ~20 % as noise.

## GGUF-only models for historical text

Models found on the Hub (by search, 2026-12-20) with GGUF files and no MLX conversion found by a name search of the Hub.
Absence of an MLX copy is checked by search only, not proven.

1. `mradermacher/lfm2-vl-medieval-page-GGUF` — page-level medieval manuscript transcription (LFM2-VL-450M fine-tune).
2. `llamaindex/OCRia-1-GGUF` — general document OCR, 25k downloads.
3. `mradermacher/Arabic-English-handwritten-OCR-v3-GGUF` — handwritten Arabic and English OCR.
4. `cstr/trocr-small-handwritten-GGUF` — TrOCR line recogniser for handwriting.
5. `mradermacher/Arabic-English-handwritten-OCR-Qwen3-VL-4B-GGUF` — handwritten OCR on a Qwen3-VL base.

Checked and excluded because an MLX copy exists: `datalab-to/surya-ocr-2-gguf` (Reza2kn, aglaia-models MLX),
`ggml-org/GLM-OCR-GGUF` (mlx-community 4/8-bit), `openbmb/MiniCPM-OCR-1.0-gguf` (8-bit MLX), `prithivMLmods/Xiaomi-OCR-0-GGUF` (MLX).
Only the first is a historical-script model; the Hub has almost no GGUF-only model made for historical print. None were run.

## Recommendation against `ai.where.rank-pairs`

Rank order is accuracy for the pair, this Mac, cost, speed (`specs/ai/where-models-run.md`).

- **Accuracy**: no difference that survives the noise; the same model and quant give identical text output on both runtimes.
- **This Mac**: MLX is the native, faster path (25-50 % tokens/s, 3.4x page latency); llama.cpp is within 25 % on memory.
- **Cost**: local either way; llama.cpp adds a compiled dependency.
- **Speed**: MLX wins on page latency, which is the number a job feels.

**Recommendation: not yet.** Keep MLX as the Mac runtime. Adopt llama.cpp only for a model that has no MLX conversion and
that the accuracy rank wants (the GGUF-only list above, once one of them beats the current model on a project's checked
pages). That is a per-model card decision under `ai.where.rank-pairs`, not a runtime swap. Before reconsidering: warm-file load
times, the same image preprocessing on both sides, and a larger line set.

Skipped: no download over 6 GB; total downloaded about 7 GB, five files.
