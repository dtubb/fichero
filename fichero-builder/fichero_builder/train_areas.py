"""`[train.<area>]` tables: the boarding settings of one area (local.train.settings-per-area)."""

from __future__ import annotations

from dataclasses import replace

AREAS = ("docs", "app", "other", "builder", "engine", "app+engine")  # #9183: the five areas; "other" stays a valid name for old tables and journal rows
PY = ("other", "builder", "engine")  # the areas with no Swift: an app train never delays them past three skips
MEM = ("docs", *PY, "app+engine")  # the areas with a size memory of their own (app uses TRAIN_SIZE)
TESTERS = ("hosted-linux", "mac", "hosted-macos", "mac-swift")  # #9183: who may give an area's train its verdict: GitHub's Linux and a Mac gate (builder, engine), GitHub's macOS and the Mac Swift runners (app, app+engine); docs names none (the guards only)
AREA_KEYS = ("min_steps", "max_wait_min", "gather_min", "lone_wait_min", "max_steps", "testers")  # what an area table may set; the rest of [train] is shared

BUILDER_PATHS = ("fichero-builder/", "scripts/")  # #9183: the builder area's files


def python_area(files: list[str], build_paths: tuple, contract: frozenset | set | tuple) -> str:
    """#9183: the area of a diff that is not docs: app (Swift only), app+engine (Swift with any other path), builder (BUILDER_PATHS only), else engine.
    A generated contract output is not Swift evidence, and beside Swift a doc or a contract output is no Python."""
    builder = [f for f in files if f.startswith(BUILDER_PATHS)]
    app = [f for f in files if f.startswith(tuple(build_paths or ("\0",))) and f not in contract]
    engine = [f for f in files if f not in builder and f not in app and not (app and (f in contract or f.startswith("docs/") or ("/" not in f and f.endswith(".md"))))]
    return ("app+engine" if engine or builder else "app") if app else "builder" if builder and not engine else "engine"


def family(area: str) -> str:
    """The three-way split the speed and health numbers keep: app (with app+engine), docs, other (builder and engine)."""
    return {"builder": "other", "engine": "other", "app+engine": "app"}.get(area, area)


def parse(t: dict) -> dict:
    """{area: {key: number}} from the area tables of `[train]`; a table with a key outside AREA_KEYS refuses."""
    for a in AREAS:
        if not isinstance(t.get(a, {}), dict) or (bad := sorted(set(t.get(a, {})) - set(AREA_KEYS))):
            raise ValueError(f"harness.toml [train.{a}]: a table of {', '.join(AREA_KEYS)} only" + (f" (unknown keys {bad})" if isinstance(t.get(a, {}), dict) else ""))
    for a in AREAS:
        if (bad := [x for x in t.get(a, {}).get("testers", ()) if x not in TESTERS]) or not isinstance(t.get(a, {}).get("testers", []), list):
            raise ValueError(f"harness.toml [train.{a}]: testers is a list of {', '.join(TESTERS)} (got {t[a]['testers']!r})")
    conv = lambda k, v: tuple(v) if k == "testers" else (int if k in ("min_steps", "max_steps") else float)(v)  # noqa: E731
    return {a: {k: conv(k, v) for k, v in t[a].items()} for a in AREAS if a in t}


def overlay(cfg, area: str):
    """`cfg` with the area table's keys laid over it ("" or an area with no table: unchanged)."""
    return replace(cfg, areas={}, **cfg.areas[area]) if cfg.areas.get(area) else cfg


def apply(cfg, t: dict):
    """`cfg` with the area tables of `t` set, after checking the wait and step limits of the shared config and of each area's."""
    cfg = replace(cfg, areas=parse(t))
    for name, c in (("", cfg), *((f".{a}", overlay(cfg, a)) for a in cfg.areas)):
        if not (0 <= c.gather_min <= c.max_wait_min and 0 <= c.lone_wait_min <= c.max_wait_min):
            raise ValueError(f"harness.toml [train{name}]: gather_min and lone_wait_min are 0 (off) to max_wait_min minutes")
        if c.min_steps < 1 or c.max_steps < 1 or c.max_wait_min <= 0:
            raise ValueError(f"harness.toml [train{name}]: min_steps and max_steps are at least 1 and max_wait_min above 0")
    return cfg
