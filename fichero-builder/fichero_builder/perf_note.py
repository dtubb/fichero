"""The nightly's perf note (#9317): what got slower and why, over rows `perf_sweep` already holds, and py-spy's top functions per endpoint.
Pure readers: nothing here measures or runs a tool."""
from __future__ import annotations

from fichero_builder import perf_profiles, perf_sweep

ENDPOINT_DIR = "/api/routes/"  # a route module of the engine; the outermost frame in one names the endpoint


def slower_note(rows: list[dict], merge_range: str, band: float = perf_sweep.BAND_PCT) -> str:
    """One line per row that worsened beyond the noise band, worst first: where, the change vs baseline and the row's top stack."""
    slower = sorted((r for r in rows if r.get("trend_pct") is not None and r["trend_pct"] > band), key=lambda r: -r["trend_pct"])
    if not slower:
        return f"Nothing got slower ({merge_range})."
    return "\n".join([f"What got slower and why ({merge_range}):"] + [
        f"- {r['where']}: {perf_sweep.trend_text(r['trend_pct'], band)} ({r['value']} {r['unit']}); top stack: {(r.get('detail') or {}).get('top_stack') or 'no top stack collected'}"
        for r in slower])


def top_by_endpoint(speedscope_text: str, n: int = perf_profiles.TOP_FRAMES) -> dict[str, list[dict]]:
    """py-spy's speedscope file -> {endpoint: its top own functions by self time}. A sample is the endpoint of its outermost route frame;
    a sample outside any route is left out."""
    frames, samples = perf_profiles.speedscope_samples(speedscope_text)
    per: dict[int, dict[int, float]] = {}
    for stack, w in samples:
        ep = next((i for i in stack if ENDPOINT_DIR in frames[i].get("file", "")), None)
        if ep is not None:
            leaf = per.setdefault(ep, {})
            leaf[stack[-1]] = leaf.get(stack[-1], 0.0) + w
    out = {}
    for ep, selfs in per.items():
        mine = [(i, t) for i, t in selfs.items() if perf_profiles._own(frames[i].get("file", ""))]
        out[f"{frames[ep]['name']} ({frames[ep]['file']})"] = [
            {"where": f"{frames[i]['name']} ({frames[i]['file']}:{frames[i]['line']})", "self_ms": round(t, 3)} for i, t in sorted(mine, key=lambda x: -x[1])[:n]]
    return out
