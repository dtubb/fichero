"""The GUI launch proof of a runner's probe (local.reliable.one-gui-miss-keeps-the-runner, #8723)."""


GUI_MISS = "the GUI host launched but gave no answer of a screen"  # the reason text of one miss (local.reliable.one-gui-miss-keeps-the-runner)


def gui_proof(lines: list, user: str, console: str) -> tuple:
    """(gui, why) from the probe's `gui-launch <rc> <answer>` line: True only when the host launched and answered a screen count;
    False with the reason when it did not; None ("unknown") when there is no launch line."""
    line = next((ln.split(None, 2) for ln in lines if ln.startswith("gui-launch")), None)
    if line is None or len(line) < 2 or not line[1].isdigit():
        return None, "unknown: the GUI launch probe did not run"
    rc, said = int(line[1]), (line[2] if len(line) > 2 else "").strip()
    where = f"as {user or '?'} (console {console or '?'})"
    if rc:
        return False, f"the GUI host did not launch {where}: rc {rc}: {said[:200] or 'no message'}"
    if not said.split()[:1] or not said.split()[0].isdigit() or int(said.split()[0]) < 1:
        if not said.split()[:1] or said.split()[0].startswith("/"):  # the launch line holds only the echoed source path: no answer, not a path
            said = ""
        return False, f"{GUI_MISS} {where}: {said[:200] or 'no answer in 10 s'}"
    if said.split()[1:3] == ["tree", "denied"]:  # the host answered but the OS would not let it read a tracked source under the gate tree (best effort: read as osascript, not as the test host)
        return False, f"the GUI host {where} cannot read its build tree: {said.partition('tree denied')[2].strip()[:200]}: Operation not permitted"
    return True, f"launched a GUI host {where}: {said.split()[0]} screen(s)"


def keep_one_miss(gui, why: str, last: dict | None) -> dict | None:
    """The row fields that keep a runner whose last row held a proof through ONE launch miss (the proof's own time stays, so the next
    probe launches again); None for a second miss in a row, or any other reading."""
    last = last or {}
    if gui is False and why.startswith(GUI_MISS) and last.get("gui") is True and not last.get("gui_misses"):
        return {"gui": True, "gui_why": f"{last.get('gui_why', '')}; one miss: {why}", "gui_at": last["gui_at"], "gui_misses": 1}
    return None
