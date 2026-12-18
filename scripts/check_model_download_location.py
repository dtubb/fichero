#!/usr/bin/env python3
"""Shared model-download-location guardrail (§6b reform master plan).

Rule (one canonical models folder):

    > Every locally-downloaded model (FastEmbed/HuggingFace embeddings, Whisper,
    > spaCy, hf_hub/snapshot downloads) must land in the ONE shared models
    > folder — `server_state_dir() / "models"` — not in a per-library, scattered,
    > or auto-cleaned (`~/.cache`) location, and not under a stale bundle id.

The canonical shared folder is defined in `fichero/db/paths.py`:

    server_state_dir() / "models"   →   ~/Library/Application Support/Fichero/models

This guardrail performs static analysis over the backend source (it does NOT
download anything). It enforces two things:

  (A) Every `MODELS_BASE = …` definition must DERIVE from `server_state_dir()`
      (so all callers resolve to the same shared folder). A hardcoded path —
      e.g. a literal `~/Library/Application Support/com.fichero.fichero/models`
      — is a divergence: it points models at a DIFFERENT folder than the rest of
      the engine.

  (B) Every model-download PATH DECISION — an assignment to `cache_dir`,
      `download_root`, `local_dir`, `model_cache_dir`, or `models_dir`, and any
      `snapshot_download(...)` / `hf_hub_download(...)` call — must reference a
      canonical path token (`MODELS_BASE`, `server_state_dir`, or one of the
      `*_path` attributes that hang off it). A literal/absolute/`.cache` path is
      a violation.

KNOWN_VIOLATIONS is the current divergence backlog, keyed by content hash (never
a line number). It PASSES today and FAILS when a NEW download escapes the shared
folder. The single current divergence — `audio_base.py`'s `MODELS_BASE` pointing
at the legacy `com.fichero.fichero` bundle dir instead of
`server_state_dir()/"models"` — is baselined and noted below.

Usage:
    scripts/check_model_download_location.py
    scripts/check_model_download_location.py --list
    scripts/check_model_download_location.py --help

Exit codes:
    0  every download path is canonical or in KNOWN_VIOLATIONS
    1  a new divergent download path appeared, or a known entry is stale
"""
from __future__ import annotations

import hashlib
import re
import sys

from _check_floor import require_reasoned_allowlist, require_scan_floor
from pathlib import Path
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
ENGINE_SRC = ROOT / "fichero-server" / "src" / "fichero_server"
RULE_DOC = "docs/contributor_manual/architecture/fichero/reform_masterplan_2026-06.md"

# The canonical shared models folder, as defined in fichero/db/paths.py. `model_store_root()` IS
# `server_state_dir()` unless a harness engine sets FICHERO_MODEL_STORE_ROOT (#5530), so a path
# derived from either is the one shared folder.
CANONICAL_MODELS_DIR_EXPR = 'model_store_root() / "models"'
_CANONICAL_ROOTS = ("server_state_dir", "model_store_root")

# Tokens that prove a path derives from the shared models folder.
CANONICAL_TOKENS = (
    "MODELS_BASE",
    "server_state_dir",
    "model_store_root",
    "hf_hub_dir",  # db.paths: model_store_root()/models/hf/hub, the one folder every Hugging Face load names
    "whisper_path",
    "embeddings_path",
    "spacy_path",
    "base_path",
    "models_path",
)

# Assignment targets that DECIDE a model-download path.
_PATH_ASSIGN_RE = re.compile(
    r"^\s*(cache_dir|download_root|local_dir|model_cache_dir|models_dir)\s*=\s*(.+)$"
)
_MODELS_BASE_RE = re.compile(r"\bMODELS_BASE\s*=")
_HF_DOWNLOAD_RE = re.compile(r"\b(snapshot_download|hf_hub_download)\s*\(")
_LINE_COMMENT = re.compile(r"#.*")

# A right-hand side only DECIDES a path if it builds one (literal, join, Path,
# expanduser, …). A bare `cache_dir=cache_dir,` kwarg passthrough does NOT.
_PATH_EXPR_RE = re.compile(
    r"""/|Path\(|str\(|["']|expanduser|tempfile|os\.path|\.home\(\)|\.cache"""
)

# Current divergence backlog (content-hash keyed). Empty: every model-download
# path now derives from server_state_dir()/"models" — audio_base.py Whisper was
# the last divergence (legacy bundle dir), fixed in #2269.
KNOWN_VIOLATIONS: dict[str, str] = {
    # The adapter fetch of the reader that runs INSIDE a Hugging Face Job (#5977): there is no Fichero store on that machine, and the
    # runner is shipped alone, so it cannot import `model_store_root`; the Job's own cache is the right place there.
    "remote_read/runner.py#c391346bc6": "runs inside a Hugging Face Job, which has no Fichero store (#5977)",
}


def _key(rel: str, snippet: str) -> str:
    normalized = re.sub(r"\s+", " ", snippet.strip())
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:10]
    return f"{rel}#{digest}"


def _has_canonical_token(text: str) -> bool:
    return any(tok in text for tok in CANONICAL_TOKENS)


def _models_base_window(source: str, start: int) -> str:
    """Grab the RHS of a `MODELS_BASE = …` definition (may span parens)."""
    window = source[start : start + 240]
    # Stop at a blank line / comment banner so we don't slurp the next statement.
    window = window.split("\n\n")[0]
    return re.sub(r"\s+", " ", window).strip()


def scan(engine_src: Path = ENGINE_SRC) -> dict[str, str]:
    found: dict[str, str] = {}
    for path in sorted(scan_rglob(engine_src, "*.py")):
        if "tests" in path.parts or "generated" in path.parts:
            continue
        try:
            source = path.read_text(errors="ignore")
        except OSError:
            continue
        rel = path.relative_to(engine_src).as_posix()

        # (A) MODELS_BASE definitions must derive from server_state_dir().
        for m in _MODELS_BASE_RE.finditer(source):
            window = _models_base_window(source, m.start())
            if not any(root in window for root in _CANONICAL_ROOTS):
                found[_key(rel, window)] = (
                    f"MODELS_BASE does not derive from server_state_dir(): {window}"
                )

        # (B) Per-line download path decisions.
        for idx, raw in enumerate(source.splitlines()):
            line = _LINE_COMMENT.sub("", raw)
            am = _PATH_ASSIGN_RE.match(line)
            if (
                am
                and _PATH_EXPR_RE.search(am.group(2))
                and not _has_canonical_token(am.group(2))
            ):
                found[_key(rel, line)] = (
                    f"{am.group(1)} assigned a non-canonical path (line {idx + 1}): "
                    f"{am.group(2).strip()}"
                )
            if _HF_DOWNLOAD_RE.search(line) and not _has_canonical_token(line):
                found[_key(rel, line)] = (
                    f"hf download call without a shared-folder path (line {idx + 1})"
                )
    return found


def main() -> int:
    require_reasoned_allowlist(KNOWN_VIOLATIONS, "check_model_download_location waivers")
    if any(arg in ("-h", "--help") for arg in sys.argv[1:]):
        print(__doc__)
        return 0

    found = scan()
    known = set(KNOWN_VIOLATIONS)

    if "--list" in sys.argv[1:]:
        print(f"Model-download path sites ({len(found)} divergence(s)):\n")
        for key, reason in sorted(found.items()):
            tag = "known" if key in known else "NEW"
            print(f"  [{tag}] {key}\n         {reason}")
        return 0

    new = sorted(set(found) - known)
    stale = sorted(known - set(found))

    # #4487 scan floor: 423 engine .py files on 2026-08-02.
    require_scan_floor(
        sum(1 for _ in scan_rglob(ENGINE_SRC, "*.py")), 211, "engine Python files (423 on 2026-08-02)"
    )
    print(f"Model-download location guardrail: scanned {ENGINE_SRC.relative_to(ROOT)}")
    print(f"  canonical shared folder: {CANONICAL_MODELS_DIR_EXPR}")
    print(f"  {len(found)} divergence(s); {len(known)} known.")

    if stale:
        print(f"\n  ✓ {len(stale)} KNOWN_VIOLATIONS entry now clean — drop from the set:")
        for key in stale:
            print(f"      {key}")

    if new:
        print(f"\n  ✗ {len(new)} new model-download path escaping the shared folder:")
        for key in new:
            print(f"      {key}\n          ←  {found[key]}")
        print(
            f"\nFix: derive the path from `{CANONICAL_MODELS_DIR_EXPR}` (via MODELS_BASE "
            "or a *_path attribute). If genuinely intentional, add to KNOWN_VIOLATIONS "
            f"with a reason. Rule: {RULE_DOC} §6b."
        )
        return 1

    if stale:
        print("\n(KNOWN_VIOLATIONS has stale entries — clean them up when convenient.)")
        return 1

    print("\n✓ Every model download targets the shared models folder.")
    return 0


def _require_scan_roots_4382(*roots):
    """#4382: a guardrail must know when it has gone blind, and say so.

    A missing scan root means "I could not check" (exit 2) -- never a silent
    exit 0. Distinct from exit 1 ("I checked and found violations"), so a
    moved or renamed directory can never disable this guardrail while the
    gate stays green.
    """
    import sys as _sys

    flat = []
    for root in roots:
        flat.extend(root if isinstance(root, (tuple, list)) else [root])
    missing = [str(r) for r in flat if not r.exists()]
    if missing:
        print(
            f"{__file__.rsplit('/', 1)[-1]}: BLIND -- scan root(s) missing: "
            + ", ".join(missing)
            + " (the tree moved; update this guardrail's paths)",
            file=_sys.stderr,
        )
        _sys.exit(2)


if __name__ == "__main__":
    _require_scan_roots_4382(ENGINE_SRC)
    raise SystemExit(main())
