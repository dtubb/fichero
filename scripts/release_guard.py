#!/usr/bin/env python3
"""Small, testable guards for the unattended release lane (release-all.sh).

Every subcommand is one thing the 2026.11.14 release needed a person for
(spec: docs/contributor_manual/specs/harness/release-and-versioning.md,
"The lane runs unattended"):

    disk STAGE                free space before a heavy stage; thins Time Machine
                              local snapshots once, re-checks, else refuses
    withdraw-build N          record build N as withdrawn, so next-build never reuses it
    next-build                the build number to stamp: one above both the local
                              stamp and every published build
    check-build N             refuse N unless it is above every published build
    asc-key PATH              the App Store Connect .p8 is downloaded, not an
                              iCloud dataless placeholder
    ios-preflight             fast unsigned iOS compile before the long lane
    watchdog -- CMD...        run CMD, kill it after N idle seconds (exit 124)
    smoke DMG VERSION BUILD   stapled, signed, Gatekeeper-accepted, right stamp
    notify MESSAGE            text the owner via Messages in the background
    part NAME STATUS [REASON] record a lane part's outcome in the summary file
    summary                   print the one-line-per-part table
    auto-notes VERSION        write RELEASE_NOTES.md / CHANGELOG.md sections from commit
                              the record (issues, milestones, specs) when none are hand-written
    check-stamp VERSION       the stamped MARKETING_VERSION and engine version equal VERSION
    verify-appcast BUILD      wait for BUILD in the live appcast (publish is not done before)
    verify-site VERSION       wait for VERSION on the live tubb.ca/apps/fichero/ page (#8106)

  morning release (scripts/morning-release.sh):
    lock PATH PID             take the run lock; exit 1 while a live run holds it
    new-commits REF           commits on REF since the newest v* release tag
    may-publish VERSION BUILD DMG...
                              publish only if the DMG part is OK and every DMG smokes

No subcommand ever deletes DerivedData, DMGs or anything else: the only disk
action is `tmutil thinlocalsnapshots`.
"""

from __future__ import annotations

import argparse
import os
import plistlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
XCCONFIG = ROOT / "fichero" / "Configs" / "Version.xcconfig"
# One build number per line, written by `withdraw-build`: a build that was published and then pulled from the appcast
# still reached users, so its number is never reused (2026-12-17: build 52 was chosen twice).
WITHDRAWN = ROOT / "fichero" / "Configs" / "withdrawn-builds.txt"
FEED_URL = os.environ.get("SPARKLE_FEED_URL", "https://tubb.ca/apps/fichero/appcast.xml")
SITE_URL = os.environ.get("FICHERO_SITE_URL", "https://tubb.ca/apps/fichero/")
THIN_CMD = ["tmutil", "thinlocalsnapshots", "/", "40000000000", "4"]
SF_DATALESS = 0x40000000  # <sys/stat.h>: file content lives in iCloud, not on disk
STATUSES = ("OK", "FAILED", "SKIPPED", "PENDING")

Run = subprocess.run


# ── 1. disk ──────────────────────────────────────────────────────────────────
def free_gb(path: str = "/") -> float:
    return shutil.disk_usage(path).free / 1e9


def ensure_disk(stage: str, need_gb: float, *, free=free_gb, run=Run) -> tuple[bool, str]:
    """Free space for STAGE, thinning local snapshots once when short.

    APFS local Time Machine snapshots pin deleted blocks, so a nearly full disk
    often has tens of GB back after a thin. Nothing is deleted here."""
    have = free()
    if have >= need_gb:
        return True, f"  disk OK for {stage}: {have:.1f} GB free (need {need_gb:g})"
    print(f"  disk: {have:.1f} GB free before {stage} (need {need_gb:g}); thinning local snapshots")
    try:
        run(THIN_CMD, check=False, timeout=600, capture_output=True)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"  disk: tmutil thinlocalsnapshots did not finish: {exc}")
    have = free()
    if have >= need_gb:
        return True, f"  disk OK for {stage} after thinning: {have:.1f} GB free"
    return False, (
        f"error: {have:.1f} GB free before {stage}; it needs {need_gb:g} GB even after thinning "
        "Time Machine local snapshots. Free space by hand (never DerivedData or old DMGs), "
        "or lower FICHERO_RELEASE_MIN_FREE_GB if you know the stage fits."
    )


# ── 2. build number ──────────────────────────────────────────────────────────
def local_build(xcconfig: Path = XCCONFIG) -> int:
    m = re.search(r"^CURRENT_PROJECT_VERSION = (\d+)\s*$", xcconfig.read_text(), re.M)
    return int(m.group(1)) if m else 0


def committed_build(xcconfig: Path = XCCONFIG) -> int:
    """The build number HEAD commits, not the working file's: a release run stamps the file before it builds, so a failed run left it
    one higher and each rerun stamped another (2026-11-26: the DMG carried 44, the file 46, and the publish refused). The working
    file's value when git cannot say (no repo, the file untracked)."""
    r = subprocess.run(["git", "-C", str(xcconfig.parent), "show", f"HEAD:./{xcconfig.name}"], capture_output=True, text=True)
    m = re.search(r"^CURRENT_PROJECT_VERSION = (\d+)\s*$", r.stdout, re.M) if r.returncode == 0 else None
    return int(m.group(1)) if m else local_build(xcconfig)


def published_builds(appcast_xml: str, tag_subjects: list[str]) -> list[int]:
    """Every build number already shipped: the live appcast's sparkle:version
    values and the `(build N)` that create-github-release.sh writes into each
    release tag's annotation."""
    builds = [int(n) for n in re.findall(r"<sparkle:version>\s*(\d+)\s*</sparkle:version>", appcast_xml)]
    for subject in tag_subjects:
        builds += [int(n) for n in re.findall(r"\(build (\d+)\)", subject)]
    return builds


def next_build(local: int, published: list[int]) -> int:
    return max([local, *published]) + 1


def build_problem(build: int, published: list[int]) -> str | None:
    top = max(published, default=0)
    if build > top:
        return None
    return (
        f"error: build number {build} is not above every published build (highest {top}). "
        "Sparkle orders updates by this integer, so users would never be offered this release."
    )


def fetch_feed(url: str = FEED_URL, timeout: float = 15.0) -> str:
    import urllib.request

    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 (fixed https feed)
        return resp.read().decode("utf-8")


def tag_subjects(run=Run) -> list[str]:
    """Every v* tag's whole annotation (subject and body), not just the subject: the 2026.12.17 tag's subject
    carried no build."""
    run(["git", "-C", str(ROOT), "fetch", "-q", "--tags", "origin"], check=False, timeout=60,
        capture_output=True)
    out = run(["git", "-C", str(ROOT), "for-each-ref", "refs/tags/v*", "--format=%(contents)"],
              check=False, capture_output=True, text=True, timeout=30)
    return out.stdout.splitlines()


def release_texts(run=Run) -> list[str]:
    """Name and body of every GitHub release, drafts included (a withdrawn release is set to draft)."""
    out = run(["gh", "api", "--paginate", "repos/{owner}/{repo}/releases", "--jq", ".[] | .name, .body"],
              check=False, capture_output=True, text=True, timeout=60, cwd=str(ROOT))
    if out.returncode != 0:
        raise RuntimeError(f"error: cannot list GitHub releases (drafts) to judge the build number: {out.stderr.strip()}")
    return out.stdout.splitlines()


def withdrawn_builds(path: Path = WITHDRAWN) -> list[int]:
    if not path.is_file():
        return []
    return [int(m) for m in re.findall(r"^\s*(\d+)\s*(?:#.*)?$", path.read_text(), re.M)]


def withdraw_build(build: int, path: Path = WITHDRAWN) -> None:
    if build not in withdrawn_builds(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(f"{build}\n")


def published(feed=fetch_feed, tags=tag_subjects, releases=release_texts, withdrawn=withdrawn_builds) -> list[int]:
    """Every build ever published, withdrawn ones included. Blind is not green: an unreachable feed or release
    list raises, and the lane refuses."""
    try:
        xml = feed()
    except Exception as exc:  # noqa: BLE001 (any fetch failure means we cannot judge)
        raise RuntimeError(f"error: cannot read the live appcast to judge the build number: {exc}") from exc
    return published_builds(xml, [*tags(), *releases()]) + withdrawn()


# ── 5. App Store Connect key ─────────────────────────────────────────────────
PYPROJECT = ROOT / "fichero-server" / "pyproject.toml"


def engine_version(app_version: str) -> str:
    """The PEP 440 form set-release-version.sh stamps for an app version: YYYY.MM.DD[.N][-beta] -> Y.M.D[.N] / Y.M.DbN."""
    m = re.fullmatch(r"(\d{4})\.(\d{2})\.(\d{2})(?:\.(\d+))?(-beta)?", app_version)
    if not m:
        raise ValueError(f"not a release version: {app_version!r}")
    y, mo, d, n, beta = m.groups()
    base = f"{y}.{int(mo)}.{int(d)}"
    return f"{base}b{n or 1}" if beta else (f"{base}.{n}" if n else base)


def stamp_problem(version: str, xcconfig: Path = XCCONFIG, pyproject: Path = PYPROJECT) -> str | None:
    """None when MARKETING_VERSION and the engine's [project] version both equal VERSION, else what differs."""
    m = re.search(r"^MARKETING_VERSION = (\S+)", xcconfig.read_text(), re.M)
    p = re.search(r"^\[project\]\n(?:(?!\[).*\n)*?version = \"([^\"]+)\"", pyproject.read_text(), re.M)
    got_app, got_engine = (m.group(1) if m else None), (p.group(1) if p else None)
    want_engine = engine_version(version)
    bad = []
    if got_app != version:
        bad.append(f"MARKETING_VERSION is {got_app}, not {version}")
    if got_engine != want_engine:
        bad.append(f"the engine version is {got_engine}, not {want_engine}")
    return "error: the stamp did not take: " + "; ".join(bad) if bad else None


def is_dataless(path: Path) -> bool:
    return bool(getattr(os.stat(path), "st_flags", 0) & SF_DATALESS)


def ensure_key(path: Path, *, dataless=is_dataless) -> tuple[bool, str]:
    if not path.is_file():
        return False, f"error: App Store Connect key not found: {path}"
    if dataless(path):
        print(f"  ASC key is an iCloud placeholder (dataless); downloading: {path.name}")
        path.read_bytes()  # reading it makes iCloud download the content
        if dataless(path):
            return False, (f"error: App Store Connect key {path} is still dataless after a read; "
                           "open it in Finder (or check iCloud) and re-run.")
    return True, f"  App Store Connect key on disk: {path.name}"


# ── 3. iOS compile preflight ─────────────────────────────────────────────────
def ios_preflight_cmd(project: str, scheme: str, config: str, tier: str) -> list[str]:
    return ["xcodebuild", "-project", project, "-scheme", scheme, "-configuration", config,
            "-destination", "generic/platform=iOS", "-skipPackagePluginValidation",
            "CODE_SIGNING_ALLOWED=NO", "CODE_SIGNING_REQUIRED=NO", f"FICHERO_FEATURE_TIER={tier}",
            "build"]


def ios_preflight(project: str, scheme: str, config: str, tier: str, *, run=Run) -> tuple[bool, str]:
    proc = run(ios_preflight_cmd(project, scheme, config, tier), check=False,
               capture_output=True, text=True)
    if proc.returncode == 0:
        return True, "  iOS compile preflight OK"
    errors = [ln for ln in (proc.stdout + proc.stderr).splitlines() if ": error:" in ln]
    return False, ("error: the iOS app does not compile, so the iOS TestFlight archive would fail "
                   "hours in. Fix these, or re-run with --skip-ios-testflight:\n  "
                   + "\n  ".join(errors[:20] or ["(no ': error:' lines; run the build by hand)"]))


# ── 4. watchdog ──────────────────────────────────────────────────────────────
# 2026-11-27: the Mac App Store export's productbuild works ~36 min with no output (a 1.1 GB signed pkg) and the 30-min idle
# watchdog killed it. A live child doing the export's work counts as activity; a hard ceiling still ends a hung one.
BUSY_CHILDREN = ("productbuild", "altool", "iTMSTransporter", "xcodebuild", "pkgbuild", "codesign", "ditto", "productsign")


def _busy_child(pgid: int, leader: int) -> str:
    """The name of a live process of CMD's process group (other than CMD itself) that is doing the export's work, or ''."""
    r = subprocess.run(["ps", "-ax", "-o", "pid=,pgid=,comm="], capture_output=True, text=True)
    for line in r.stdout.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[1] == str(pgid) and parts[0] != str(leader) and Path(parts[2]).name in BUSY_CHILDREN:
            return Path(parts[2]).name
    return ""


def _group_pids(pgid: int) -> list[str]:
    r = subprocess.run(["ps", "-ax", "-o", "pid=,pgid="], capture_output=True, text=True)
    return [f[0] for f in (ln.split() for ln in r.stdout.splitlines()) if len(f) == 2 and f[1] == str(pgid)]


def _sent_bytes(pgid: int) -> int | None:
    """Bytes the processes of CMD's process group have sent so far (nettop -P -L 1, one -p per pid), or None when nettop gives none.
    altool prints nothing while it uploads, so bytes on the wire are the progress its output does not show (#7755)."""
    pids = _group_pids(pgid)
    if not pids:
        return None
    cmd = ["nettop", "-P", "-L", "1", "-x"] + [a for p in pids for a in ("-p", p)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    rows = [ln.split(",") for ln in r.stdout.splitlines() if ln.strip()]
    if not rows or "bytes_out" not in rows[0]:
        return None
    col = rows[0].index("bytes_out")
    total = 0
    for row in rows[1:]:
        if len(row) > col and row[col].strip().isdigit():
            total += int(row[col])
    return total


def _newest_package(dirs, since: float, depth: int = 5) -> Path | None:
    """The newest .pkg or .ipa written since `since` under `dirs` (the export dir, its temp), at most `depth` levels down."""
    best = None
    for d in dirs:
        root = Path(d)
        if not root.is_dir():
            continue
        for cur, subdirs, files in os.walk(root):
            if len(Path(cur).relative_to(root).parts) >= depth:
                subdirs[:] = []
            # only the dirs written since the export began: $TMPDIR holds years of others, and a walk of it all hung the line
            subdirs[:] = [s for s in subdirs if _mtime(Path(cur) / s) >= since]
            for f in files:
                if f.endswith((".pkg", ".ipa")):
                    p = Path(cur) / f
                    try:
                        m = p.stat().st_mtime
                    except OSError:
                        continue
                    if m >= since and (best is None or m > best[0]):
                        best = (m, p)
    return best[1] if best else None


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def progress_line(label: str, elapsed_s: float, child: str, pkg: Path | None, sent: int | None = None) -> str:
    """The minute line the owner asked for (2026-11-27): "mac-export 14m: productbuild running, Fichero.pkg 640 MB so far"."""
    try:
        size = f", {pkg.name} {pkg.stat().st_size // 1_000_000} MB so far" if pkg else ", no package written yet"
    except OSError:
        size = ", no package written yet"
    sent_note = f", {sent // 1_000_000} MB sent" if sent else ""
    return f"{label} {int(elapsed_s // 60)}m: {f'{child} running' if child else 'no busy child'}{size}{sent_note}"


def watchdog(cmd: list[str], idle_seconds: float, log: Path | None = None, *, poll: float = 1.0,
             hard_seconds: float | None = None, label: str = "", watch: tuple = (), progress_seconds: float = 60.0,
             sample_seconds: float = 60.0) -> int:
    """Run CMD, echoing its output; kill its process group after IDLE_SECONDS
    with no output, no busy child (BUSY_CHILDREN) and no growth in the bytes its
    process group sends (sampled every SAMPLE_SECONDS, #7755), or after HARD_SECONDS
    whatever it does. Returns CMD's exit code, or 124 when it was killed."""
    hard = hard_seconds if hard_seconds is not None else 60 * float(os.environ.get("FICHERO_UPLOAD_HARD_MINUTES", "120"))
    t0, wall0 = time.monotonic(), time.time()
    dirs = (*watch, os.environ.get("TMPDIR") or "/tmp") if label else ()
    next_line, last_size = [t0 + progress_seconds], [-1]
    next_sample, last_sent = [t0 + sample_seconds], [-1]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    out = proc.stdout
    assert out is not None
    last = [time.monotonic()]
    sink = log.open("ab") if log else None

    def pump() -> None:
        for line in iter(out.readline, b""):
            last[0] = time.monotonic()
            sys.stdout.buffer.write(line)
            sys.stdout.flush()
            if sink:
                sink.write(line)
                sink.flush()

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    try:
        while proc.poll() is None:
            if label and time.monotonic() >= next_line[0]:  # one line a minute while it runs: what is at work, how far the package is
                next_line[0] += progress_seconds
                child, pkg = _busy_child(proc.pid, proc.pid), _newest_package(dirs, wall0)
                size = pkg.stat().st_size if pkg and pkg.exists() else -1
                line = (progress_line(label, time.monotonic() - t0, child, pkg, max(last_sent[0], 0)) + "\n").encode()
                sys.stdout.buffer.write(line)
                sys.stdout.flush()
                if sink:
                    sink.write(line)
                    sink.flush()
                if child or size > last_size[0] >= 0 or (size >= 0 > last_size[0]):  # work seen: activity; a line alone never is
                    last[0] = time.monotonic()
                last_size[0] = size
            if time.monotonic() >= next_sample[0]:  # bytes sent by the process tree: silent but sending is not idle
                next_sample[0] += sample_seconds
                sent = _sent_bytes(proc.pid)
                if sent is not None:
                    if sent > last_sent[0] >= 0:
                        last[0] = time.monotonic()
                    last_sent[0] = sent
            over = time.monotonic() - t0 > hard
            if not over and time.monotonic() - last[0] > idle_seconds and _busy_child(proc.pid, proc.pid):
                last[0] = time.monotonic()  # silent, but a child is at work: not idle
            if over or time.monotonic() - last[0] > idle_seconds:
                print(f"\nwatchdog: {f'past the hard ceiling of {hard:g} s' if over else f'no output, no busy child and no bytes sent for {idle_seconds:g} s'}; "
                      f"killing {cmd[0]}", file=sys.stderr)
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    proc.wait(timeout=20)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
                return 124
            time.sleep(poll)
        reader.join(timeout=5)
        return proc.returncode
    finally:
        if sink:
            sink.close()


# ── 6. smoke check before publish ────────────────────────────────────────────
def smoke(dmg: Path, version: str, build: str, *, run=Run) -> list[str]:
    """Problems with DMG; empty means it may be published."""
    def ok(cmd: list[str]) -> bool:
        return run(cmd, check=False, capture_output=True, text=True).returncode == 0

    if not dmg.is_file():
        return [f"{dmg} does not exist"]
    problems = []
    if not ok(["xcrun", "stapler", "validate", str(dmg)]):
        problems.append(f"{dmg.name}: no valid notarization ticket stapled (xcrun stapler validate)")
    mount = Path(tempfile.mkdtemp(prefix="fichero-smoke-"))
    if not ok(["hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", str(mount), str(dmg)]):
        mount.rmdir()
        return [*problems, f"{dmg.name}: could not be mounted read-only"]
    try:
        apps = sorted(mount.glob("*.app"))
        if not apps:
            return [*problems, f"{dmg.name}: no .app inside"]
        app = apps[0]
        if not ok(["codesign", "--verify", "--deep", "--strict", str(app)]):
            problems.append(f"{app.name}: codesign --verify --deep --strict failed")
        if not ok(["spctl", "-a", "-t", "exec", str(app)]):
            problems.append(f"{app.name}: Gatekeeper (spctl -a) rejects it")
        info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
        got = (str(info.get("CFBundleShortVersionString")), str(info.get("CFBundleVersion")))
        if got != (version, str(build)):
            problems.append(f"{app.name}: carries {got[0]} ({got[1]}), the stamp is {version} ({build})")
        stamp = (app / "Contents" / "Resources" / "Fichero Server.app" / "Contents" / "Resources" / "app"
                 / "fichero_server" / "release-stamp.txt")
        if not stamp.is_file():
            problems.append(f"{app.name}: its engine has no release stamp (#6723), so it would report the contract version")
        else:
            engine = tuple(stamp.read_text().split())
            if engine != got:
                problems.append(f"{app.name}: its engine is stamped {' ('.join(engine)}"
                                f"{')' if len(engine) > 1 else ''}, the app is {got[0]} ({got[1]})")
    finally:
        run(["hdiutil", "detach", str(mount), "-force"], check=False, capture_output=True)
        try:
            mount.rmdir()
        except OSError:
            pass
    return problems


# ── 7. notify ────────────────────────────────────────────────────────────────
def notify_script(handle: str, message_file: Path) -> str:
    h = handle.replace("\\", "").replace('"', "")
    return (
        "with timeout of 30 seconds\n"
        '  tell application "Messages"\n'
        "    set svc to 1st account whose service type = iMessage\n"
        f'    send (read POSIX file "{message_file}" as «class utf8») to participant "{h}" of svc\n'
        "  end tell\n"
        "end timeout\n"
    )


def notify(message: str, *, env=os.environ, popen=subprocess.Popen) -> bool:
    """Text the owner in the background; never blocks, never fails the lane.
    The handle comes only from FICHERO_NOTIFY_IMESSAGE (unset = no text)."""
    handle = env.get("FICHERO_NOTIFY_IMESSAGE", "").strip()
    if not handle:
        return False
    fd, name = tempfile.mkstemp(prefix="fichero-notify-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(message)
    popen(["osascript", "-e", notify_script(handle, Path(name))], stdout=subprocess.DEVNULL,
          stderr=subprocess.DEVNULL, start_new_session=True)
    return True


# ── 8. summary ───────────────────────────────────────────────────────────────
def record(summary: Path, name: str, status: str, reason: str = "") -> None:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    with summary.open("a", encoding="utf-8") as fh:
        fh.write(f"{name}\t{status}\t{' '.join(reason.split())}\n")


def summary_rows(summary: Path) -> list[tuple[str, str, str]]:
    """Last record per part wins, in first-seen order; PENDING was never reached."""
    rows: dict[str, tuple[str, str]] = {}
    if summary.exists():
        for line in summary.read_text(encoding="utf-8").splitlines():
            name, status, reason = (line.split("\t") + ["", ""])[:3]
            rows[name] = (status, reason)
    return [(n, "SKIPPED", "not reached") if s == "PENDING" else (n, s, r) for n, (s, r) in rows.items()]


def summary_table(summary: Path) -> str:
    rows = summary_rows(summary)
    width = max([len(n) for n, _, _ in rows] + [4])
    return "\n".join(f"{n:<{width}}  {s:<7}  {r}".rstrip() for n, s, r in rows)


# ── 9. morning release ───────────────────────────────────────────────────────
def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def acquire_lock(path: Path, pid: int, *, alive=pid_alive) -> bool:
    """One morning run at a time. A lock left by a dead run is taken over."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            holder = int(path.read_text().strip() or 0)
        except (OSError, ValueError):
            holder = 0
        if holder and alive(holder):
            return False
        path.unlink(missing_ok=True)
        return acquire_lock(path, pid, alive=lambda _p: True)
    with os.fdopen(fd, "w") as fh:
        fh.write(str(pid))
    return True


def new_commits(ref: str, *, run=Run) -> tuple[int, str]:
    """(commits on REF since the newest release tag, that tag)."""
    tags = run(["git", "-C", str(ROOT), "tag", "-l", "v*", "--sort=-creatordate"],
               check=False, capture_output=True, text=True).stdout.split()
    if not tags:
        return -1, ""
    out = run(["git", "-C", str(ROOT), "rev-list", "--count", f"{tags[0]}..{ref}"],
              check=False, capture_output=True, text=True)
    return (int(out.stdout.strip()) if out.returncode == 0 else -1), tags[0]


def may_publish(rows: list[tuple[str, str, str]], dmgs: list[Path], version: str, build: str,
                *, smoke_fn=smoke) -> tuple[bool, str]:
    """The morning run publishes only a DMG that built and smokes clean;
    a failed TestFlight part does not stop the publish."""
    dmg = next((r for r in rows if r[0] == "DMG"), None)
    if dmg is None or dmg[1] != "OK":
        return False, f"DMG part {dmg[1] if dmg else 'missing'}: {dmg[2] if dmg else ''}".rstrip(": ")
    problems = [p for d in dmgs if d.exists() or d.name == "Fichero.dmg" for p in smoke_fn(d, version, build)]
    if problems:
        return False, "smoke failed: " + "; ".join(problems)
    return True, "DMG built and smoke clean"


def publish(cmd: list[str], cwd: Path, summary: Path, label: str, *, run=Run) -> bool:
    """Run publish-release.sh and record the Publish part from its exit status
    (it writes no summary row of its own; set -e makes the status the verdict)."""
    ok = run(cmd, cwd=str(cwd), check=False).returncode == 0
    record(summary, "Publish", "OK" if ok else "FAILED",
           f"published {label}" if ok else "publish-release.sh stopped; see the log")
    return ok


# ── release defaults (#6590) ─────────────────────────────────────────────────
def _has_section(text: str, heading: str) -> bool:
    return re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*$", text, re.MULTILINE) is not None


_SPEC_TYPES = ("spec", "test", "chore", "ci", "docs", "style")
_GH_QUERY = ("query($owner:String!,$name:String!){repository(owner:$owner,name:$name){%s}}")
_GH_ISSUE = "i%d:issue(number:%d){title state milestone{title} labels(first:30){nodes{name}}}"
ISSUE_CACHE_MAX = 500
ISSUE_CACHE = ROOT / "build" / "releases" / "issue-cache.json"
MILESTONES = ROOT / "docs" / "contributor_manual" / "specs" / "milestones.txt"  # the one plan's order (#8514)
SPECS_DIR = "docs/contributor_manual/specs"


def read_issues(numbers: list[int], *, run=Run, cache_file: Path = ISSUE_CACHE
                ) -> dict[int, dict] | None:
    """{number: {title, state, milestone, labels}} through GitHub's CLI, one batched query for
    the numbers not cached (closed issues are cached by number). None when GitHub cannot be
    read; the notes then say so and the release goes on."""
    import json
    try:
        cached = {int(k): v for k, v in json.loads(cache_file.read_text()).items()}
    except (OSError, ValueError):
        cached = {}
    found = {n: cached[n] for n in numbers if n in cached}
    todo = [n for n in numbers if n not in found]
    if todo:
        query = _GH_QUERY % " ".join(_GH_ISSUE % (n, n) for n in todo)
        try:
            out = run(["gh", "api", "graphql", "-F", "owner={owner}", "-F", "name={repo}",
                       "-f", f"query={query}"], capture_output=True, text=True, check=False, timeout=60)
            # gh exits 1 when the reply carries `errors` (a cited number that is a PR or does not
            # exist comes back null beside them), so the reply is read whatever the exit code.
            repo = json.loads(out.stdout)["data"]["repository"]
            if not isinstance(repo, dict):
                return None
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
            return None
        for n in todo:
            raw = repo.get(f"i{n}")
            if raw is None:  # a number that is not an issue (a PR, a typo): nothing to say about it
                continue
            found[n] = {"title": raw["title"], "state": raw["state"].lower(),
                        "milestone": (raw["milestone"] or {}).get("title"),
                        "labels": [x["name"] for x in raw["labels"]["nodes"]]}
        closed = {n: v for n, v in {**cached, **found}.items() if v["state"] == "closed"}
        closed = dict(sorted(closed.items())[-ISSUE_CACHE_MAX:])  # the newest numbers; the cache cannot grow without bound
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(closed))
        except OSError:
            pass  # the cache is only a speedup
    return found


def _plain(title):
    """A milestone title without its build-order number (#8649); mirrors fichero_builder.target_milestones.milestone_name."""
    return re.sub(r"^\s*\d{1,3}\s+", "", title or "", count=1).strip()


def milestone_order(text: str) -> list[str]:
    """Milestone names from milestones.txt, top to bottom (fichero_builder.target_milestones, the one reader)."""
    sys.path.insert(0, str(ROOT / "fichero-builder"))
    from fichero_builder import target_milestones
    return [target_milestones.milestone_name(n) for n in target_milestones.parse(text)]  # "13 x" is "x" (#8649)


def commit_range(version: str, run=Run) -> tuple[list[dict], str, list[str]]:
    """(commits on HEAD since the newest v* tag that is not v<version>, newest first, each
    {subject, body}; that tag without its v; the spec files changed in the range)."""
    git = ["git", "-C", str(ROOT)]
    tags = [t for t in run(git + ["tag", "-l", "v*", "--sort=-creatordate"],
                           check=False, capture_output=True, text=True).stdout.split()
            if t != f"v{version}"]
    rng = f"{tags[0]}..HEAD" if tags else "HEAD"
    out = run(git + ["log", "--no-merges", "--format=%s%x1f%b%x1e", rng],
              check=False, capture_output=True, text=True).stdout
    commits = []
    for rec in out.split("\x1e"):
        if rec.strip():
            subject, _, body = rec.strip("\n").partition("\x1f")
            commits.append({"subject": subject, "body": body})
    specs: list[str] = []
    if tags:
        names = run(git + ["diff", "--name-only", rng.replace("..", "..."), "--", SPECS_DIR],
                    check=False, capture_output=True, text=True).stdout.split()
        specs = [n for n in names if n.endswith(".md")]
    return commits, (tags[0][1:] if tags else ""), specs


def _trailers(commit: dict, key: str) -> list[str]:
    return [m.strip() for m in re.findall(rf"^{key}:[ \t]*(.+)$", commit["body"], re.MULTILINE)]


# Builder, harness and CI work is counted in one "Builder and test improvements" line, never listed
# item by item (#8511). Its milestone and commit scopes are named here.
INTERNAL_MILESTONES = ("Dev & Build Harness",)
INTERNAL_SCOPES = ("builder", "harness", "ci", "test", "tests")
_KIND_LABEL = {"fix": "Fixed", "feat": "New", "perf": "Improved"}


def _is_internal(subject: str) -> bool:
    m = re.match(r"^(\w+)(?:\(([^)]*)\))?!?:", subject)
    return m is not None and (m.group(1) in ("test", "ci") or (m.group(2) or "") in INTERNAL_SCOPES)


def _commit_line(subject: str) -> str | None:
    m = re.match(r"^(\w+)(?:\(([^)]*)\))?!?:\s*(.+)$", subject)
    if not m:
        return "- Changed: " + subject.strip()[:240]
    kind, _scope, text = m.groups()
    if kind in _SPEC_TYPES:
        return None  # not user-facing
    return f"- {_KIND_LABEL.get(kind, 'Changed')}: {text.strip()[:240]}"


def build_notes(commits: list[dict], issues: dict[int, dict] | None, specs: list[tuple[str, str]],
                order: list[str]) -> str:
    """The body of a release's notes, from the record: milestones with their issues, other
    changes, specs, a "What's new" on top and a "Test this" list. specs is [(path, text)] of
    the spec files changed in the range; issues None means GitHub could not be read."""
    refs: dict[int, int] = {}      # issue -> commits citing it
    plain: list[str] = []          # commits with no issue
    internal = 0                   # builder, harness, CI and tests-only items: one count line
    for c in commits:
        nums = sorted({int(n) for n in re.findall(r"#(\d+)", c["subject"] + "\n" + c["body"])})
        for n in nums:
            refs[n] = refs.get(n, 0) + 1
        if nums and issues is not None:
            continue  # the issues it cites say what it did
        if _is_internal(c["subject"]):
            internal += 1
        elif (line := _commit_line(c["subject"])) and line not in plain:
            plain.append(line)
    sections: dict[str, list[int]] = {}
    unread: list[int] = []
    for n in sorted(refs):
        if issues is None or n not in issues:
            unread.append(n)
        elif _plain(issues[n]["milestone"]) in INTERNAL_MILESTONES:
            if issues[n]["state"] == "closed":
                internal += 1
        else:
            sections.setdefault(issues[n]["milestone"] or "No milestone", []).append(n)
    weight = {m: sum(refs[n] for n in ns) for m, ns in sections.items()}
    names = sorted(sections, key=lambda m: (order.index(_plain(m)) if _plain(m) in order else len(order), -weight[m], m))
    # only what landed in this release: an open issue is a change nobody has shipped yet
    shipped = {m: [n for n in sections[m] if issues[n]["state"] == "closed"] for m in sections}  # type: ignore[index]

    out: list[str] = []
    top = [m for m in sorted(sections, key=lambda m: (-len(shipped[m]), names.index(m))) if shipped[m]][:5]
    if top:
        out += ["### What's new", ""] + [
            f"- {m}: {len(shipped[m])} {'thing' if len(shipped[m]) == 1 else 'things'} finished." for m in top] + [""]
    elif issues is None:
        out += ["### What's new", "", "- The issues could not be read from GitHub; the changes are listed below.", ""]
    for m in names:
        if shipped[m]:
            out += [f"### {m}", ""] + [
                f"- {issues[n]['title']} (#{n})" for n in shipped[m]] + [""]  # type: ignore[index]
    if unread:
        out += ["### Issues not read", "",
                "GitHub could not be read, so these are only numbers: " + ", ".join(f"#{n}" for n in unread) + ".", ""]
    if plain or internal:
        out += ["### Other changes", ""] + plain
        if internal:
            out += [f"- Builder and test improvements: {internal} {'change' if internal == 1 else 'changes'}."]
        out += [""]
    ids = [i for c in commits for i in _trailers(c, "Behaviour")]
    changes = [t for c in commits for t in _trailers(c, "Spec-change") if t.lower() != "none"]
    spec_lines = []
    for path, text in specs:
        done = [i for i in dict.fromkeys(ids)
                if re.search(rf"`{re.escape(i)}`[^\n]*\[OK\]", text)]
        spec_lines.append(f"- {path}" + (f": now working: {', '.join(done)}" if done else ""))
    if spec_lines or changes:
        out += ["### Specs", ""] + spec_lines + [f"- Spec change: {t}" for t in dict.fromkeys(changes)] + [""]
    test = sorted(n for m in names for n in shipped[m] if {"manager-check", "owner-test", "needs-your-test"} & set(issues[n]["labels"]))  # type: ignore[index]
    if test:
        out += ["### Test this", ""] + [f"- {issues[n]['title']} (#{n})" for n in test] + [""]  # type: ignore[index]
    # one line per milestone that still has open issues in the range: its progress, never its issues
    progress = [f"- {m}: {len(shipped[m])} of {len(sections[m])} done." for m in names
                if m != "No milestone" and len(shipped[m]) < len(sections[m])]
    if progress:
        out += ["### Still being worked on", ""] + progress + [""]
    return "\n".join(out).strip("\n") + "\n" if out else "- Maintenance release: no user-facing changes.\n"


def changelog_day(version: str) -> str:
    return "-".join(version.split("-")[0].split(".")[:3])


def auto_notes(version: str, notes: str, changelog: str, body: str, prev: str) -> tuple[str, str]:
    """Add the version's section to the notes and the day's to the changelog when absent.
    A section that exists (hand-written) is returned untouched."""
    day = changelog_day(version)

    def put(text: str, heading: str, intro: str) -> str:
        if _has_section(text, heading):
            return text
        if heading == day and re.search(r"^## Unreleased\b", text, re.MULTILINE):
            # what the stamp does: the hand-written Unreleased content becomes the day's entry
            return text.replace("## Unreleased\n", f"## Unreleased\n\n## {heading}\n", 1)
        block = f"## {heading}\n{intro}{body}\n"
        m = re.search(r"^## ", text, re.MULTILINE)
        return text[: m.start()] + block + text[m.start():] if m else text.rstrip("\n") + "\n\n" + block

    since = f"What changed since {prev}.\n\n" if prev else ""
    return put(notes, version, since), put(changelog, day, "\n")


def appcast_has_build(build: int, *, feed=fetch_feed) -> bool:
    try:
        return build in published_builds(feed(), [])
    except Exception:  # noqa: BLE001 (an unreadable feed is not proof)
        return False


def _wait_until(check, minutes: float, ok: str, fail: str, *, sleep, interval: float) -> tuple[bool, str]:
    tries = max(1, int(minutes * 60 / interval))
    for attempt in range(tries):
        if check():
            return True, ok
        if attempt + 1 < tries:
            sleep(interval)
    return False, fail.format(minutes=minutes)


def wait_for_appcast(build: int, minutes: float, *, has=appcast_has_build, sleep=time.sleep,
                     interval: float = 30.0) -> tuple[bool, str]:
    return _wait_until(lambda: has(build), minutes, f"  live appcast carries build {build}",
                       f"error: build {build} is not in the live appcast at {FEED_URL} after {{minutes:g}} minutes",
                       sleep=sleep, interval=interval)


def site_names_version(version: str, *, page=lambda: fetch_feed(SITE_URL)) -> bool:
    try:
        # a version that is only the front of a longer one (2026.12.17 inside 2026.12.17.2) is not a match
        return re.search(rf"(?<![\w.]){re.escape(version)}(?![\w.]*\d)", page()) is not None
    except Exception:  # noqa: BLE001 (an unreadable page is not proof)
        return False


def wait_for_site(version: str, minutes: float, *, has=site_names_version, sleep=time.sleep,
                  interval: float = 30.0) -> tuple[bool, str]:
    """#8106: a pushed tubb.ca repo is not a deployed site; the Site row is OK only when the live page names the version."""
    return _wait_until(lambda: has(version), minutes, f"  live site names version {version}",
                       f"error: version {version} is not on the live page {SITE_URL} after {{minutes:g}} minutes",
                       sleep=sleep, interval=interval)


# ── CLI ──────────────────────────────────────────────────────────────────────
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("disk")
    d.add_argument("stage")
    d.add_argument("--need-gb", type=float, default=float(os.environ.get("FICHERO_RELEASE_MIN_FREE_GB", "15")))
    wb = sub.add_parser("withdraw-build")
    wb.add_argument("build", type=int)
    sub.add_parser("next-build").add_argument("--xcconfig", type=Path, default=XCCONFIG)
    sub.add_parser("check-build").add_argument("build", type=int)
    sub.add_parser("asc-key").add_argument("path", type=Path)
    i = sub.add_parser("ios-preflight")
    for a in ("project", "scheme", "config", "tier"):
        i.add_argument(a)
    w = sub.add_parser("watchdog")
    w.add_argument("--idle-seconds", type=float,
                   default=60 * float(os.environ.get("FICHERO_UPLOAD_IDLE_MINUTES", "30")))
    w.add_argument("--log", type=Path)
    w.add_argument("--label", default="", help="a progress line a minute under this name (mac-export)")
    w.add_argument("--watch", action="append", default=[], help="a dir where the package is written (repeat)")
    w.add_argument("command", nargs=argparse.REMAINDER)
    s = sub.add_parser("smoke")
    s.add_argument("dmg", type=Path)
    s.add_argument("version")
    s.add_argument("build")
    sub.add_parser("notify").add_argument("message")
    pt = sub.add_parser("part")
    pt.add_argument("name")
    pt.add_argument("status", choices=STATUSES)
    pt.add_argument("reason", nargs="?", default="")
    sub.add_parser("summary")
    lk = sub.add_parser("lock")
    lk.add_argument("path", type=Path)
    lk.add_argument("pid", type=int)
    sub.add_parser("new-commits").add_argument("ref")
    pb = sub.add_parser("publish")
    pb.add_argument("cwd", type=Path)
    pb.add_argument("label")
    pb.add_argument("command", nargs=argparse.REMAINDER)
    mp = sub.add_parser("may-publish")
    mp.add_argument("version")
    mp.add_argument("build")
    mp.add_argument("dmgs", type=Path, nargs="+")
    sub.add_parser("check-stamp").add_argument("version")
    sub.add_parser("auto-notes").add_argument("version")
    va = sub.add_parser("verify-appcast")
    va.add_argument("build", type=int)
    va.add_argument("--minutes", type=float, default=float(os.environ.get("FICHERO_APPCAST_WAIT_MINUTES", "10")))
    vs = sub.add_parser("verify-site")
    vs.add_argument("version")
    vs.add_argument("--minutes", type=float, default=float(os.environ.get("FICHERO_SITE_WAIT_MINUTES", "10")))
    a = p.parse_args(argv)
    summary_file = Path(os.environ.get("FICHERO_RELEASE_SUMMARY", ROOT / "build" / "releases" / "summary.tsv"))

    if a.cmd == "disk":
        ok, msg = ensure_disk(a.stage, a.need_gb)
    elif a.cmd == "withdraw-build":
        withdraw_build(a.build)
        print(f"  build {a.build} recorded as withdrawn in {WITHDRAWN.relative_to(ROOT)}; commit that file")
        return 0
    elif a.cmd in ("next-build", "check-build"):
        try:
            pub = published()
        except RuntimeError as exc:
            print(exc, file=sys.stderr)
            return 1
        if a.cmd == "next-build":
            print(next_build(committed_build(a.xcconfig), pub))
            return 0
        problem = build_problem(a.build, pub)
        ok, msg = problem is None, problem or f"  build {a.build} is above every published build"
    elif a.cmd == "asc-key":
        ok, msg = ensure_key(a.path)
    elif a.cmd == "ios-preflight":
        ok, msg = ios_preflight(a.project, a.scheme, a.config, a.tier)
    elif a.cmd == "watchdog":
        cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
        return watchdog(cmd, a.idle_seconds, a.log, label=a.label, watch=tuple(a.watch))
    elif a.cmd == "smoke":
        problems = smoke(a.dmg, a.version, a.build)
        ok = not problems
        msg = f"  smoke OK: {a.dmg.name}" if ok else "error: refusing to publish:\n  " + "\n  ".join(problems)
    elif a.cmd == "notify":
        notify(a.message)
        return 0
    elif a.cmd == "part":
        summary_file.parent.mkdir(parents=True, exist_ok=True)
        record(summary_file, a.name, a.status, a.reason)
        return 0
    elif a.cmd == "lock":
        ok = acquire_lock(a.path, a.pid)
        msg = "  lock taken" if ok else f"another morning release holds {a.path}; exiting"
    elif a.cmd == "new-commits":
        count, tag = new_commits(a.ref)
        print(f"{count} {tag}")
        return 0 if count >= 0 else 1
    elif a.cmd == "publish":
        summary_file.parent.mkdir(parents=True, exist_ok=True)
        return 0 if publish(a.command, a.cwd, summary_file, a.label) else 1


    elif a.cmd == "auto-notes":
        rn, cl = ROOT / "RELEASE_NOTES.md", ROOT / "CHANGELOG.md"
        commits, prev, spec_paths = commit_range(a.version)
        have = (_has_section(rn.read_text(), a.version)
                and _has_section(cl.read_text(), changelog_day(a.version)))
        if not have:
            nums = sorted({int(n) for c in commits for n in re.findall(r"#(\d+)", c["subject"] + "\n" + c["body"])})
            issues = read_issues(nums) if nums else {}
            if issues is None:
                print("  issues not read: GitHub was not reachable", file=sys.stderr)
            specs = [(p, (ROOT / p).read_text()) for p in spec_paths if (ROOT / p).exists()]
            order = milestone_order(MILESTONES.read_text()) if MILESTONES.exists() else []
            body = build_notes(commits, issues, specs, order)
        else:
            body = ""
        for path, new in zip((rn, cl), auto_notes(a.version, rn.read_text(), cl.read_text(), body, prev)):
            if new != path.read_text():
                path.write_text(new)
                print(f"  wrote an auto-generated section into {path.name}")
        return 0
    elif a.cmd == "check-stamp":
        problem = stamp_problem(a.version)
        ok, msg = problem is None, problem or f"  stamp OK: app and engine are at {a.version}"
    elif a.cmd == "verify-appcast":
        ok, msg = wait_for_appcast(a.build, a.minutes)
    elif a.cmd == "verify-site":
        ok, msg = wait_for_site(a.version, a.minutes)
    elif a.cmd == "may-publish":
        ok, msg = may_publish(summary_rows(summary_file), a.dmgs, a.version, a.build)
    else:
        print(summary_table(summary_file))
        return 0
    print(msg, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
