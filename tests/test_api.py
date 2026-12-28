import socket

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app

URL = "/api/v1/recommend"


def ids(response):
    return {a["rule_id"] for a in response.json()["advisories"]}


def test_health_and_metadata(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    meta = client.get("/api/v1/metadata").json()
    assert [f["name"] for f in meta["features"]] == ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
    assert len(meta["crops"]) == 22


def test_recommend_contract(client, rice):
    body = client.post(URL, json=rice).json()
    assert len(body["candidates"]) == 3
    assert body["candidates"][0]["crop"] == "rice"
    assert body["model"]["model_version"] and body["disclaimer"] and body["attribution"]


def test_missing_field_is_rejected(client, rice):
    del rice["ph"]
    r = client.post(URL, json=rice)
    assert r.status_code == 422 and r.json()["detail"][0]["loc"] == ["body", "ph"]


@pytest.mark.parametrize("field, value", [
    ("ph", 15), ("humidity", 101), ("N", -1), ("rainfall", "wet"), ("temperature", None),
    ("landscape", "hill"), ("zone", "eastern"), ("district", "Guntur"), ("unknown", 1),
])
def test_invalid_values_are_rejected(client, rice, field, value):
    assert client.post(URL, json=rice | {field: value}).status_code == 422


def test_abstains_far_outside_the_training_data(client, rice):
    detail = client.post(URL, json=rice | {"rainfall": 900}).json()["detail"]
    assert detail[0]["type"] == "out_of_domain" and detail[0]["loc"] == ["body", "rainfall"]


def test_landscape_changes_guidance_but_never_the_ranking(client, rice):
    plains = client.post(URL, json=rice | {"landscape": "plains"})
    plateau = client.post(URL, json=rice | {"landscape": "plateau"})
    neither = client.post(URL, json=rice)
    assert plains.json()["candidates"] == plateau.json()["candidates"] == neither.json()["candidates"]
    assert any(i.startswith("PLN") for i in ids(plains)) and not any(i.startswith("PLT") for i in ids(plains))
    assert any(i.startswith("PLT") for i in ids(plateau)) and not any(i.startswith("PLN") for i in ids(plateau))
    assert not any(i.startswith("PL") for i in ids(neither))
    categories = {a["category"] for a in plains.json()["advisories"]}
    assert {"drainage", "waterlogging"} <= categories
    categories = {a["category"] for a in plateau.json()["advisories"]}
    assert {"erosion", "runoff", "moisture", "water availability"} <= categories


def test_district_sets_the_zone_but_not_the_landscape(client, rice):
    body = client.post(URL, json=rice | {"district": "Vikarabad"}).json()
    assert body["inputs"]["zone"] == "southern" and body["inputs"]["landscape"] is None
    conflict = client.post(URL, json=rice | {"district": "Vikarabad", "zone": "northern"})
    assert conflict.status_code == 422


def test_every_rule_has_provenance_and_renders(client):
    regions = client.get("/api/v1/regions").json()
    known = {s["id"] for s in regions["sources"]}
    assert len({r["id"] for r in regions["rules"]}) == len(regions["rules"])
    for rule in regions["rules"]:
        assert rule["version"] and rule["sources"] and set(rule["sources"]) <= known
    districts = [d for z in regions["zones"] for d in z["districts"]]
    assert len(districts) == len(set(districts)) == 33


def test_all_crops_and_contexts_produce_complete_text():
    """Every crop in every context: no unfilled placeholder and no 'None' in any advisory."""
    from backend.app.advisory import Advisor

    advisor, fired = Advisor(), set()
    crops = list(advisor.crops)
    for zone in (None, *advisor.zones):
        for landscape in (None, "plains", "plateau"):
            for season in (None, "kharif", "rabi"):
                for irrigation in (None, "rainfed", "limited", "assured"):
                    for ph, temperature in ((6.5, 26), (4.0, 48), (8.2, 10)):
                        for a in advisor.advise(crops, {"ph": ph, "temperature": temperature}, zone, landscape,
                                                season, irrigation):
                            fired.add(a["rule_id"])
                            text = a["title"] + a["guidance"]
                            assert "None" not in text and "{" not in text and a["sources"], a
    assert fired == {r["id"] for r in advisor.rules}  # no rule is unreachable


def test_reports_are_served(client):
    metrics = client.get("/api/v1/models/metrics").json()
    assert metrics["selected"] in metrics["models"]
    summary = client.get("/api/v1/datasets/summary").json()
    assert summary["rows"] == 2200 and summary["sha256"] == metrics["dataset_sha256"]
    assert client.get("/api/v1/datasets/history").json()["rainfall"]["years"] == [1901, 2015]


def test_missing_artifact_gives_503_not_a_crash(tmp_path, rice):
    with TestClient(create_app(artifacts=tmp_path, reports=tmp_path)) as c:
        health = c.get("/api/v1/health").json()
        assert health["status"] == "degraded" and "ml.train" in health["detail"]
        assert c.post(URL, json=rice).status_code == 503
        assert c.get("/api/v1/models/metrics").status_code == 503
        assert c.get("/api/v1/regions").status_code == 200


def test_works_offline(monkeypatch, rice):
    """No outbound connection is attempted while starting up or answering."""
    def blocked(*args, **kwargs):
        raise AssertionError("network access attempted")

    with TestClient(create_app()) as c:
        monkeypatch.setattr(socket, "create_connection", blocked)
        monkeypatch.setattr(socket.socket, "connect", blocked)
        assert c.post(URL, json=rice).status_code == 200
        assert c.get("/api/v1/regions").status_code == 200
