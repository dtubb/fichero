"""#8219: the full reviewer only ends a multi-step milestone; lenses follow the diff's paths; a docs-only diff has no model review."""
from fichero_builder import review_lenses
from fichero_builder.work import milestone_end

SWIFT = "M\tfichero/Views/A.swift"
PY = "M\tfichero-server/src/x.py"
DOC = "M\tREADME.md\nA\tdocs/b.md"  # train.area_of: docs/ and top-level .md only; specs/ and .rst are not docs


def lane(*names, kind=None):
    return {"kind": kind, "steps": [{"step": n} for n in names]}


def test_only_the_last_step_of_a_multi_step_milestone_gets_the_full_reviewer():
    ln = lane("1.1", "1.2")
    assert milestone_end(ln, ln["steps"][1])
    assert not milestone_end(ln, ln["steps"][0])


def test_a_one_step_lane_a_burn_step_and_an_external_lane_do_not():
    one = lane("1.1")
    assert not milestone_end(one, one["steps"][0])
    burn = lane("burn-1", "burn-2")
    assert not milestone_end(burn, burn["steps"][1])
    ext = lane("1.1", "1.2", kind="external")
    assert not milestone_end(ext, ext["steps"][1])
    assert not milestone_end(one, None)


def test_a_python_diff_drops_the_swift_only_lenses_and_a_swift_diff_keeps_them():
    py = review_lenses.lenses_for(PY)
    assert "LENS: Accessibility" not in py and "LENS: App screen" not in py
    for kept in ("LENS: Performance", "LENS: Security", "LENS: Simplicity", "LENS: Duplication", "LENS: Platform practice", "LENS: API, models"):
        assert kept in py
    assert review_lenses.lenses_for(SWIFT) == review_lenses.LENSES


def test_a_diff_with_no_code_drops_platform_practice():
    assert "LENS: Platform practice" not in review_lenses.lenses_for("M\tharness.toml")


def test_docs_only():
    """The review skips the model where train.area_of says docs (it replaced review_lenses.docs_only)."""
    from fichero_builder import train
    bp, gi = ("fichero/",), {}
    assert train.area_of(review_lenses.paths_of(DOC), bp, gi) == "docs"
    assert train.area_of(review_lenses.paths_of(DOC + "\n" + PY), bp, gi) != "docs"
    assert train.area_of(review_lenses.paths_of(""), bp, gi) != "docs"


def test_a_pip_manifest_or_other_text_file_is_not_prose():
    from fichero_builder import train
    bp, gi = ("fichero/",), {}
    assert train.area_of(review_lenses.paths_of("M\trequirements-docs.txt"), bp, gi) != "docs"
    assert train.area_of(review_lenses.paths_of(DOC + "\nM\tNOTES.txt"), bp, gi) != "docs"


def test_a_config_file_under_docs_is_not_skipped():
    bp, gi = ("fichero/",), {}
    assert review_lenses.skips_model(DOC, bp, gi)
    for f in ("specs/transport/crypto-policy-allowlist.json", "api-reference/openapi.json", "specs/code-areas.yaml", "specs/milestones.txt"):
        assert not review_lenses.skips_model(f"M\tdocs/contributor_manual/{f}", bp, gi)
        assert not review_lenses.skips_model(DOC + f"\nM\tdocs/contributor_manual/{f}", bp, gi)
    assert not review_lenses.skips_model("", bp, gi)


def test_every_path_of_a_rename_line_counts():
    assert review_lenses.paths_of("R100\tx.py\tx.md\nM\ta.swift") == ["x.py", "x.md", "a.swift"]
    assert "LENS: Platform practice" in review_lenses.lenses_for("R100\tx.py\tx.md")


def test_an_asset_catalog_file_keeps_the_swift_lenses():
    assert "LENS: Accessibility" in review_lenses.lenses_for("M\tfichero/X.xcassets/y.imageset/Contents.json")
