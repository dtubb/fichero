"""The SHA-1 sites marked usedforsecurity=False keep producing the digests stored keys were made from."""

import hashlib
import json
from types import SimpleNamespace

from fichero_server.actions.mcp_chat import _hash8
from fichero_server.recipes.adopt import settings_hash
from fichero_server.recipes.catalogue_step import coverage


def test_mcp_chat_name_disambiguator_digest_is_unchanged():
    assert _hash8("fichero") == hashlib.sha1(b"fichero").hexdigest()[:8]


def test_adopt_settings_hash_digest_is_unchanged():
    cards = [{"b": 1, "a": "x"}]
    assert settings_hash(cards) == hashlib.sha1(json.dumps(cards, sort_keys=True).encode()).hexdigest()[:16]


def test_catalogue_coverage_digest_is_unchanged():
    leaves = [SimpleNamespace(id="n2", page_content="two"), SimpleNamespace(id="n1", page_content=None)]
    outer = hashlib.sha1()
    for node_id, text in (("n1", ""), ("n2", "two")):
        outer.update(node_id.encode())
        outer.update(hashlib.sha1(text.encode()).digest())
    assert coverage(leaves) == outer.hexdigest()
