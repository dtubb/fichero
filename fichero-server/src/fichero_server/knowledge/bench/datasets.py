"""Dataset loaders: a public dataset becomes `{"language", "text", "mentions"|"triples"}` documents for the scorer.

A new language is a new `Source` row, not new code. Data is never committed: `fetch` downloads a file once into the cache
directory (`FICHERO_BENCH_CACHE`, else `~/.cache/fichero-bench`) and refuses it when its sha256 is not the pinned one.
Licences are in `LICENSES.md` beside this file.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

UD_TAG = "r2.14"
_UD = "https://raw.githubusercontent.com/UniversalDependencies/UD_{repo}/" + UD_TAG + "/{stem}-ud-test.conllu"
_WIKIANN = "https://huggingface.co/datasets/unimelb-nlp/wikiann/resolve/refs%2Fconvert%2Fparquet/{lang}/test/0000.parquet"


@dataclass(frozen=True)
class Source:
    language: str
    url: str
    sha256: str


UD_SOURCES = [
    Source("es", _UD.format(repo="Spanish-GSD", stem="es_gsd"), "e86253f618d5962d17d7a27981bb2e0ae78f6cf2ceb3b98fdd26fc4e69198e27"),
    Source("en", _UD.format(repo="English-EWT", stem="en_ewt"), "5e0044aa9b786bfb81dbd5687400583a61635a65839e747b59b2ec907c8ab662"),
    Source("pt", _UD.format(repo="Portuguese-GSD", stem="pt_gsd"), "0572d50de07593d662f7a1ff49490c7c3722612acac1d5c50916deb3d7b02a31"),
    Source("fr", _UD.format(repo="French-GSD", stem="fr_gsd"), "158386a42ece1fca4fbcfa905b1a584d3e375415f4e0ffa7b3de20b1ea2d768a"),
    Source("la", _UD.format(repo="Latin-Perseus", stem="la_perseus"), "f3ab16b8ab74e0a66906dcdba2047ea97f7622453dc9b19556e4cd843d5d58f2"),
]
WIKIANN_SOURCES = [
    Source("es", _WIKIANN.format(lang="es"), "049ed67f3a4261eea489b032791bc6b59fb89da35879c287bf59cf2695ee2d7f"),
    Source("en", _WIKIANN.format(lang="en"), "e64d864f75ba40b4265d352fad243fa9bf91716284699103a0f8e4c3610725c0"),
    Source("pt", _WIKIANN.format(lang="pt"), "39873e3f524c54cccdc49a79771901b01bff96b4e30057aebd724a1097edbcd3"),
    Source("fr", _WIKIANN.format(lang="fr"), "8be48b8640559139714edb27769fd9bbf4ae20c91e21d5dc91dd8863d7b3b484"),
    Source("la", _WIKIANN.format(lang="la"), "ee841536deecb3541e35e58a4a6cf8095d28b002fef913042e418ff911ecac4e"),
]


def cache_dir() -> Path:
    return Path(os.environ.get("FICHERO_BENCH_CACHE") or Path.home() / ".cache" / "fichero-bench")


def fetch(source: Source) -> Path:
    """The cached file for `source`, downloaded when absent; a file whose sha256 is not the pinned one is an error, never used."""
    target = cache_dir() / source.sha256[:16] / Path(source.url.split("?")[0]).name
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(source.url, timeout=120) as response:  # noqa: S310 (https, pinned hosts)
            body = response.read()
        got = hashlib.sha256(body).hexdigest()
        if got != source.sha256:
            raise ValueError(f"{source.url}: sha256 is {got}, the pin is {source.sha256}")
        target.write_bytes(body)
    elif hashlib.sha256(target.read_bytes()).hexdigest() != source.sha256:
        raise ValueError(f"{target}: the cached file does not match its sha256 pin; delete it")
    return target


# --- Universal Dependencies: gold subject / verb / object from nsubj, obj, obl ------------------------------------------

_SUBJECT, _OBJECT, _OBLIQUE = "nsubj", "obj", "obl"


def _sentences(conllu: str) -> Iterator[tuple[str, list[dict[str, Any]]]]:
    text, tokens = "", []
    for line in conllu.splitlines() + [""]:
        if line.startswith("# text = "):
            text = line[len("# text = "):]
        elif line and not line.startswith("#"):
            cols = line.split("\t")
            if cols[0].isdigit():  # not a multiword range (1-2) or an empty node (1.1)
                tokens.append({"id": int(cols[0]), "form": cols[1], "lemma": cols[2], "upos": cols[3], "head": int(cols[6]), "deprel": cols[7]})
        elif not line and tokens:
            yield text, tokens
            text, tokens = "", []


def _subtree(tokens: list[dict[str, Any]], root: int) -> str:
    keep, frontier = {root}, [root]
    while frontier:
        node = frontier.pop()
        for t in tokens:
            if t["head"] == node and t["id"] not in keep and t["deprel"] != "punct":
                keep.add(t["id"])
                frontier.append(t["id"])
    return " ".join(t["form"] for t in tokens if t["id"] in keep)


def ud_triples(tokens: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every active verb with a subject and an object (else its first oblique) as a gold triple: subject and object are the
    words under the dependent, the relation the verb's lemma and its form. Passives are left out: the parser reports their agent."""
    out = []
    for verb in (t for t in tokens if t["upos"] == "VERB"):
        kids = [t for t in tokens if t["head"] == verb["id"]]
        subject = next((k for k in kids if k["deprel"] == _SUBJECT), None)
        obj = next((k for k in kids if k["deprel"] == _OBJECT), None) or next((k for k in kids if k["deprel"].split(":")[0] == _OBLIQUE), None)
        if subject and obj:
            out.append({"subject": _subtree(tokens, subject["id"]), "relation": [verb["lemma"], verb["form"]],
                        "object": _subtree(tokens, obj["id"]), "date": ""})
    return out


def load_ud(sources: list[Source] | None = None, *, limit: int | None = None, languages: set[str] | None = None) -> list[dict[str, Any]]:
    """Sentences with at least one gold triple: `{"language", "text", "triples"}`, at most `limit` per language."""
    docs: list[dict[str, Any]] = []
    for source in sources or UD_SOURCES:
        if languages and source.language not in languages:
            continue
        kept = 0
        for text, tokens in _sentences(fetch(source).read_text(encoding="utf-8")):
            triples = ud_triples(tokens)
            if triples and text:
                docs.append({"language": source.language, "text": text, "triples": triples})
                kept += 1
                if limit and kept >= limit:
                    break
    return docs


# --- WikiANN: person / organisation / location mentions --------------------------------------------------------------

_WIKIANN_TYPES = {1: "person", 3: "organization", 5: "location"}  # B- tags; the I- tag is the one after


def wikiann_mentions(tokens: list[str], tags: list[int]) -> tuple[str, list[dict[str, Any]]]:
    """The sentence (tokens joined by a space) and its mentions with character offsets."""
    text, mentions, current = "", [], None
    for token, tag in zip(tokens, tags):
        start = len(text) + (1 if text else 0)
        text += (" " if text else "") + token
        if tag in _WIKIANN_TYPES:
            current = {"start": start, "end": start + len(token), "type": _WIKIANN_TYPES[tag], "id": None}
            mentions.append(current)
        elif tag in (2, 4, 6) and current is not None and _WIKIANN_TYPES[tag - 1] == current["type"]:
            current["end"] = start + len(token)
        else:
            current = None
    return text, mentions


def load_wikiann(sources: list[Source] | None = None, *, limit: int | None = None, languages: set[str] | None = None) -> list[dict[str, Any]]:
    """Sentences: `{"language", "text", "mentions"}`, at most `limit` per language."""
    import duckdb

    docs: list[dict[str, Any]] = []
    for source in sources or WIKIANN_SOURCES:
        if languages and source.language not in languages:
            continue
        path = str(fetch(source))
        with duckdb.connect() as con:
            rows = con.execute("select tokens, ner_tags from read_parquet(?)" + (" limit ?" if limit else ""),
                               [path, limit] if limit else [path]).fetchall()
        for tokens, tags in rows:
            text, mentions = wikiann_mentions(list(tokens), list(tags))
            docs.append({"language": source.language, "text": text, "mentions": mentions})
    return docs


# --- The colonial-Spanish gold set: committed pages of a public-domain text, annotated by hand ---------------------------

COLONIAL_ES = Path(__file__).parent / "data" / "colonial_es.json"


def _colonial(kind: str, limit: int | None, languages: set[str] | None) -> list[dict[str, Any]]:
    """`kind` is "mentions" or "triples". Rows marked `doubtful` are left out of the gold, never guessed; an OCR variant of a
    page is a page of its own with the same gold ids."""
    if languages and "es" not in languages:
        return []
    pages = json.loads(COLONIAL_ES.read_text(encoding="utf-8"))["pages"]
    docs = [{"language": "es", "text": p["text"], "page": p["id"], "variant": p["variant"],
             kind: [{k: v for k, v in row.items() if k != "doubtful"} for row in p[kind] if not row.get("doubtful")]} for p in pages]
    return [d for d in docs if d[kind]][: limit or None]


def load_colonial_entities(*, limit: int | None = None, languages: set[str] | None = None) -> list[dict[str, Any]]:
    return _colonial("mentions", limit, languages)


def load_colonial_statements(*, limit: int | None = None, languages: set[str] | None = None) -> list[dict[str, Any]]:
    return _colonial("triples", limit, languages)


LOADERS = {"ud": ("statements", load_ud), "wikiann": ("entities", load_wikiann),
           "colonial-entities": ("entities", load_colonial_entities), "colonial-statements": ("statements", load_colonial_statements)}
