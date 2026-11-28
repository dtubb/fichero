#!/usr/bin/env python3
"""A model load in one launch's engine log is over budget (#7105).

    python scripts/perf_launch_engine_check.py ENGINE_LOG

ENGINE_LOG is the engine log of a launch with no user action. Prints each model load, exit 1 if there is one; launches nothing."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "fichero-builder"))
from fichero_builder import perf_log_readers  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    result = perf_log_readers.launch_model_loads(Path(sys.argv[1]).read_text(errors="replace").splitlines())
    for line in result["over"]:
        print(f"over budget: {line}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
