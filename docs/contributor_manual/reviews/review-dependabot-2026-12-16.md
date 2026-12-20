# Dependabot review, 2026-12-16 (#7410)

Scope: the six open Dependabot pull requests. Changelogs could not be read offline: the uv and Swift
package caches on this worker hold only the versions already locked (filelock 4.2.10, mcp 1.30.0), not the
target versions, and the network-only GitHub API is out of reach. Each section therefore states what the
repository itself shows, and the verdict says what the manager must confirm from the PR's own release notes
and the check result before it lands. No advisory was read for any of them; treat "security fixes" as
unknown until the PR page is read.

## #8029 swift-openapi-generator 1.10.3 -> 1.14.4

- Changes: a generator minor jump across four releases; the generated client in `fichero/fichero-api-client` is regenerated.
- Security fixes: unknown (not read).
- Risk: `.github/dependabot.yml` already ignores `swift-openapi-generator` at `>=1.13.0` and all majors, so this PR contradicts the standing ignore. Generator output changes land as a large generated diff.
- Verdict: close, citing the ignore in `.github/dependabot.yml`. A generator move is its own step.

## #7789 actions group

- Changes: GitHub Actions version bumps across `.github/workflows`.
- Security fixes: unknown (not read).
- Risk: low if only minor/patch; a major of `actions/checkout`, `upload-artifact` or `download-artifact` changes inputs and needs the workflow edited.
- Verdict: land when the check is green and the group holds no major; otherwise close and split.

## #7753 python-minor-patch, 18 updates

- Changes: 18 minor/patch Python bumps in one group, touching `fichero-server/pyproject.toml` and `uv.lock`.
- Security fixes: unknown (not read).
- Risk: medium by size; one regressing package blocks the other 17. Must keep `duckdb<2`, `mcp<2` and the `ultralytics` bundle pin (#7410) untouched, and `requirements.txt` must match `pyproject.toml` (guard `check_requirements_matches_pyproject`).
- Verdict: land only if the check is green with those guards; if red, name the red package and close so Dependabot regroups.

## #7339 swift group

- Changes: Swift package bumps for the Xcode app.
- Security fixes: unknown (not read).
- Risk: opened late November and the oldest; it is stale against `integration` and may also carry a generator bump the ignore forbids.
- Verdict: close and let Dependabot reopen against current `integration`, unless its diff shows no generator change and the Swift build is green, then land.

## #7222 filelock 4.3.0

- Changes: minor bump from the locked 4.2.10. `filelock` is a transitive dependency (`uv.lock`), with no direct import in our Python.
- Security fixes: unknown (not read).
- Risk: low; no first-party code imports it.
- Verdict: land on a green check.

## #6941 mcp 1.30 -> 2.3 (owner question)

What breaks in our code, from the repository:

- `fichero-mcp/src/fichero_mcp/server.py:38` `from mcp.server.fastmcp import FastMCP`: the FastMCP server entry point; the main exposure if 2.x moves or renames `mcp.server.fastmcp`.
- `fichero-mcp/src/fichero_mcp/openapi_runtime.py:160` `from mcp.server.fastmcp import Image`: same module path.
- `fichero-server/src/fichero_server/mcp/manager.py:34` `from mcp.client.session import ClientSession`: the client session path.
- `pipeline/mcp_server.py:22` `FastMCP` import, same path.
- Tests: `fichero-server/tests/unit/mcp/test_answers_fit_an_agent.py:19`, `test_generated_mcp_tools_reach_the_engine.py:16`, `test_mcp_organises_a_project.py:20`, `test_onboarding_journey_through_mcp.py:19` (`from mcp import types`), and `tests/integration/test_mcp_live_round_trip.py:22` (`from mcp import ClientSession`).
- Pin: `fichero-server/pyproject.toml:121` and `:428` hold `mcp>=1.30.0,<2`; both change with `requirements.txt` and `uv.lock`.

I did not read the 2.x breaking-change list, so which of these actually breaks is not confirmed.

Cost: about four source imports and five test files to check, a pin change in two places plus `requirements.txt` and `uv.lock`, and a live round-trip run of `test_mcp_live_round_trip.py` against a 2.x server.

Owner question: move the MCP SDK to 2.x now (cost above), or keep `mcp<2` until 2.x settles, as with duckdb?

Verdict: leave the PR open, put the question on the owner's list. Do not land.
