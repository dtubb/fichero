"""#8641: the per-area review batch: when an area's landed steps are reviewed together by the full reviewer, and the tags a finding carries.

A batch is due after `[review].batch_steps` landed steps in one area (default 5), or after a day with at least one landed step.
An area with nothing landed since its last batch is never due. Nothing here calls a model."""

DEFAULT_BATCH_STEPS = 5
DAY_HOURS = 24.0
TAGS = ("bug", "hygiene", "speed", "test", "design")  # every batch finding carries one, joined to escapes later


def batch_steps(rules: dict) -> int:
    """`[review].batch_steps` of the parsed harness.toml; the default 5. Anything but a whole number of at least 1 refuses."""
    n = (rules.get("review") or {}).get("batch_steps", DEFAULT_BATCH_STEPS)
    if type(n) is not int or n < 1:
        raise ValueError(f"[review].batch_steps must be a whole number of at least 1, not {n!r}")
    return n


def batch_due(steps_since: int, hours_since: float, n: int = DEFAULT_BATCH_STEPS) -> bool:
    """True when an area has `n` or more landed steps since its last batch, or a day has passed with at least one."""
    if steps_since < 1:
        return False
    return steps_since >= n or hours_since >= DAY_HOURS


def check_tag(tag: str) -> str:
    """The tag itself when it is one of TAGS; any other refuses."""
    if tag not in TAGS:
        raise ValueError(f"a review finding's tag is one of {', '.join(TAGS)}, not {tag!r}")
    return tag
