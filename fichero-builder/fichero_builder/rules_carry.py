"""local.loop.follows-landed-code, the rules half (#8091, 2026-12-18): a follow kept the loop's own harness.toml WHOLE, so every
harness.toml change landed after the first hand edit never reached the tables the loop reads live ([loop], [queue], [train],
[models]). On 12-18 the committed [train] (min_steps 4, by_area, gather_min) had never run and all 17 trains carried one step.
The loop's own edits now ride on the tip's harness.toml as a patch; a patch that does not apply keeps the old file whole."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


def move(git, root, repo: str, tip: str) -> tuple[subprocess.CompletedProcess, str]:
    """Check `root` out at `tip` (detached), its harness.toml = the tip's with the loop's own edits (`git diff HEAD`) applied 3-way.
    (the fetch-or-checkout result, why): `why` names a patch that did not apply; the file is then the loop's old one, whole, as it
    is too when the checkout failed. The index is left clean either way."""
    f = Path(root) / "harness.toml"
    keep, patch = f.read_text(), git("diff", "HEAD", "--", "harness.toml").stdout
    r = git("fetch", "-q", repo, tip)
    r = r if r.returncode else git("checkout", "-q", "-f", "--detach", tip)
    why = ""
    if not r.returncode and patch:
        with tempfile.TemporaryDirectory() as d:
            (p := Path(d) / "live.patch").write_text(patch)
            a = git("apply", "--3way", str(p))
        git("reset", "-q", "--", "harness.toml")
        if a.returncode:
            why = (f"the loop's own harness.toml edits do not apply to the landed {tip[:9]}'s rules: it kept its old file whole, so the "
                   f"rules landed since are not live; fold the edits into the committed harness.toml ({(a.stderr or a.stdout).strip()[-200:]})")
    if r.returncode or why:
        f.write_text(keep)
    return r, why
