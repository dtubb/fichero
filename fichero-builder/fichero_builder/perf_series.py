"""The nightly's perf figures as a time series, and the regressions in it (#9259). One JSONL line per night: the night, the sha and
{metric: value} (engine benchmark medians in ms, peak RSS in MB). A figure more than `TOLERANCE` over the median of the last `WINDOW` nights
is a regression; the issue names the metric, the range of merges since the last recorded night and, when that range is one commit, the commit.
ponytail: launch, engine start, endpoint latency and pages a minute join by adding their figures to `metrics`; bisecting a longer range is the upgrade."""
import json
import statistics
import subprocess
from pathlib import Path

from fichero_builder import journal

TOLERANCE = 0.2
WINDOW = 5


def path() -> Path:
    return journal.STATE / "perf-series.jsonl"


def metrics(res) -> dict[str, float]:
    """The series' figures of one PERF-RESULT dict; {} when it carries none."""
    figs = (res or {}).get("figures") or {}
    out = {f"bench:{k}": float(v) for k, v in (figs.get("benchmarks") or {}).items()}
    if figs.get("peak_rss_mb") is not None:
        out["peak_rss_mb"] = float(figs["peak_rss_mb"])
    return out


def record(p: Path, *, night: str, sha: str, metrics: dict[str, float]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps({"night": night, "sha": sha, "metrics": metrics}, sort_keys=True) + "\n")


def read(p: Path) -> list[dict]:
    return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()] if p.exists() else []


def regressions(series: list[dict], now: dict[str, float], tolerance: float = TOLERANCE, window: int = WINDOW) -> list[dict]:
    """One dict per metric of `now` over its recent median by more than `tolerance`; `since` is the sha of the last night that recorded it."""
    found = []
    for name, value in sorted(now.items()):
        past = [(r["sha"], r["metrics"][name]) for r in series if name in r.get("metrics", {})][-window:]
        if not past:
            continue
        base = statistics.median(v for _, v in past)
        if base > 0 and value > base * (1 + tolerance):
            found.append({"metric": name, "baseline": base, "value": value, "since": past[-1][0]})
    return found


def commits_between(a: str, b: str) -> list[str]:
    """`<short sha> <subject>` of the commits in a..b, newest first; [] when git cannot say."""
    r = subprocess.run(["git", "log", "--format=%h %s", f"{a}..{b}"], capture_output=True, text=True)
    return r.stdout.splitlines() if r.returncode == 0 else []


def issue_body(f: dict, night: str, sha: str, commits: list[str]) -> str:
    lines = [f"The nightly perf run of {night} measured `{f['metric']}` at {f['value']:g}, over the median of the last nights' {f['baseline']:g} "
             f"by more than {TOLERANCE:.0%}.", "", f"Merges: {f['since'][:9]}..{sha[:9]} ({len(commits)} merge{'' if len(commits) == 1 else 's'})."]
    if len(commits) == 1:
        lines.append(f"Likely commit: {commits[0]}")
    lines += [f"- {c}" for c in commits[:20]] if len(commits) != 1 else []
    return "\n".join(lines)
