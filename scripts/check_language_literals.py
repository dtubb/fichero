#!/usr/bin/env python3
"""Fail on NEW language-specific literals in the engine's Python (#8480, #8479: the engine hardcodes no language).

Four detectors run over `fichero-server/src/fichero_server/**/*.py`:
  word-list    a module-level name that holds a language's words (stop words, pronouns, articles, months, weekdays, titles,
               copula, canonical verbs, abbreviations, number words, filler);
  lang-branch  a comparison of a language variable against a language code (`language == "es"`, `lang in ("en", "es")`) or
               a `source_is_english` flag;
  lang-key     a read of a Spanish record key (`"nombre"`, `"titulo"`, `"evento"`);
  en-column    a `*_en` field of a model (English as the one pivot language).
Today's sites are counted per file in `scripts/check_language_literals_known_gaps.json`. The list may only shrink: a count above
its baseline, or a file not in the list, fails; a count below its baseline fails too until the baseline is lowered, so the
fix is recorded. See docs/contributor_manual/architecture/language-literals-audit.md for each site and its fix.
`--self-test` proves each detector on a fixture.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
SRC = "fichero-server/src/fichero_server"
BASELINE = ROOT / "scripts" / "check_language_literals_known_gaps.json"

DETECTORS = {
    "word-list": re.compile(
        r"^_?[A-Z_]*(?:STOPWORDS|STOP_WORDS|PRONOUNS|ARTICLES|MONTHS|MONTH_NAMES|WEEKDAYS|HONORIFICS|TITLES|COPULA[A-Z_]*|"
        r"CANONICAL_VERBS|ABBREV[A-Z_]*|NUMBER_WORDS|FILLER[A-Z_]*|RELATIVE_DAYS|DATE_FILLER)[A-Z_]* *(?::[^=\n]*)?= ",
        re.M),
    "lang-branch": re.compile(
        r"\b\w*(?:lang|language)\w*\s*(?:==|!=|not in|in)\s*[(\[{]?\s*[\"'](?!und[\"'])[a-z]{2,3}[\"']|\bsource_is_english\b"),
    "lang-key": re.compile(r"[\"'](?:nombre|titulo|evento)[\"']"),
    "en-column": re.compile(r"^ +[a-z_]+_en *: ", re.M),
}


def count(text: str) -> dict[str, int]:
    out = {k: len(rx.findall(text)) for k, rx in DETECTORS.items()}
    return {k: v for k, v in out.items() if v}


def scan(root: Path) -> dict[str, dict[str, int]]:
    found = {}
    for p in sorted(scan_rglob(root / SRC, "*.py")):
        c = count(p.read_text(encoding="utf-8", errors="replace"))
        if c:
            found[p.relative_to(root).as_posix()] = c
    return found


def judge(found: dict, baseline: dict) -> list[str]:
    bad = []
    for f in sorted(set(found) | set(baseline)):
        for k in sorted(set(found.get(f, {})) | set(baseline.get(f, {}))):
            now, was = found.get(f, {}).get(k, 0), baseline.get(f, {}).get(k, 0)
            if now > was:
                bad.append(f"{f}: {now} {k} literal(s), the list allows {was}: a new language literal (use the language profile, kg.lang.profile-resolved)")
            elif now < was:
                bad.append(f"{f}: {now} {k} literal(s), the list says {was}: lower it in {BASELINE.name} (the list only shrinks)")
    return bad


def self_test() -> int:
    cases = {
        "word-list": "_STOPWORDS = frozenset({'a'})\n",
        "lang-branch": "if language == 'es':\n    pass\n",
        "lang-key": "x = item.get('nombre')\n",
        "en-column": "class M:\n    claim_text_en: str | None = None\n",
    }
    for kind, text in cases.items():
        assert count(text).get(kind) == 1, (kind, count(text))
    assert count("x = language_name\nif lang == code:\n    pass\n") == {}
    assert judge({"a.py": {"lang-key": 2}}, {"a.py": {"lang-key": 1}}), "a new literal must fail"
    assert judge({"b.py": {"lang-key": 1}}, {}), "a new file must fail"
    assert judge({"a.py": {"lang-key": 1}}, {"a.py": {"lang-key": 2}}), "a shrink must be recorded"
    assert not judge({"a.py": {"lang-key": 1}}, {"a.py": {"lang-key": 1}})
    print("check_language_literals self-test: OK")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    found = scan(ROOT)
    if "--write-baseline" in argv:
        BASELINE.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n")
        return 0
    bad = judge(found, json.loads(BASELINE.read_text()))
    if bad:
        print("FAIL check_language_literals:\n  - " + "\n  - ".join(bad))
        return 1
    print(f"OK check_language_literals: {sum(sum(v.values()) for v in found.values())} known site(s) in {len(found)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
