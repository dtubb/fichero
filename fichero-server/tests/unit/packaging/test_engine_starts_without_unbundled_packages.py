"""The engine must start with ONLY the packages the embedded bundle carries.

2026-09-20: the 2026.09.19 DMG's embedded engine exited 250 on launch ("can't
reach server"). `api/routes/kg/sparql.py` gained a top-level `from rdflib import
Graph` (31e1a2f61) while `rdflib` was not in the briefcase `requires`. Every test
passed, because the development environment has rdflib installed.

The bundle holds exactly the briefcase `requires` list and whatever those
packages themselves require. So this test works that set out from pyproject.toml
and the installed metadata, then starts the engine's import in a fresh
interpreter where EVERY OTHER third-party module is unimportable. A module the
engine imports at start that the bundle would not carry fails here, by name,
instead of on a user's machine. (A first version blocked only the names
commented out of the list; it would have missed `networkx`, which was simply
never listed.)
"""

from __future__ import annotations

import importlib.metadata as md
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from packaging.markers import default_environment
from packaging.requirements import Requirement
from _scan_files import scan_rglob

SERVER_ROOT = Path(__file__).resolve().parents[3]
PYPROJECT = SERVER_ROOT / "pyproject.toml"

# Code that runs ONLY in a remote container, never in the embedded engine (#5472). The engine sends
# each file as a script, by path, and never imports it; the container installs what it needs. The
# third-party scan skips these files; `test_engine_never_imports_remote_only_code` pins that the
# engine does not import them at start. Each entry says why it is remote-only.
REMOTE_ONLY = {
    "src/fichero_server/remote_read/runner.py": (
        "the reading runner: one shard of a read package on Hugging Face Jobs or a Slurm array; "
        "remote_read/package.py copies it into the package's _fichero/. Its torch/transformers "
        "(reader: vlm) are the job's own dependencies. `iiif_fetch` is NOT a package: it is "
        "fichero_server/media/iiif_fetch.py, copied beside the runner into _fichero/ and put on "
        "sys.path by the runner itself."
    ),
    "src/fichero_server/training/hf_vision_lora_train.py": (
        "the LoRA trainer run INSIDE a Hugging Face Job (training/hf_jobs.py sends it as the Job's "
        "uv script); torch/transformers/peft/accelerate come from its own `# /// script` header."
    ),
}
REMOTE_ONLY_MODULES = {
    "fichero_server.remote_read.runner",
    "fichero_server.training.hf_vision_lora_train",
}

# Importable without being a bundled distribution: interpreter and test plumbing.
_ALWAYS_ALLOWED = {"fichero_server", "_distutils_hack", "pkg_resources", "setuptools", "sitecustomize", "usercustomize"}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _briefcase_requires() -> list[str]:
    text = PYPROJECT.read_text(encoding="utf-8")
    # The app block AND its macOS sub-block (the PyObjC frameworks live there).
    found: list[str] = []
    for header in (r"\[tool\.briefcase\.app\.fichero_server\]", r"\[tool\.briefcase\.app\.fichero_server\.macOS\]"):
        block = re.search(rf"^{header}\n(.*?)(?=^\[|\Z)", text, re.S | re.M)
        assert block, f"briefcase block {header} not found in pyproject.toml"
        requires = re.search(r"^requires = \[\n(.*?)^\]", block.group(1), re.S | re.M)
        assert requires, f"`requires` list not found in {header}"
        found += re.findall(r'^\s*"([^"]+)"', requires.group(1), re.M)
    return found


def _transitive_closure(seed: list[str]) -> set[str]:
    """`seed` plus everything those distributions require, as installed here."""
    env = default_environment()
    seen: set[str] = set()
    todo = [Requirement(r) for r in seed]
    while todo:
        req = todo.pop()
        name = _norm(req.name)
        if name in seen or (req.marker is not None and not req.marker.evaluate({**env, "extra": ""})):
            continue
        seen.add(name)
        try:
            deps = md.requires(req.name) or []
        except md.PackageNotFoundError:
            continue  # not installed here (a macOS-only or bundle-only package): nothing to walk
        for dep in deps:
            r = Requirement(dep)
            if r.marker is None or r.marker.evaluate({**env, "extra": ""}):
                todo.append(r)
    return seen


def _bundled_distributions() -> set[str]:
    """The briefcase `requires` list plus everything those distributions
    require, as installed here."""
    return _transitive_closure(_briefcase_requires())


def _kraken_bundle_config() -> dict:
    with open(PYPROJECT, "rb") as fh:
        data = tomllib.load(fh)
    return data["tool"]["fichero"]["kraken_bundle"]


def _kraken_bundle_names() -> set[str]:
    """#4959: Kraken ships via a SEPARATE build step
    (`scripts/install_kraken_into_engine_bundle.py`, reading
    `[tool.fichero.kraken_bundle]`), not the briefcase `requires` this file
    otherwise walks — so a kraken import must count as bundled only because
    THIS table says so, read fresh each time, never a hardcoded name here.
    "kraken", "htrmopo" and "lightning" are the only literal top-level imports
    the engine's own source writes (`kraken_runtime.py`; lightning since training
    on this Mac reaches Kraken's trainer through that seam, e9e0245a6); the rest of
    `missing_packages` are kraken's own transitive dependencies."""
    table = _kraken_bundle_config()
    missing = {_norm(Requirement(r).name) for r in table["missing_packages"]}
    assert "htrmopo" in missing, "kraken_runtime.py imports htrmopo directly for model fetch"
    assert "lightning" in missing, "kraken_runtime.train_recognition imports lightning's callbacks directly"
    return {"kraken", "htrmopo", "lightning"}


def _mlx_bundle_names() -> set[str]:
    """#4973/#5638: MLX, Whisper, YOLO and the other extras ship by their own build step
    (`scripts/install_mlx_into_engine_bundle.py`, reading `[tool.fichero.mlx_bundle]`), as Kraken does. Each
    distribution's import name is its name with dashes as underscores (mlx-vlm -> mlx_vlm, av, pypdf), read
    fresh from the table. The build's own import check (`check_engine_imports_bundled.py`) proves them against
    the real bundle."""
    with open(PYPROJECT, "rb") as fh:
        table = tomllib.load(fh)["tool"]["fichero"]["mlx_bundle"]
    names = [Requirement(r).name for r in (*table.get("no_deps_packages", ()), *table.get("missing_packages", ()))]
    return {_norm(n).replace("-", "_") for n in names}


def _bundled_import_names() -> set[str]:
    bundled = _bundled_distributions()
    names: set[str] = set()
    for module, dists in md.packages_distributions().items():
        if any(_norm(d) in bundled for d in dists):
            names.add(module)
    names |= _kraken_bundle_names()
    names |= _mlx_bundle_names()
    return names


def test_the_bundle_list_is_read_from_pyproject() -> None:
    dists = _bundled_distributions()
    assert {"rdflib", "pykeen", "fastapi", "duckdb"} <= dists, sorted(dists)[:40]
    assert "torch" in dists, "pykeen's own dependencies must be walked"


def test_kraken_bundle_list_never_repeats_a_briefcase_requires_name() -> None:
    """#4959: Kraken ships via a SEPARATE build step precisely because a
    single `pip` resolve refuses it (kraken pins scipy/click/rich/scikit-learn
    older than what `requires` already carries). If a future edit adds one of
    those names to BOTH lists, briefcase's own resolve would need to agree
    with the kraken step's `--no-deps`/normal split — catch that here, not at
    a failed release build."""
    table = _kraken_bundle_config()
    briefcase_names = {_norm(Requirement(r).name) for r in _briefcase_requires()}
    kraken_names = {_norm(Requirement(r).name) for r in table["missing_packages"]}
    kraken_names |= {_norm(Requirement(r).name) for r in table.get("no_deps_packages", [])}
    kraken_names.add("kraken")
    overlap = briefcase_names & kraken_names
    assert not overlap, (
        f"[tool.fichero.kraken_bundle] names a distribution briefcase `requires` "
        f"already resolves: {sorted(overlap)}"
    )


def test_kraken_own_requirements_are_all_actually_covered() -> None:
    """#4959 manager trial, 2026-09-20: a scratch-venv `pip --dry-run` could
    not see `torchvision` missing, because kraken installs `--no-deps` —
    which hides its OWN `Requires-Dist` from pip entirely. Reads kraken's
    real metadata (skipped if kraken is not installed in THIS dev
    environment — nothing to check against) and asserts every requirement
    name resolves somewhere: the briefcase `requires` closure, or the
    kraken_bundle table's own names, or the closure of its `missing_packages`
    (installed WITHOUT --no-deps, so their own transitive deps — like
    lightning's torchmetrics — land for free). `no_deps_packages` entries are
    NOT walked further: they are installed --no-deps on purpose, so anything
    only reachable through one of them needs its OWN explicit entry, exactly
    like torchvision did."""
    try:
        kraken_reqs = md.requires("kraken")
    except md.PackageNotFoundError:
        pytest.skip("kraken is not installed in this dev environment — nothing to check")
    if not kraken_reqs:
        pytest.skip("kraken reports no Requires-Dist metadata here")

    table = _kraken_bundle_config()
    env = default_environment()
    covered = _bundled_distributions()
    covered |= _transitive_closure(list(table["missing_packages"]))
    covered |= {_norm(Requirement(r).name) for r in table.get("no_deps_packages", [])}
    covered.add("kraken")

    missing = []
    for raw in kraken_reqs:
        req = Requirement(raw)
        if req.marker is not None and not req.marker.evaluate({**env, "extra": ""}):
            continue  # an extras-gated requirement (docs/pdf/test) — not part of a normal install
        name = _norm(req.name)
        if name not in covered:
            missing.append(name)

    assert not missing, (
        "kraken requires a package that is neither in the bundle nor in "
        f"[tool.fichero.kraken_bundle]: {sorted(missing)} — add it to "
        "missing_packages (or no_deps_packages if it must be pinned to an "
        "already-bundled package, like torchvision to torch)"
    )


def test_engine_imports_with_every_unbundled_package_blocked() -> None:
    allowed = sorted(_bundled_import_names() | _ALWAYS_ALLOWED)
    probe = f"""
import importlib.abc, importlib.machinery, sys
ALLOWED = set({allowed!r})
STDLIB = set(sys.stdlib_module_names)
class _Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        top = name.split('.')[0]
        if top in STDLIB or top in ALLOWED or top.startswith('_'):
            return None
        raise ModuleNotFoundError(f"No module named {{name!r}}: not in the embedded bundle (add its package to the briefcase requires, or import it lazily behind a guard)")
sys.meta_path.insert(0, _Block())
import fichero_server.api.uds_transport  # what the embedded engine imports at start
print("ENGINE IMPORT OK")
"""
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        cwd=str(SERVER_ROOT),
        env={**os.environ, "PYTHONPATH": str(SERVER_ROOT / "src")},
        timeout=600,
    )
    assert result.returncode == 0 and "ENGINE IMPORT OK" in result.stdout, (
        "the engine cannot start with only bundled packages:\n" + result.stderr[-2500:]
    )


@pytest.mark.macos_only(
    reason="the bundle's PyObjC requires (Quartz, Vision, Cocoa) install only on darwin, so off macOS their imports map to no bundled distribution"
)
def test_every_unguarded_third_party_import_is_bundled() -> None:
    """Start-up is not the only way to crash: a LAZY import inside a function that
    is not wrapped in try/except fails the first time that feature runs. Every
    third-party import in the engine's source must either be a bundled package or
    sit inside a `try` (a deliberate, optional dependency that degrades)."""
    import ast

    bundled = {m.lower() for m in _bundled_import_names() | _ALWAYS_ALLOWED}
    stdlib = set(sys.stdlib_module_names)
    first_party = {"fichero_server", "fichero_cli", "fichero_mcp", "__future__"}
    offenders: list[str] = []
    src = SERVER_ROOT / "src" / "fichero_server"
    for path in sorted(scan_rglob(src, "*.py")):
        if path.relative_to(SERVER_ROOT).as_posix() in REMOTE_ONLY:
            continue  # runs in a remote container, with its own dependencies
        tree = ast.parse(path.read_text(encoding="utf-8"))
        parents: dict[ast.AST, ast.AST] = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            guarded, p = False, node
            while p in parents:
                p = parents[p]
                if isinstance(p, ast.Try):
                    guarded = True
                    break
            for name in names:
                top = name.split(".")[0]
                if top in stdlib or top in first_party or top.lower() in bundled or guarded:
                    continue
                offenders.append(f"{path.relative_to(SERVER_ROOT)}:{node.lineno} imports {top!r}")
    assert not offenders, (
        "unguarded imports of packages the embedded bundle does not carry "
        "(add the package to the briefcase requires, or guard the import):\n  " + "\n  ".join(offenders)
    )


def test_remote_only_list_names_real_files() -> None:
    """A stale entry would excuse nothing, and a renamed file would drift from REMOTE_ONLY_MODULES,
    which the start-up check below looks for; both must name the same live files."""
    for rel in REMOTE_ONLY:
        assert (SERVER_ROOT / rel).is_file(), f"REMOTE_ONLY names a missing file: {rel}"
    as_modules = {rel.removeprefix("src/").removesuffix(".py").replace("/", ".") for rel in REMOTE_ONLY}
    assert as_modules == REMOTE_ONLY_MODULES
    # iiif_fetch, which the runner imports from beside itself, is first-party: shipped, not installed.
    assert (SERVER_ROOT / "src/fichero_server/media/iiif_fetch.py").is_file()


def test_engine_never_imports_remote_only_code() -> None:
    """WHY: the scan above skips REMOTE_ONLY files because the embedded engine never imports them;
    their transformers/peft are not in the bundle. If the engine's start-up ever imported one (a
    convenience `from ..remote_read.runner import parse_answer`, say), the app would crash on a
    user's Mac while this suite stayed green. Start the app module in a fresh interpreter and look."""
    probe = f"""
import sys
import fichero_server.api.main  # the engine's FastAPI app: everything it imports at start
hit = sorted(set({sorted(REMOTE_ONLY_MODULES)!r}) & set(sys.modules))
print("REMOTE-ONLY IMPORTED:", hit)
"""
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        cwd=str(SERVER_ROOT),
        env={**os.environ, "PYTHONPATH": str(SERVER_ROOT / "src")},
        timeout=600,
    )
    assert result.returncode == 0, result.stderr[-2500:]
    assert "REMOTE-ONLY IMPORTED: []" in result.stdout, result.stdout[-2500:]
