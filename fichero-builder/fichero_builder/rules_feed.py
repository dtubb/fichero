"""#6851, #9331: the rules a lane's run reads each tick (`<feed>/rules.json`), written from the live rules file."""
from __future__ import annotations

import json
from pathlib import Path

from fichero_builder import models, watcher


def rules_doc(root) -> dict:
    """The rules a lane's rules.json carries, read from the live rules file; a bad [spend] table raises."""
    doc = {"spend": watcher.table(root), "models": models.load(root)}
    watcher.parse(doc["spend"])
    return doc


def publish_rules(root, feed, doc: dict | None = None) -> None:
    """local.perf.caps-reread-each-tick (#6851): a lane's run reads its caps from `<feed>/rules.json` every tick, because its --root is
    a pinned copy and the owner's own override is unreadable to the jail user. Written from the live rules file, checked first (a bad
    table raises and leaves the last good copy), then renamed into place, readable by all. #9331: `doc` is the tick's rules_doc, read
    once for every lane; the file is rewritten only when its content changed or the lane has none yet."""
    doc = rules_doc(root) if doc is None else doc
    text = json.dumps(doc)
    dest = Path(feed) / "rules.json"
    if dest.is_file() and dest.read_text() == text:
        return
    tmp = Path(feed) / ".rules.json.tmp"  # the feed is the owner's 0755 folder: no worker can plant this name
    tmp.write_text(text)
    tmp.chmod(0o644)
    tmp.replace(dest)
