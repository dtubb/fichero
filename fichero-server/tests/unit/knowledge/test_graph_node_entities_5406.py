"""`safety.trash.every-read-leaves-it-out` (#5406): the graph rankings name their nodes from the Trash-aware graph itself."""

from __future__ import annotations

from types import SimpleNamespace

import networkx as nx

from fichero_server.knowledge.graph import node_entities
from fichero_server.models.knowledge import KnowledgeEntity


class _Db:
    def __init__(self, entities):
        self.entities, self.read = entities, []

    def query(self, kind, *args, **kwargs):
        self.read.append(kind)
        assert kind is KnowledgeEntity, f"read {kind.__name__}: the graph already left the Trash out"
        return list(self.entities)


def test_only_the_graphs_nodes_are_named_and_no_other_table_is_read():
    shown, hidden = SimpleNamespace(id="e-shown"), SimpleNamespace(id="e-in-trash")
    g = nx.Graph()
    g.add_node("e-shown")
    db = _Db([shown, hidden])

    assert node_entities(db, g) == {"e-shown": shown}
    assert db.read == [KnowledgeEntity]
