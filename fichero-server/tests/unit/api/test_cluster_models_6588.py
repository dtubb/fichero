"""`models.cluster.add-a-model` (#6588; the owner's brief: "there's no way to add a model to a cluster"): a cluster keeps the
model cards chosen for it, through its own routes, apart from its connection; removing the cluster drops its list."""
from tests.unit.api.test_routes_hpc import _cluster_body

CARD = "mlx:hf/acme/hands@main"
OTHER = "kraken:zenodo/10.5281/zenodo.13788177@1"


def _cluster(client) -> str:
    return client.post("/api/hpc/clusters", json=_cluster_body()).json()["cluster_id"]


def test_a_cluster_lists_the_models_added_to_it_in_order_once_each(client):
    cid = _cluster(client)
    assert client.get(f"/api/hpc/clusters/{cid}/models").json() == {"cluster_id": cid, "card_ids": []}
    client.post(f"/api/hpc/clusters/{cid}/models", json={"card_id": CARD})
    r = client.post(f"/api/hpc/clusters/{cid}/models", json={"card_id": OTHER})
    assert r.status_code == 200 and r.json()["card_ids"] == [CARD, OTHER]
    again = client.post(f"/api/hpc/clusters/{cid}/models", json={"card_id": CARD})
    assert again.json()["card_ids"] == [CARD, OTHER]


def test_a_model_is_taken_off_by_its_card_id_even_with_slashes(client):
    cid = _cluster(client)
    client.post(f"/api/hpc/clusters/{cid}/models", json={"card_id": OTHER})
    r = client.delete(f"/api/hpc/clusters/{cid}/models/{OTHER}")
    assert r.status_code == 200 and r.json()["card_ids"] == []
    assert client.delete(f"/api/hpc/clusters/{cid}/models/{OTHER}").status_code == 404


def test_a_cluster_not_set_up_is_a_404_and_removing_one_drops_its_list(client):
    assert client.get("/api/hpc/clusters/nope/models").status_code == 404
    assert client.post("/api/hpc/clusters/nope/models", json={"card_id": CARD}).status_code == 404
    cid = _cluster(client)
    client.post(f"/api/hpc/clusters/{cid}/models", json={"card_id": CARD})
    assert client.delete(f"/api/hpc/clusters/{cid}").status_code == 200
    again = client.post("/api/hpc/clusters", json=_cluster_body(cluster_id=cid)).json()["cluster_id"]
    assert client.get(f"/api/hpc/clusters/{again}/models").json()["card_ids"] == []


def test_the_connection_keeps_its_shape(client):
    cid = _cluster(client)
    client.post(f"/api/hpc/clusters/{cid}/models", json={"card_id": CARD})
    assert "card_ids" not in client.get(f"/api/hpc/clusters/{cid}").json()
