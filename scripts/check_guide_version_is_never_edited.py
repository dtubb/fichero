#!/usr/bin/env python3
"""A shipped reading guide's content never changes under the same id and version (#9564, `guides.data.versions-never-edited`).

`resources/guides/ledger.json` maps `<id>@<version>` to the SHA-256 of each shipped guide's content. This fails when:
a shipped guide is not in the ledger, a ledger hash differs from the guide's content (an edit with no new version), or a ledger
entry has no guide file any more. A guide that does not load fails too, naming the file.

Run: python scripts/check_guide_version_is_never_edited.py [--record] [--self-test]
`--record` adds the shipped guides that are missing from the ledger; it never rewrites an existing entry.
Exit 0 ok, 1 a defect. Needs PyYAML and pydantic (the engine's environment).
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SRC = ROOT / "fichero-server" / "src" / "fichero_server"
_spec = importlib.util.spec_from_file_location("reading_guides", _SRC / "recipes" / "guides.py")
guides = importlib.util.module_from_spec(_spec)
sys.modules["reading_guides"] = guides  # pydantic resolves annotations through sys.modules
_spec.loader.exec_module(guides)


def problems(directory: Path, ledger_path: Path) -> list[str]:
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    out: list[str] = []
    shipped: dict[str, str] = {}
    for path in sorted(directory.glob("*.yaml")):
        try:
            guide = guides.load(path)
        except guides.GuideError as err:
            out.append(f"{path.name}: {err}")
            continue
        if guide["status"] == "shipped":
            shipped[f"{guide['id']}@{guide['version']}"] = guides.content_hash(guide)
    for key, digest in shipped.items():
        if key not in ledger:
            out.append(f"{key}: shipped but not in the ledger (run with --record)")
        elif ledger[key] != digest:
            out.append(f"{key}: content changed with the version unchanged; make a new version")
    for key in ledger:
        if key not in shipped:
            out.append(f"{key}: in the ledger but no shipped guide has this id and version")
    return out


def record(directory: Path, ledger_path: Path) -> None:
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    for path in sorted(directory.glob("*.yaml")):
        guide = guides.load(path)
        if guide["status"] == "shipped":
            ledger.setdefault(f"{guide['id']}@{guide['version']}", guides.content_hash(guide))
    ledger_path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def self_test() -> list[str]:
    """Plant each defect in a scratch directory; the guard must name it, and a clean one must pass."""
    import yaml

    base = {"id": "g", "version": 1, "title": "G", "status": "shipped", "layer": "tradition", "suits": {"scripts": ["Latn"]},
            "sources": [{"id": "s", "reference": "R", "identifier": "https://example.org", "read": "pages"}],
            "abbreviations": [{"id": "r", "text": "t", "steps": ["read"], "citations": [{"kind": "literature", "source": "s", "locator": "p. 1"}]}]}
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "g.v1.yaml").write_text(yaml.safe_dump(base), encoding="utf-8")
        ledger = d / "ledger.json"
        ledger.write_text("{}", encoding="utf-8")
        if not any("not in the ledger" in p for p in problems(d, ledger)):
            failures.append("a shipped guide missing from the ledger was not caught")
        record(d, ledger)
        if problems(d, ledger):
            failures.append(f"a recorded guide failed: {problems(d, ledger)}")
        edited = json.loads(json.dumps(base))
        edited["abbreviations"][0]["text"] = "changed"
        (d / "g.v1.yaml").write_text(yaml.safe_dump(edited), encoding="utf-8")
        if not any("content changed" in p for p in problems(d, ledger)):
            failures.append("an edit with an unchanged version was not caught")
        (d / "g.v1.yaml").unlink()
        if not any("no shipped guide" in p for p in problems(d, ledger)):
            failures.append("a ledger entry whose guide is gone was not caught")
    return failures


def main(argv: list[str]) -> int:
    directory, ledger = guides.GUIDES_DIR, guides.GUIDES_DIR / "ledger.json"
    if "--self-test" in argv:
        bad = self_test()
        print("\n".join(bad) or "self-test ok")
        return 1 if bad else 0
    if "--record" in argv:
        record(directory, ledger)
    found = problems(directory, ledger)
    print("\n".join(found) or "guide ledger ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
