"""Read an Xcode project.pbxproj (an OpenStep-style plist) with no macOS tool (#8186).

The guards used to shell out to `plutil -convert json`, which is absent on Linux, so the hosted Guards job
died with FileNotFoundError. This reader gives every value as a string, a list or a dict, which is what
plutil's JSON gave for a pbxproj (it has no numbers or dates, only strings).
"""

from __future__ import annotations

import re
from pathlib import Path

_BARE = re.compile(r"[A-Za-z0-9_$/:.\-+]+")
_ESC = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}


class PlistError(ValueError):
    pass


class _Reader:
    def __init__(self, text: str) -> None:
        self.s = text
        self.i = 0

    def ws(self) -> None:
        s, n = self.s, len(self.s)
        while self.i < n:
            if s[self.i].isspace():
                self.i += 1
            elif s.startswith("/*", self.i):
                end = s.find("*/", self.i + 2)
                if end < 0:
                    raise PlistError("unterminated /* comment")
                self.i = end + 2
            elif s.startswith("//", self.i):
                end = s.find("\n", self.i)
                self.i = n if end < 0 else end + 1
            else:
                return

    def expect(self, ch: str) -> None:
        self.ws()
        if self.s[self.i : self.i + 1] != ch:
            raise PlistError(f"expected {ch!r} at offset {self.i}, found {self.s[self.i:self.i + 20]!r}")
        self.i += 1

    def value(self):
        self.ws()
        c = self.s[self.i : self.i + 1]
        if c == "{":
            self.i += 1
            out: dict = {}
            while True:
                self.ws()
                if self.s[self.i : self.i + 1] == "}":
                    self.i += 1
                    return out
                key = self.string()
                self.expect("=")
                out[key] = self.value()
                self.expect(";")
        if c == "(":
            self.i += 1
            items: list = []
            while True:
                self.ws()
                if self.s[self.i : self.i + 1] == ")":
                    self.i += 1
                    return items
                items.append(self.value())
                self.ws()
                if self.s[self.i : self.i + 1] == ",":
                    self.i += 1
                elif self.s[self.i : self.i + 1] != ")":
                    raise PlistError(f"expected ',' or ')' at offset {self.i}")
        return self.string()

    def string(self) -> str:
        self.ws()
        c = self.s[self.i : self.i + 1]
        if c in ('"', "'"):
            self.i += 1
            buf: list[str] = []
            while True:
                if self.i >= len(self.s):
                    raise PlistError("unterminated string")
                ch = self.s[self.i]
                self.i += 1
                if ch == c:
                    return "".join(buf)
                if ch != "\\":
                    buf.append(ch)
                    continue
                e = self.s[self.i : self.i + 1]
                self.i += 1
                if e in ("U", "u"):
                    buf.append(chr(int(self.s[self.i : self.i + 4], 16)))
                    self.i += 4
                elif e in _ESC:
                    buf.append(_ESC[e])
                else:
                    buf.append(e)
        m = _BARE.match(self.s, self.i)
        if not m:
            raise PlistError(f"unexpected {self.s[self.i:self.i + 20]!r} at offset {self.i}")
        self.i = m.end()
        return m.group(0)


def parse(text: str):
    text = text.lstrip("﻿")
    r = _Reader(text)
    v = r.value()
    r.ws()
    if r.i != len(text):
        raise PlistError(f"trailing text at offset {r.i}")
    return v


def load_objects(proj: Path) -> dict:
    """The `objects` table of a project.pbxproj."""
    return parse(Path(proj).read_text(encoding="utf-8"))["objects"]
