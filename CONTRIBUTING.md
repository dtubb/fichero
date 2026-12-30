# Contributing

Thank you for your interest in Fichero. This page says how the project works today and where a person can help.

Fichero is in public alpha, and it is built in an unusual way: almost all of its code is written by AI coding
agents, run by a program in this repository called the builder, under the direction of the maintainer.
[How Fichero Is Built](docs/contributor_manual/how-fichero-is-built.md) explains the whole process. The short
[Code of Conduct](CODE_OF_CONDUCT.md) applies everywhere in the project.

## Report a bug

Open a [GitHub issue](https://github.com/dtubb/fichero/issues) with the Bug template. Search first, open and
closed, and comment on a match rather than filing a duplicate.

A good bug report has:

- what you did, step by step, and the kind of material (a scanned PDF, a photo of a manuscript page, audio);
- what you expected and what happened instead;
- the Fichero version (the About window shows it), your macOS version and your Mac;
- a screenshot or the exact error text when there is one.

Please do not attach private or unpublished research material. The repository is public. Describe the file, or
make a small example you are free to share.

## Ask for a feature

Open an issue and describe the problem you are trying to solve in your research, not only the button you would
like. A real example helps more than anything.

Features are built from written specs. A spec lists what a part of the app does, one behaviour per line, and each
spec has a GitHub milestone of the same name. If your request fits an existing spec, it becomes a step in it. If
it is new, a spec is written first. Specs live in `docs/contributor_manual/specs/`.

## How code gets in

- **The plan** is the public [GitHub Project](https://github.com/users/dtubb/projects/16): milestones in a
  numbered Build order, one spec per milestone, one issue per spec step. There is no other plan.
- **Specs are reviewed before building.** A milestone is not built until other models have reviewed its spec.
  Anything a user would see goes to the maintainer.
- **The builder lands the work.** It gives each issue to a worker agent, which writes a test and then the change.
  The builder checks the commits, has a second model review them, merges the green steps together, tests the
  merge and pushes it to the `integration` branch. Then it closes the issue.
- **`main`** moves forward from `integration` at release time.

The builder's own guide is [fichero-builder/README.md](fichero-builder/README.md).

## How you can help now

- **File issues.** Bugs from real use on real sources are the most valuable thing you can give.
- **Review a spec.** Read the spec for a part of the app you know, and say in an issue what is wrong, missing or
  unclear. A correction to a spec changes what gets built.
- **Test.** Try a build on your own kind of material (a language, a script, a hand, a file format) and report
  what you find.
- **Send a small pull request**, against `integration`: a fix with its test, a doc correction, a typo.

To be honest about pull requests: an outside pull request is not merged by hand. It is reviewed, and then the
builder lands it as a step, through the same checks and merge train as every other change. That can take a
while, and a large pull request is likely to be split up or turned into issues. Small and focused works best. If
you are not sure, open an issue first.

Running your own builder against a fork, so that you can build the way the project does, is planned in
[issue #9247](https://github.com/dtubb/fichero/issues/9247). It does not work yet.

## Rules every change follows

These hold for agents and for people.

- **Tests first.** Write the test from the words of the issue or the spec, see it fail, then make the smallest
  change that turns it green.
- **Never weaken or delete a test** to make a change pass. If a test looks wrong, say so in the issue.
- **Never raise a baseline** or add to an allowlist to get past a check.
- **Commit subjects cite the issue**: `fix(reader): keep the page on reload (#1234)`. Use conventional prefixes
  (`feat`, `fix`, `docs`, `test`, `refactor`, `chore`).
- **The repository is public.** No private data, no research material you do not own, no tokens or keys, no
  paths or names from your own machine, no personal names.
- **Generated files are regenerated, never edited by hand**: the OpenAPI schema and the Swift client in
  `fichero/fichero-api-client/` come from `fichero-server/scripts/sync_openapi_schema.sh`.
- **Logic lives in the engine.** The app, the CLI and the MCP server show what the engine returns.

The full set is in [AGENTS.md](AGENTS.md), with [fichero/AGENTS.md](fichero/AGENTS.md) for the app and
[fichero-server/AGENTS.md](fichero-server/AGENTS.md) for the engine.

## Building from source

Most people should download the app (see [Installing and using Fichero](README.md#installing-and-using-fichero)).
This is the one from-source setup; other pages point here.

You need a Mac on macOS 27 with Xcode 27, and Python 3.12 (the version the shipped engine is pinned to).

```bash
brew install python@3.12 swiftlint
git clone https://github.com/dtubb/fichero.git
cd fichero
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e 'fichero-server[dev]'
pip install 'pytest==9.1.1' 'pytest-asyncio==1.4.0' ruff  # not 9.2.0: test_perf_disk_reclaim fails there
```

The last line is needed: `pytest` and `ruff` are not in the `[dev]` extra. Do not install from a requirements
file. `fichero-server/pyproject.toml` is the manifest, and `fichero-server/requirements.txt` is generated from it.

**Run the app.** Open `fichero/fichero.xcodeproj` and run the **Fichero (Dev Embedded)** scheme. The app starts
its own engine.

**Work on the engine.** Every Python command needs `PYTHONPATH=fichero-server/src`. To run an engine by hand (for
the CLI, the MCP server or the **Fichero (Dev Local)** scheme), use
`fichero-server/scripts/start_fichero_server.sh` with `FICHERO_BASE_PATH` set to a scratch folder. It refuses to
start on real app data. Never run a bare `uvicorn`. iPhone and iPad cannot embed the engine; they connect to one
on a Mac.

**Lint and test what you touched.**

```bash
PYTHONPATH=fichero-server/src ruff check fichero-server/src/
PYTHONPATH=fichero-server/src pytest fichero-server/tests/unit/
swiftlint lint fichero/fichero/
```

`scripts/verify_all.sh` wraps lint, the engine tests and the app build and tests.

## Finding your way

- **Code.** `fichero-server/` is the engine (Python, FastAPI), `fichero/` the app (Swift, SwiftUI),
  `fichero-cli/` and `fichero-mcp/` the thin clients, `fichero-builder/` the builder, `scripts/` the checks and
  tools, `test-fixtures/` the shared test files. [How Fichero Works](docs/contributor_manual/how-fichero-works.md)
  has the picture. Agents navigate with a code index (jcodemunch) and the language servers; any good search works
  for a person.
- **Docs.** Everything is under `docs/`. `docs/user_manual/` is the maintainer's own. `docs/contributor_manual/`
  is written by agents, and its entry point is the [Contributor Guide](docs/contributor_manual/README.md).
  `docs/reference_manual/` is generated from the code, so change the source and regenerate. Nothing new goes at
  the repository root.
- **Releases.** See [the release lane](docs/contributor_manual/release/release-lane.md). Public releases are made
  by hand, on the maintainer's go.

## License

Fichero is open source under the [GNU AGPL-3.0](LICENSE). By contributing you agree to the
[Contributor License Agreement](CLA.md), which lets the copyright holder also release Fichero under other terms
(for example where a channel such as the Mac App Store has rules the AGPL does not fit). Your contribution stays
available under the AGPL. The Fichero name is a trademark. [LICENSING.md](LICENSING.md) explains all of this.
