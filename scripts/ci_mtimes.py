#!/usr/bin/env python3
"""Source mtimes for a cached Xcode build: `save <manifest>` writes (blob, mtime, path) per tracked file; `restore <manifest>` gives a
file whose blob is unchanged its old mtime back, since a fresh checkout stamps every file with now and Xcode would rebuild everything."""
import os
import subprocess
import sys


def tracked() -> list[tuple[str, str]]:
    out = subprocess.run(["git", "ls-files", "-s", "-z"], capture_output=True, check=True).stdout.decode()
    return [(rec.split("\t", 1)[0].split()[1], rec.split("\t", 1)[1]) for rec in out.split("\0") if rec]


def save(manifest: str) -> None:
    with open(manifest, "w", encoding="utf-8") as out:
        for blob, path in tracked():
            if os.path.isfile(path) and not os.path.islink(path):
                out.write(f"{blob}\t{int(os.stat(path).st_mtime)}\t{path}\n")


def restore(manifest: str) -> None:
    if not os.path.isfile(manifest):
        print("no mtime manifest (cold cache)")
        return
    old = {}
    with open(manifest, encoding="utf-8") as f:
        for line in f:
            blob, mt, path = line.rstrip("\n").split("\t", 2)
            old[path] = (blob, int(mt))
    same = changed = 0
    for blob, path in tracked():
        o = old.get(path)
        if o and o[0] == blob and os.path.exists(path):
            if not os.path.islink(path):
                os.utime(path, (o[1], o[1]), follow_symlinks=False)
            same += 1
        else:
            changed += 1
    print(f"mtimes restored for {same} files; {changed} new or changed")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("save", "restore"):
        sys.exit("usage: ci_mtimes.py save|restore <manifest>")
    {"save": save, "restore": restore}[sys.argv[1]](sys.argv[2])
