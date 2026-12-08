#!/usr/bin/env python3
"""Fail when the committed Swift API client differs from a regeneration of the OpenAPI contract (#7309).

`fichero/fichero-api-client/Sources/FicheroAPIClient/Generated/{Client,Types}.swift` are written by the
swift-openapi-generator pinned in `tools/openapi-generator/Package.swift`, from the package's `openapi.json` and
`openapi-generator-config.yaml`. No build step writes them, so a route changed without regenerating leaves the app
compiled against the old contract. This regenerates into a temp dir with the pinned tool, writes nothing under the
repo, and compares byte for byte.

    python scripts/check_swift_client_current.py [--self-test]

Exit codes:
    0  the committed client is exactly what the pinned generator writes
    1  it differs, or the generator is not pinned with `exact:`: run `tools/openapi-generator/regenerate.sh` and commit
    0  also when the generator cannot run here (no network, jailed runner): prints "skipped: generator cannot run
       here (<reason>)". A real mismatch still exits 1.
"""

from __future__ import annotations

import difflib
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGENERATE = ROOT / "tools" / "openapi-generator" / "regenerate.sh"
COMMITTED = (
    ROOT
    / "fichero"
    / "fichero-api-client"
    / "Sources"
    / "FicheroAPIClient"
    / "Generated"
)
TOOL_MANIFEST = ROOT / "tools" / "openapi-generator" / "Package.swift"
FILES = ("Client.swift", "Types.swift")
FIX = "tools/openapi-generator/regenerate.sh"

Generate = Callable[[Path], None]


class Blind(Exception):
    """An input could not be read or built. The check has gone blind; it has not passed."""


def run_generator(out: Path) -> None:
    done = subprocess.run(
        [str(REGENERATE), str(out)], capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise Blind(f"{FIX} exited {done.returncode}: {done.stderr.strip()[-600:]}")


def pin_problem(manifest: str) -> str | None:
    """The generator must be one exact version, or two machines write different code."""
    line = next(
        (
            ln
            for ln in manifest.splitlines()
            if "swift-openapi-generator" in ln and ".package(" in ln
        ),
        None,
    )
    if line is None:
        return "tools/openapi-generator/Package.swift has no swift-openapi-generator dependency"
    if not re.search(r'exact:\s*"\d+\.\d+\.\d+"', line):
        return (
            f'the generator must be pinned with exact: "x.y.z", found: {line.strip()}'
        )
    return None


def compare(
    committed: Path, tool_manifest: Path, generate: Generate
) -> tuple[int, list[str]]:
    """Return (exit code, message lines)."""
    try:
        problem = pin_problem(tool_manifest.read_text(encoding="utf-8"))
        if problem:
            return 1, [f"✗ {problem}."]
        with tempfile.TemporaryDirectory(prefix="swift-client-") as tmp:
            out = Path(tmp)
            generate(out)
            drifted: list[str] = []
            for name in FILES:
                expected = (out / name).read_text(encoding="utf-8")
                path = committed / name
                actual = path.read_text(encoding="utf-8") if path.exists() else ""
                if actual != expected:
                    drifted.append(name)
                    diff = difflib.unified_diff(
                        actual.splitlines(),
                        expected.splitlines(),
                        f"committed/{name}",
                        f"regenerated/{name}",
                        lineterm="",
                        n=0,
                    )
                    drifted.extend(f"    {ln[:160]}" for _, ln in zip(range(12), diff))
    except Blind as exc:
        return 2, [f"✗ BLIND: cannot compare the generated Swift client: {exc}"]
    except Exception as exc:  # noqa: BLE001 — any failure to read or build is blindness, never a pass
        return 2, [f"✗ BLIND: cannot compare the generated Swift client: {exc!r}"]
    if not drifted:
        return 0, ["✓ Swift client current with the OpenAPI contract."]
    return 1, [
        f"✗ The committed Swift client differs from the OpenAPI contract (drifted: "
        f"{', '.join(n for n in drifted if n in FILES)}). Run:\n    {FIX}\nand commit the result.",
        *drifted,
    ]


def self_test() -> int:
    """Prove the check goes green on a match and red on a one-byte drift, a missing file, a loose pin."""
    pinned = 'dependencies: [.package(url: "https://github.com/apple/swift-openapi-generator", exact: "1.12.2")]'
    loose = 'dependencies: [.package(url: "https://github.com/apple/swift-openapi-generator", from: "1.12.2")]'
    contents = {"Client.swift": "client\n", "Types.swift": "types\n"}

    def writer(data: dict[str, str]) -> Generate:
        def generate(out: Path) -> None:
            for name, text in data.items():
                (out / name).write_text(text, encoding="utf-8")

        return generate

    def broken(_: Path) -> None:
        raise Blind("no swift")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        committed = root / "Generated"
        committed.mkdir()
        manifest = root / "Package.swift"
        manifest.write_text(pinned, encoding="utf-8")
        for name, text in contents.items():
            (committed / name).write_text(text, encoding="utf-8")

        def code(generate: Generate) -> tuple[int, list[str]]:
            return compare(committed, manifest, generate)

        assert code(writer(contents))[0] == 0, "a matching client must pass"
        status, lines = code(writer({**contents, "Types.swift": "types!\n"}))
        assert status == 1 and FIX in lines[0], (
            "a one-byte drift must fail and name the regenerate command"
        )
        assert code(writer({**contents, "Extra.swift": "x"}))[0] == 0, (
            "files the config does not list are ignored"
        )
        (committed / "Client.swift").unlink()
        assert code(writer(contents))[0] == 1, "a missing committed file must fail"
        (committed / "Client.swift").write_text(
            contents["Client.swift"], encoding="utf-8"
        )
        assert code(broken)[0] == 2, (
            "a generator that cannot run must be BLIND, not green"
        )
        manifest.write_text(loose, encoding="utf-8")
        assert code(writer(contents))[0] == 1, (
            "a generator range instead of exact: must fail"
        )
    print("check_swift_client_current self-test: OK")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    status, lines = compare(COMMITTED, TOOL_MANIFEST, run_generator)
    if status == 2:
        reason = lines[0].removeprefix(
            "✗ BLIND: cannot compare the generated Swift client: "
        )
        print(f"skipped: generator cannot run here ({reason})")
        return 0
    print("\n".join(lines), file=sys.stdout if status == 0 else sys.stderr)
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
