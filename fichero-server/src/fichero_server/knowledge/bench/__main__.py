"""`python -m fichero_server.knowledge.bench <dataset> [--limit N] [--languages es,en] [--history FILE]` prints the scores as
one JSON line (and appends the run to the history when a file is given); `... report [--history FILE]` prints the latest table."""
from __future__ import annotations

import argparse
import json
import os
import subprocess

from fichero_server.knowledge.bench import datasets, history, run


def _sha() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m fichero_server.knowledge.bench")
    ap.add_argument("dataset", choices=[*datasets.LOADERS, "report"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--languages")
    ap.add_argument("--history")
    args = ap.parse_args(argv)
    try:
        if args.dataset == "report":
            print(history.report(history.history_path(args.history)))
            return
    except ValueError as error:
        raise SystemExit(str(error)) from error
    result = run.run_dataset(args.dataset, limit=args.limit, languages=set(args.languages.split(",")) if args.languages else None)
    if args.history or os.environ.get("FICHERO_BENCH_HISTORY"):
        history.append(history.history_path(args.history), history.rows_of(result, _sha()))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
