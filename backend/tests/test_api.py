import os

os.environ["DATABASE_URL"] = "sqlite:///./test_aqi.db"
os.environ["DEVICE_API_KEY"] = "test-key"

import pytest
from fastapi.testclient import TestClient

from app import calculations as calc
from app.db import Base, engine
from app.main import app

PAYLOAD = {"device_id": "esp32_air_01", "sequence": 1,
           "dust_adc_mv": 298.6, "mq135_adc_mv": 1815.2, "mq7_adc_mv": 1685.5}


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


def test_rejects_missing_key(client):
    assert client.post("/api/readings", json=PAYLOAD).status_code == 401


def test_ingest_and_read_back(client):
    res = client.post("/api/readings", json=PAYLOAD, headers={"X-Device-Key": "test-key"})
    assert res.status_code == 201
    expected = calc.compute(PAYLOAD["dust_adc_mv"], PAYLOAD["mq135_adc_mv"], PAYLOAD["mq7_adc_mv"])
    assert res.json()["aqi_estimate"] == pytest.approx(expected["aqi_estimate"])
    assert res.json()["calibration_version"] == calc.CURRENT_CALIBRATION.version

    latest = client.get("/api/readings/latest").json()
    assert latest["device_id"] == "esp32_air_01"
    assert latest["sensors"]["mq135"]["rs_delta_pct"] == pytest.approx(
        expected["sensors"]["mq135"]["rs_delta_pct"])

    history = client.get("/api/readings/history?minutes=10").json()
    assert len(history) == 1

    devices = client.get("/api/devices").json()
    assert devices[0]["online"] is True and devices[0]["total_readings"] == 1


def test_measured_at_is_used_and_validated(client):
    from datetime import datetime, timedelta, timezone
    h = {"X-Device-Key": "test-key"}
    past = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    res = client.post("/api/readings", json={**PAYLOAD, "measured_at": past}, headers=h)
    assert res.status_code == 201
    assert client.get("/api/readings/history?minutes=10").json() == []
    assert len(client.get("/api/readings/history?minutes=60").json()) == 1

    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    assert client.post("/api/readings", json={**PAYLOAD, "measured_at": future}, headers=h).status_code == 422


def test_latest_empty(client):
    assert client.get("/api/readings/latest").json() is None
