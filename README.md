# Fichero

*Fichero* is Spanish for a filing cabinet or a card index. It is a Mac app, with iPhone and iPad companions, for
researchers who work from primary sources: photographs of archival documents, handwritten field notes, scanned
books and articles, PDFs, audio and video.

Fichero is a home for those materials and a set of tools to read them. It can transcribe a page in any language,
script or hand, find the people, places and dates in it, and let you search and question a whole collection. Every
answer leads back to the page it came from. The researcher stays in charge: Fichero helps you read and organise
your sources; it does not interpret them for you.

Fichero is in public alpha. It is useful, unfinished, and has bugs. Keep your own copies of anything you import.

## What it does

Every feature has a tier in the [feature matrix](docs/reference_manual/features.md): `release`, `beta`, `alpha` or
`dev`. A build shows the features at its own tier and above, so a development build shows everything and a release
build shows only what is finished.

**Release tier** (finished enough to ship):

- **Library**: import files (images, PDFs, word-processing files, ebooks, audio, video) and organise them in a
  hierarchy.
- **Reader**: page images, PDFs, extracted text and an inspector, side by side.
- **Search**: keyword and semantic search across everything you have imported.
- **Run a workflow** on the documents you select.

**Beta tier** (working, being tested):

- **Workflows**: build a processing workflow (transcribe, extract, catalogue) and run it across a collection, with
  an Activity view of what ran.
- **Knowledge graph**: people, places, things and claims extracted from your sources, each with its provenance,
  and curation tools to review and correct them.
- **Model providers**: local models on your Mac, or cloud models with your own API key.

**Alpha and dev tiers** (being built; present in development builds and changing week to week):

- **Set Up and recipes**: you answer a few questions about a project, and Fichero assembles a multi-step recipe
  that runs by itself: prepare the images, find regions and lines, read, normalise, organise the pages into
  documents, find names and dates, and index for search. A step can compare two or three candidate models, says
  what it did in words, and leaves a page out with a reason when it cannot read it.
- **Chat and research**: ask questions of your documents and get answers grounded in your own sources.
- **The command line, MCP server and automation**, for scripts and AI tools.

The matrix is generated from [`features.yaml`](features.yaml).

## Installing and using Fichero

- **Download** the latest macOS build from the [releases page](https://github.com/dtubb/fichero/releases), or
- ask for access to the TestFlight builds for Mac, iPhone and iPad.

You need an Apple Silicon Mac on macOS 26 or later. The iPhone and iPad apps connect to a library on your Mac.
[Getting started](docs/getting-started.md) walks through a first project.

## How the pieces fit

Fichero is one engine with several clients.

```text
SwiftUI app    fichero CLI    MCP server    AppleScript
       \           |              /          (through the app)
        \          |             /
      Unix domain socket (local)
    or HTTPS on 127.0.0.1:8765 (TLS, pinned)
                   |
             FastAPI engine
      DuckDB + LanceDB · workflows · knowledge graph · model providers
```

- **The engine** (`fichero-server/`, Python, FastAPI) owns the data and the logic: import, storage, search,
  workflows and recipes, the knowledge graph, and calls to models.
- **The app** (`fichero/`, Swift and SwiftUI) is a native client. It shows what the engine returns and collects
  input. On the Mac the engine is bundled inside the app and started by it.
- **The CLI** (`fichero-cli/`) and **the MCP server** (`fichero-mcp/`) are thin clients of the same engine, for
  scripts and for AI tools.
- **AppleScript**: the Mac app has a scripting dictionary generated from the same list of actions.
- **OpenAPI** is the contract between the engine and its clients. The Swift client is generated from it.

Because the logic lives in one place, every client sees the same library and the same behaviour.
[How Fichero Works](docs/contributor_manual/how-fichero-works.md) has the longer picture.

## Building from source

[CONTRIBUTING.md](CONTRIBUTING.md) has the full setup. In short:

```bash
brew install python@3.12 swiftlint
git clone https://github.com/dtubb/fichero.git
cd fichero
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e 'fichero-server[dev]'
pip install 'pytest==9.1.1' 'pytest-asyncio==1.4.0' ruff
```

Then open `fichero/fichero.xcodeproj` in Xcode 27 (on macOS 27) and run the **Fichero (Dev Embedded)** scheme. The
app starts its own engine; there is nothing else to launch.

To work on the engine alone, run the tests with:

```bash
PYTHONPATH=fichero-server/src pytest fichero-server/tests/unit/
```

To run an engine by hand (for the CLI, the MCP server, or the **Fichero (Dev Local)** scheme), use
`fichero-server/scripts/start_fichero_server.sh` with `FICHERO_BASE_PATH` set to a scratch folder. It refuses to
start on real app data.

## How Fichero is built

Fichero has been written since 2024 almost entirely by AI coding agents, under the direction of its maintainer.

The plan is a public [GitHub Project](https://github.com/users/dtubb/projects/16): milestones in a numbered build
order, one written spec per milestone, one issue per spec step. A program in this repository, the
[Fichero Builder](fichero-builder/README.md), runs many small worker agents in parallel. Each writes a test and
then the change. The builder checks the work, has a second model review it, merges the green steps together and
lands them on the `integration` branch. A manager agent keeps the plan and asks the maintainer about anything a
user would see, risk to data, releases and spending.

[How Fichero Is Built](docs/contributor_manual/how-fichero-is-built.md) explains the whole process.

## Documentation

| For | Where |
|---|---|
| Using Fichero | [Getting started](docs/getting-started.md) and the [guide by task](docs/user-guide.md). The full user manual is still being written. |
| What each tool and workflow does | The [reference manual](docs/reference_manual/features.md), generated from the app's source. |
| Contributing | [CONTRIBUTING.md](CONTRIBUTING.md) and the [contributor guide](docs/contributor_manual/README.md), written by AI agents and largely unreviewed. |
| The product's aims and limits | [CONSTITUTION.md](CONSTITUTION.md) |
| Agents working in this repository | [AGENTS.md](AGENTS.md), the manager's manual. Builder workers get their own prompt from `fichero-builder/agents/`. |

Bug reports and feature requests are welcome as [GitHub issues](https://github.com/dtubb/fichero/issues).

## License

Fichero is open source under the [GNU AGPL-3.0](LICENSE). You may use, study, modify and share it. Anyone who
distributes it, or serves a modified version over a network, must share their source the same way. Official builds
for channels whose rules the AGPL does not fit (such as the Mac App Store) are released by the copyright holder
under separate terms. Contributors agree to a [Contributor License Agreement](CLA.md). See
[LICENSING.md](LICENSING.md).
