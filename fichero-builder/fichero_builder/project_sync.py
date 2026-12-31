"""#8649 Step 25.3: Project 16 "Fichero 1.0" kept in step with milestones, labels and the queue, by one module.

Replaces the manager's stopgap scripts (project-order-sync / project-status-sync / project-plan-fields / projitems). Project fields are a
one-way projection for people's views (Order, Build order, Spec, Step, Wave, Status); the builder never reads them to schedule.

Desired values come from SQLite (`<state>/project-sync.db`), which is fed by
- REST `issues?state=all&since=<watermark>` (oldest first; the watermark moves page by page; ETag, a 304 costs no quota),
- REST `milestones` (ETag when it is one page),
- one bulk GraphQL read of the Project's items WITH their current field values (first run, then every RECONCILE_S, or --full),
- the builder's queue.json (Status).
Only fields that differ are written, BATCH mutations to a GraphQL request (aliases). The rate-limit budget is read from every response:
below RESERVE the run stops, the cache keeps what was written, and the next run resumes with only the rest. One run at a time (flock).

Order = rank*20,000,000 + spec index*200,000 + step major*2,000 + step minor*20 + issue number mod 20: an integer below 2^31 (GitHub rejected
larger and decimal ones), milestone > spec > step > number, every part clamped so none overflows into the next; issues with no spec go after
specced ones, with no step after stepped ones; a milestone with no rank is rank 99. Closed issues only ever get Status Done; issues of a closed
milestone get no Order or Build order."""
from __future__ import annotations

import fcntl
import json
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BATCH = 25  # mutations to one GraphQL request
RESERVE = 500  # points kept for the builder's own calls
RECONCILE_S = 6 * 3600  # the bulk read of the Project runs again after this
PAUSE_S = 1.0  # between mutation batches (GitHub's secondary limits)
FIELDS = ("Order", "Build order", "Spec", "Step", "Wave", "Status")
QUEUE_STATUS = {"queued": "Queued", "sent": "Building", "fixing": "Building", "checking": "Building", "reviewing": "Building",
                "train": "Building", "done": "Building", "said-done": "Building", "blocked": "Building", "held": "Building",
                "landed": "Landed"}
STATUS_RANK = {"Landed": 1, "Queued": 2, "Building": 3}  # live work wins over a landed step, Building over Queued (review bug fix)


class Stop(Exception):
    """The rate-limit budget is below the reserve (or GitHub said so): progress is kept, the next run resumes."""


class Busy(Exception):
    """Another project-sync run holds the lock."""


@dataclass
class Resp:
    status: int = 200
    body: object = None
    etag: str | None = None
    remaining: int | None = None
    reset: float | None = None
    bucket: str = "core"  # "core" (REST) or "graphql"


@dataclass
class Op:
    kind: str  # add | set | clear
    key: int  # the issue number
    content_id: str | None = None  # add: the issue's node id
    item_id: str | None = None
    field: str = ""
    field_id: str = ""
    vkind: str = ""  # number | text | single (set)
    payload: object = None  # what GitHub is sent (a number, a text, an option id)
    value: object = None  # what the cache keeps (a number, a text, an option name)


# ---------------------------------------------------------------- the one GitHub client (tests fake it)

class GhClient:
    """rest(path, params, etag) -> Resp; project_page(owner, number, cursor) -> Resp(body=page); mutate(project_id, ops) -> Resp(body={item_ids, failed})."""

    def __init__(self, token: str | None = None, urlopen=urllib.request.urlopen):
        self._token, self._open = token, urlopen

    def token(self) -> str:
        if not self._token:
            self._token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
        return self._token

    def _call(self, url: str, data: bytes | None, headers: dict, bucket: str) -> Resp:
        h = {"Authorization": f"Bearer {self.token()}", "Accept": "application/vnd.github+json", "User-Agent": "fichero-builder", **headers}
        try:
            with self._open(urllib.request.Request(url, data=data, headers=h), timeout=60) as r:
                return Resp(r.status, json.loads(r.read() or b"null"), r.headers.get("ETag"), _int(r.headers.get("X-RateLimit-Remaining")),
                            _float(r.headers.get("X-RateLimit-Reset")), bucket)
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return Resp(304, None, None, _int(e.headers.get("X-RateLimit-Remaining")), _float(e.headers.get("X-RateLimit-Reset")), bucket)
            if e.code in (403, 429):
                raise Stop(f"GitHub refused ({e.code}): rate limited; resets {e.headers.get('X-RateLimit-Reset')}") from e
            raise

    def rest(self, path: str, params: dict | None = None, etag: str | None = None) -> Resp:
        q = "?" + urllib.parse.urlencode(params) if params else ""
        return self._call("https://api.github.com" + path + q, None, {"If-None-Match": etag} if etag else {}, "core")

    def _graphql(self, query: str, variables: dict | None = None) -> Resp:
        r = self._call("https://api.github.com/graphql", json.dumps({"query": query, "variables": variables or {}}).encode(),
                       {"Content-Type": "application/json"}, "graphql")
        rl = (r.body or {}).get("data", {}).get("rateLimit") or {}
        if rl:
            r.remaining = rl.get("remaining")
            r.reset = datetime.fromisoformat(rl["resetAt"].replace("Z", "+00:00")).timestamp() if rl.get("resetAt") else None
        return r

    def project_page(self, owner: str, number: int, cursor: str | None) -> Resp:
        r = self._graphql(READ_QUERY, {"o": owner, "n": number, "c": cursor})
        body = r.body or {}
        if body.get("errors") and not body.get("data"):
            raise RuntimeError(f"project read failed: {body['errors'][0].get('message')}")
        p = body["data"]["repositoryOwner"]["projectV2"]
        flds = {}
        for f in p["fields"]["nodes"]:
            if f.get("name"):
                flds[f["name"]] = {"id": f["id"], "type": f.get("dataType"), "options": {o["name"]: o["id"] for o in f.get("options") or []}}
        items = []
        for n in p["items"]["nodes"]:
            c = n.get("content") or {}
            if not c.get("number"):
                continue
            vals = {}
            for v in n["fieldValues"]["nodes"]:
                nm = (v.get("field") or {}).get("name")
                if nm:
                    vals[nm] = v["number"] if "number" in v else v["text"] if "text" in v else v.get("name")
            items.append({"id": n["id"], "number": c["number"], "state": c.get("state"), "values": vals})
        pi = p["items"]["pageInfo"]
        r.body = {"id": p["id"], "fields": flds, "items": items, "next": pi["endCursor"] if pi["hasNextPage"] else None}
        return r

    def mutate(self, project_id: str, ops: list[Op]) -> Resp:
        r = self._graphql(build_mutation(project_id, ops))
        body = r.body or {}
        failed = {}
        errors = []  # errors with no mNN alias path (e.g. ['mutation']): reported by the caller, never fatal
        for e in body.get("errors") or []:
            path = e.get("path") or []
            if path and re.fullmatch(r"m\d+", str(path[0])):
                failed[int(path[0][1:])] = e.get("message", "")
            elif not body.get("data"):
                raise RuntimeError(e.get("message", "graphql error"))
            else:
                errors.append(e.get("message", "graphql error"))
        data = body.get("data") or {}
        ids = {}
        for i, op in enumerate(ops):
            x = data.get(f"m{i}") or {}
            ids[i] = (x.get("item") or x.get("projectV2Item") or {}).get("id")
        r.body = {"item_ids": ids, "failed": failed}
        if errors:
            r.body["errors"] = errors
        return r


READ_QUERY = ("query($o:String!,$n:Int!,$c:String){repositoryOwner(login:$o){... on ProjectV2Owner{projectV2(number:$n){id "
              "fields(first:40){nodes{... on ProjectV2FieldCommon{id name dataType} ... on ProjectV2SingleSelectField{options{id name}}}} "
              "items(first:100,after:$c){pageInfo{hasNextPage endCursor} nodes{id content{... on Issue{number state}} fieldValues(first:12){nodes{"
              "... on ProjectV2ItemFieldNumberValue{number field{... on ProjectV2FieldCommon{name}}} "
              "... on ProjectV2ItemFieldTextValue{text field{... on ProjectV2FieldCommon{name}}} "
              "... on ProjectV2ItemFieldSingleSelectValue{name field{... on ProjectV2FieldCommon{name}}}}}}}}}} rateLimit{remaining resetAt cost}}")


def _int(x):
    return int(x) if x not in (None, "") else None


def _float(x):
    return float(x) if x not in (None, "") else None


def _lit(op: Op) -> str:
    if op.vkind == "number":
        return "{number:%s}" % json.dumps(op.payload)
    if op.vkind == "text":
        return "{text:%s}" % json.dumps(op.payload)
    return "{singleSelectOptionId:%s}" % json.dumps(op.payload)


def build_mutation(project_id: str, ops: list[Op]) -> str:
    """One GraphQL request for all `ops`, one alias (m0, m1, ...) each; the rate limit rides along."""
    p, parts = json.dumps(project_id), []
    for i, op in enumerate(ops):
        if op.kind == "add":
            parts.append(f"m{i}: addProjectV2ItemById(input:{{projectId:{p},contentId:{json.dumps(op.content_id)}}}){{item{{id}}}}")
        elif op.kind == "clear":
            parts.append(f"m{i}: clearProjectV2ItemFieldValue(input:{{projectId:{p},itemId:{json.dumps(op.item_id)},fieldId:{json.dumps(op.field_id)}}}){{projectV2Item{{id}}}}")
        else:
            parts.append(f"m{i}: updateProjectV2ItemFieldValue(input:{{projectId:{p},itemId:{json.dumps(op.item_id)},fieldId:{json.dumps(op.field_id)},value:{_lit(op)}}}){{projectV2Item{{id}}}}")
    return "mutation{" + " ".join(parts) + "}"  # rateLimit exists only on Query: a mutation's budget comes from the response headers


# ---------------------------------------------------------------- the cache

SCHEMA = """
create table if not exists meta(k text primary key, v text);
create table if not exists milestones(number integer primary key, title text, description text, state text);
create table if not exists issues(number integer primary key, node_id text, state text, title text, labels text, milestone integer, updated_at text);
create table if not exists items(number integer primary key, item_id text, vals text);
create table if not exists orders(number integer primary key, order_value integer);
"""


class Cache:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("pragma journal_mode=wal")
        self.db.executescript(SCHEMA)

    def get(self, k, default=None):
        r = self.db.execute("select v from meta where k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default

    def put(self, k, v):
        self.db.execute("insert or replace into meta values(?,?)", (k, json.dumps(v)))

    def upsert_milestone(self, m: dict):
        self.db.execute("insert or replace into milestones values(?,?,?,?)", (m["number"], m["title"], m.get("description") or "", m.get("state", "open")))

    def upsert_issue(self, i: dict):
        ms = i.get("milestone")
        if ms:
            self.upsert_milestone(ms)
        self.db.execute("insert or replace into issues values(?,?,?,?,?,?,?)",
                        (i["number"], i.get("node_id"), i["state"], i["title"], json.dumps([x["name"] if isinstance(x, dict) else x for x in i.get("labels", [])]),
                         ms["number"] if ms else None, i.get("updated_at") or ""))

    def issues(self):
        return [dict(number=n, node_id=nid, state=st, title=t, labels=json.loads(lb), milestone=ms) for n, nid, st, t, lb, ms in
                self.db.execute("select number,node_id,state,title,labels,milestone from issues order by number")]

    def milestones(self) -> dict[int, dict]:
        return {n: dict(title=t, description=d, state=s) for n, t, d, s in self.db.execute("select * from milestones")}

    def items(self) -> dict[int, dict]:
        return {n: dict(item_id=i, vals=json.loads(v)) for n, i, v in self.db.execute("select * from items")}

    def orders(self) -> dict[int, int]:
        """#8699: the Order each issue had at the last sync (only the issues that have one: open, in an open milestone with a rank)."""
        return {n: v for n, v in self.db.execute("select number, order_value from orders")}

    def set_orders(self, orders: dict[int, int]):
        """Replaces the whole set: an issue that has no Order at this sync has none in the cache either."""
        self.db.execute("begin")
        try:
            self.db.execute("delete from orders")
            self.db.executemany("insert into orders values(?,?)", list(orders.items()))
            self.db.execute("commit")
        except Exception:
            self.db.execute("rollback")
            raise

    def set_item(self, number: int, item_id: str, vals: dict):
        self.db.execute("insert or replace into items values(?,?,?)", (number, item_id, json.dumps(vals)))


class Budget:
    """The rate-limit points left, per bucket, from the last response; below `reserve` the run stops."""

    def __init__(self, reserve: int = RESERVE, now=time.time):
        self.reserve, self.now, self.left, self.calls = reserve, now, {}, 0

    def check(self, bucket: str):
        r = self.left.get(bucket)
        if r and r[0] is not None and r[0] < self.reserve and (r[1] is None or r[1] > self.now()):
            raise Stop(f"{bucket} budget {r[0]} below the reserve {self.reserve}; resets {r[1]}")

    def note(self, r: Resp):
        self.calls += 1
        if r.remaining is not None:
            self.left[r.bucket] = (r.remaining, r.reset)


# ---------------------------------------------------------------- reading

def _page(client, budget, path, params, etag=None) -> Resp:
    budget.check("core")
    r = client.rest(path, params, etag)
    budget.note(r)
    return r


def sync_issues(cache: Cache, client, budget, repo: str, full: bool = False) -> int:
    """New and changed issues since the watermark, oldest first, the watermark kept page by page; returns how many were read."""
    since = None if full else cache.get("watermark")
    n, page = 0, 1
    while True:
        params = {"state": "all", "per_page": 100, "sort": "updated", "direction": "asc", "page": page, **({"since": since} if since else {})}
        etag = cache.get("issues_etag") if page == 1 and cache.get("issues_etag_since") == since else None
        r = _page(client, budget, f"/repos/{repo}/issues", params, etag)
        if r.status == 304:
            return 0
        body = [i for i in r.body or [] if "pull_request" not in i]
        if page == 1 and r.etag:
            cache.put("issues_etag", r.etag), cache.put("issues_etag_since", since)
        cache.db.execute("begin")
        for i in body:
            cache.upsert_issue(i)
        if r.body:
            cache.put("watermark", max(i.get("updated_at") or "" for i in r.body))
        cache.db.execute("commit")
        n += len(body)
        if len(r.body or []) < 100:
            return n
        wm = cache.get("watermark")  # oldest first: the next page is the window from the new watermark (a page of one timestamp: the next page number)
        since, page = (wm, 1) if wm != since else (since, page + 1)


def sync_milestones(cache: Cache, client, budget, repo: str) -> None:
    page, seen = 1, []
    while True:
        etag = cache.get("milestones_etag") if page == 1 else None
        r = _page(client, budget, f"/repos/{repo}/milestones", {"state": "all", "per_page": 100, "page": page}, etag)
        if r.status == 304:
            return
        seen += r.body or []
        if len(r.body or []) < 100:
            break
        page += 1
    cache.db.execute("begin")
    for m in seen:
        cache.upsert_milestone(m)
    cache.put("milestones_etag", r.etag if page == 1 else None)  # page 2 changes do not move page 1's ETag: only a one-page list may use it
    cache.db.execute("commit")


def read_project(cache: Cache, client, budget, owner: str, number: int, now: float) -> None:
    """The bulk read: every item with its current field values, replacing the cached ones."""
    cursor, items, meta = None, {}, None
    while True:
        budget.check("graphql")
        r = client.project_page(owner, number, cursor)
        budget.note(r)
        meta = {"id": r.body["id"], "fields": r.body["fields"]}
        for it in r.body["items"]:
            items[it["number"]] = it
        cursor = r.body["next"]
        if not cursor:
            break
    cache.db.execute("begin")
    cache.db.execute("delete from items")
    for n, it in items.items():
        cache.set_item(n, it["id"], it["values"])
    cache.put("project", meta)
    cache.put("reconciled", now)
    cache.db.execute("commit")


# ---------------------------------------------------------------- desired values

def _norm(s: str) -> str:
    return re.sub(r"[-_\s]+", " ", s.lower()).strip()


def rank_of(ms: dict) -> int | None:
    """From a leading 'NN ' of the title, else 'Build order: N' in the description."""
    g = re.match(r"\s*(\d+)\s", ms["title"] + " ") or re.search(r"Build order:\s*(\d+)", ms.get("description") or "")
    return int(g.group(1)) if g else None


def step_of(labels: list[str]):
    """(text, major, minor) from a step:N.M label; major/minor None when it is not numeric."""
    t = next((x[5:] for x in labels if x.startswith("step:")), None)
    if t is None:
        return None
    g = re.fullmatch(r"(\d+)(?:\.(\d+))?", t.strip())
    return (t.strip(), int(g.group(1)), int(g.group(2) or 0)) if g else (t.strip(), None, None)


def spec_of(issue: dict, spec_names: set[str], main: str | None) -> str | None:
    labels = issue["labels"]
    if "spec-parent" in labels and ":" in issue["title"]:
        return issue["title"].split(":", 1)[1].strip() or None
    sp = next((x[5:] for x in labels if x.startswith("spec:")), None)
    if sp:
        return sp
    t = _norm(issue["title"])
    for s in sorted(spec_names, key=len, reverse=True):
        if t == _norm(s) or t.startswith(_norm(s) + " "):
            return s
    return main if step_of(labels) else None


def spec_index(description: str, specs: set[str]) -> dict[str, int]:
    """1.. in the order the specs first appear in the milestone's description (whole words); those not named share 98."""
    d, pos = (description or "").lower(), {}
    for s in specs:
        m = re.search(r"(?<![\w-])" + r"[-_ ]".join(map(re.escape, re.split(r"[-_\s]+", s.lower()))) + r"(?![\w-])", d)
        if m:
            pos[s] = (m.start(), s)
    idx = {s: min(i + 1, 97) for i, (_, s) in enumerate(sorted(pos.values()))}
    return {s: idx.get(s, 98) for s in specs}


def order_value(rank: int, spec_idx: int, step, number: int) -> int:
    major, minor = (step[1], step[2]) if step and step[1] is not None else (99, 99)
    return min(rank, 99) * 20_000_000 + min(spec_idx, 99) * 200_000 + min(major, 99) * 2_000 + min(minor, 99) * 20 + number % 20


def queue_status(lanes: list[dict]) -> dict[int, str]:
    want: dict[int, str] = {}
    for lane in lanes:
        for s in lane.get("steps", []):
            st = QUEUE_STATUS.get(s.get("state"))
            for n in (s.get("issues") or []) if st else []:
                if STATUS_RANK[st] > STATUS_RANK.get(want.get(n), 0):
                    want[n] = st
    return want


def desired(cache: Cache, fields: dict, lanes: list[dict]) -> tuple[dict[int, dict], dict]:
    """{issue number: {field: value or None (clear)}} for the issues that are, or should be, on the Project; plus a report."""
    mss, items, q = cache.milestones(), cache.items(), queue_status(lanes)
    ranks = {n: rank_of(m) for n, m in mss.items()}
    spec_names = set(fields.get("Spec", {}).get("options", {}))
    issues = cache.issues()
    for i in issues:
        spec_names.update(x[5:] for x in i["labels"] if x.startswith("spec:"))
    by_ms: dict[int, set] = {}
    for i in issues:
        s = spec_of(i, spec_names, None)
        if s and i["milestone"]:
            by_ms.setdefault(i["milestone"], set()).add(s)
    sidx = {n: spec_index(mss[n]["description"], by_ms.get(n, set())) for n in by_ms}
    out, report = {}, {"no_rank": set(), "unknown_spec": set()}
    for i in issues:
        n, ms = i["number"], i["milestone"]
        rank = ranks.get(ms)
        if ms and rank is None:
            report["no_rank"].add(mss[ms]["title"])
        if n not in items and not (i["state"] == "open" and rank is not None):
            continue
        main = next(iter(by_ms[ms])) if ms in by_ms and len(by_ms[ms]) == 1 else None
        spec, step, want = spec_of(i, spec_names, main), step_of(i["labels"]), {}
        if i["state"] == "closed":
            if "Done" in fields.get("Status", {}).get("options", {}):
                want["Status"] = "Done"  # a closed issue is only ever made Done; the queue never overwrites it
            out[n] = want
            continue
        if ms and mss[ms]["state"] == "closed":
            rank = None  # a closed milestone: no Order or Build order
        elif ms and rank is None:
            rank = 99
        if rank is not None:
            want["Order"] = order_value(rank, 99 if not spec else sidx.get(ms, {}).get(spec, 98), step, n)
            bo = next((o for o in fields.get("Build order", {}).get("options", {}) if (g := re.match(r"(\d+)\s", o)) and int(g.group(1)) == rank), None)
            if bo:
                want["Build order"] = bo
        if spec and spec not in fields.get("Spec", {}).get("options", {}):
            report["unknown_spec"].add(spec)
        else:
            want["Spec"] = spec
        want["Step"] = step[0] if step else None
        want["Wave"] = step[1] if step else None
        if n in q:
            want["Status"] = q[n]
        out[n] = want
    return out, report


# ---------------------------------------------------------------- writing

def _same(a, b) -> bool:
    return a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and float(a) == float(b))


def field_ops(number: int, item_id: str | None, want: dict, cur: dict, fields: dict) -> list[Op]:
    ops = []
    for name in FIELDS:
        if name not in want or name not in fields:
            continue
        f, w, c = fields[name], want[name], cur.get(name)
        if w is None:
            if c is not None:
                ops.append(Op("clear", number, item_id=item_id, field=name, field_id=f["id"]))
        elif c is None or not _same(w, c):
            kind = "single" if f["options"] else "number" if f.get("type") == "NUMBER" else "text"
            ops.append(Op("set", number, item_id=item_id, field=name, field_id=f["id"], vkind=kind, value=w,
                          payload=f["options"][w] if kind == "single" else w))
    return ops


def _batches(client_call, ops, budget, sleep, apply, pause=PAUSE_S):
    for k in range(0, len(ops), BATCH):
        budget.check("graphql")
        chunk = ops[k:k + BATCH]
        r = client_call(chunk)
        budget.note(r)
        apply(chunk, r.body)
        if k + BATCH < len(ops):
            sleep(pause)


def run(client, *, repo: str = "dtubb/fichero", owner: str = "dtubb", number: int = 16, state: Path, lanes: list[dict] | None = None,
        dry_run: bool = False, full: bool = False, reserve: int = RESERVE, now=time.time, sleep=time.sleep, out=print) -> dict:
    """One sync. Returns {reads, writes, calls, stopped, ...}; raises Busy when another run holds the lock."""
    state.mkdir(parents=True, exist_ok=True)
    lock = open(state / "project-sync.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        raise Busy("another project-sync run holds the lock") from None
    try:
        return _run(client, repo, owner, number, Cache(state / "project-sync.db"), lanes, dry_run, full, Budget(reserve, now), now, sleep, out)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def _run(client, repo, owner, number, cache, lanes, dry_run, full, budget, now, sleep, out) -> dict:
    res = {"writes": 0, "adds": 0, "stopped": None, "calls": 0, "pending": 0}
    try:
        sync_issues(cache, client, budget, repo, full)
        sync_milestones(cache, client, budget, repo)
        if full or not cache.get("project") or now() - cache.get("reconciled", 0) > RECONCILE_S:
            read_project(cache, client, budget, owner, number, now())
        proj = cache.get("project")
        if lanes is None:
            from fichero_builder import queue
            lanes = queue.load()
        want, report = desired(cache, proj["fields"], lanes)
        cache.set_orders({n: w["Order"] for n, w in want.items() if "Order" in w})  # #8699: the tick reads these, never GitHub
        items = cache.items()
        adds = [Op("add", i["number"], content_id=i["node_id"]) for i in cache.issues() if i["number"] in want and i["number"] not in items and i["node_id"]]
        sets = []
        for n, w in want.items():
            it = items.get(n)
            sets += field_ops(n, it["item_id"] if it else None, w, it["vals"] if it else {}, proj["fields"])
        res.update(pending=len(adds) + len(sets), adds=len(adds), no_rank=sorted(report["no_rank"]), unknown_spec=sorted(report["unknown_spec"]))
        if dry_run:
            out(f"project-sync (dry run): {len(adds)} items to add, {len(sets)} field writes, {len(adds) + len(sets)} mutations in "
                f"{-(-(len(adds)) // BATCH) + -(-len(sets) // BATCH)} requests; milestones with no rank: {res['no_rank']}; unknown specs: {res['unknown_spec']}")
            return res

        def added(chunk, body):
            for msg in body.get("errors", []):
                out(f"project-sync: GraphQL error: {msg}")
            for k, op in enumerate(chunk):
                if k in body["failed"] or not body["item_ids"].get(k):
                    out(f"project-sync: could not add #{op.key}: {body['failed'].get(k, '')}")
                    continue
                cache.set_item(op.key, body["item_ids"][k], {})
                res["writes"] += 1

        _batches(lambda c: client.mutate(proj["id"], c), adds, budget, sleep, added)
        items = cache.items()
        sets = []
        for n, w in want.items():
            it = items.get(n)
            if it:
                sets += field_ops(n, it["item_id"], w, it["vals"], proj["fields"])

        def wrote(chunk, body):
            for msg in body.get("errors", []):
                out(f"project-sync: GraphQL error: {msg}")
            for k, op in enumerate(chunk):
                if k in body["failed"]:
                    out(f"project-sync: #{op.key} {op.field} not written: {body['failed'][k]}")
                    continue
                vals = cache.items()[op.key]["vals"]
                vals.pop(op.field, None) if op.kind == "clear" else vals.__setitem__(op.field, op.value)
                cache.set_item(op.key, cache.items()[op.key]["item_id"], vals)
                res["writes"] += 1

        _batches(lambda c: client.mutate(proj["id"], c), sets, budget, sleep, wrote)
        res["pending"] = 0
    except Stop as e:
        res["stopped"] = str(e)
        out(f"project-sync: stopped early, progress kept: {e}")
    res["calls"] = budget.calls
    out(f"project-sync: {res['writes']} written, {res['pending']} pending, {res['calls']} API calls" + (" (stopped)" if res["stopped"] else ""))
    return res


def main(a) -> int:
    from fichero_builder import journal
    state = Path(a.state) if a.state else journal.STATE
    try:
        import tomllib
        g = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text()).get("github", {})
        repo = a.repo or g["repo"]
        run(GhClient(), repo=repo, owner=a.owner or g.get("project_owner") or repo.split("/")[0], number=a.number or g["project_number"], state=state, dry_run=a.dry_run, full=a.full)
    except Busy as e:
        print(f"project-sync: {e}", file=sys.stderr)
        return 3
    return 0  # a run stopped by the budget is not a failure: the next tick resumes
