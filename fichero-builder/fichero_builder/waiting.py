"""#8259: a worker's `WAITING: <kind>: <question>` line. The kind says who can answer: `dependency` (work that has not landed: set aside
like BLOCKED), `tool` (a transient tool or environment failure: one fresh-session retry before anyone is asked), `brief` and `owner`
(a person is asked). A line with no kind is asked as before."""
from __future__ import annotations

import re

KINDS = ("dependency", "tool", "brief", "owner")
_KIND = re.compile(rf"^({'|'.join(KINDS)})\s*[:\-]\s*(\S.*)$", re.I | re.S)


def split(text: str) -> tuple[str, str]:
    """(kind, question); kind is "" when the line names none."""
    m = _KIND.match((text or "").strip())
    return (m.group(1).lower(), m.group(2)) if m else ("", text or "")
