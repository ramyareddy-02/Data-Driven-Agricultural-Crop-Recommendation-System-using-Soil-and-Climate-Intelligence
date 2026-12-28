"""The web app and the API must agree, and the built app must be served by the backend."""
import re

import pytest

from ml.common import ROOT

API_TS = (ROOT / "frontend" / "src" / "api.ts").read_text(encoding="utf-8")


def test_every_endpoint_the_frontend_calls_exists(client):
    paths = set(client.get("/api/openapi.json").json()["paths"])
    used = set(re.findall(r"'(/(?:metadata|recommend|regions|models/\w+|datasets/\w+))'", API_TS))
    assert len(used) == 6
    assert {f"/api/v1{p}" for p in used} <= paths


def test_response_has_every_field_the_frontend_declares(client, rice):
    body = client.post("/api/v1/recommend", json=rice | {"landscape": "plains"}).json()
    declared = API_TS.split("export interface Recommendation {")[1].split("\n}")[0]
    for field in re.findall(r"^  (\w+):", declared, flags=re.M):
        assert field in body, field


@pytest.mark.skipif(not (ROOT / "frontend" / "dist").exists(), reason="frontend is not built")
def test_backend_serves_the_built_app(client):
    page = client.get("/")
    assert page.status_code == 200 and "Telangana Crop Intelligence" in page.text
    script = re.search(r'src="(/assets/[^"]+\.js)"', page.text).group(1)
    assert client.get(script).status_code == 200
    assert not re.findall(r'(?:src|href)="https?://', page.text)  # nothing is loaded from the internet
