"""local.flow.trailer-order-fixed (#7313): the guard judges trailer order, and the fix moves only the trailer lines."""
from __future__ import annotations

from fichero_builder import autofix

BODY = "feat: x (#1)\n\nbody line one\n"
WRITTEN_BY = "Written-By: M using H using Fichero Builder"
SPEC_CHANGE = "Spec-change: why, ruled by the owner"
TRAILERS = ("Spec-change: ", "Written-By: ")


def test_trailer_order_guard_catches_each_bad_order_and_the_fix_moves_only_trailers():
    """Each out-of-order message is judged bad; the fix moves its trailer lines and leaves every other body line, in order,
    and the result is in order. A message with two Spec-change lines, or two Written-By lines, is judged bad and only judged:
    no move makes it in order."""
    fixable = [
        BODY + f"\n{WRITTEN_BY}\n{SPEC_CHANGE}\n",
        BODY + f"\n{SPEC_CHANGE}\n{WRITTEN_BY}\n\nPart of #1\n",
        BODY + f"\n{SPEC_CHANGE}\n\n{WRITTEN_BY}\n",
        BODY + f"\n{WRITTEN_BY}\n\n{SPEC_CHANGE}\n",
    ]
    for msg in fixable:
        assert not autofix.trailers_in_order(msg), msg
        fixed = autofix.with_trailers_in_order(msg)
        assert autofix.trailers_in_order(fixed), fixed
        keep = [x for x in msg.split("\n") if x.strip() and not x.startswith(TRAILERS)]
        assert [x for x in fixed.split("\n") if x.strip() and not x.startswith(TRAILERS)] == keep
    assert not autofix.trailers_in_order(BODY + f"\n{SPEC_CHANGE}\n{SPEC_CHANGE}\n{WRITTEN_BY}\n")
    assert not autofix.trailers_in_order(BODY + f"\n{WRITTEN_BY}\n{WRITTEN_BY}\n")
    assert autofix.trailers_in_order(BODY + f"\n{SPEC_CHANGE}\n{WRITTEN_BY}\n")
