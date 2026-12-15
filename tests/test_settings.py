"""Thresholds must come from config/settings.yaml, not from code constants.

The settings file says code has to read thresholds from it. These tests pin that:
the shipped file is read, an override file is honoured, a missing or broken file
falls back to the previous defaults, and a changed value actually changes what
the anomalies endpoint reports.
"""
import pytest

from app import settings
from tests.conftest import make_event


@pytest.fixture(autouse=True)
def fresh_settings():
    settings.clear_cache()
    yield
    settings.clear_cache()


def write_settings(tmp_path, body: str):
    path = tmp_path / "settings.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def test_reads_the_repo_settings_file():
    assert settings.anomaly_setting("queue_spike_depth") == 5
    assert settings.anomaly_setting("stale_feed_minutes") == 10
    assert settings.anomaly_setting("dead_zone_minutes") == 30


def test_override_file_is_used_and_missing_keys_fall_back(tmp_path, monkeypatch):
    path = write_settings(tmp_path, "anomalies:\n  queue_spike_depth: 9\n")
    monkeypatch.setenv(settings.ENV_VAR, str(path))

    assert settings.anomaly_setting("queue_spike_depth") == 9
    assert settings.anomaly_setting("stale_feed_minutes") == 10


def test_missing_file_falls_back_to_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv(settings.ENV_VAR, str(tmp_path / "absent.yaml"))

    assert settings.anomaly_setting("dead_zone_minutes") == 30


def test_broken_file_falls_back_to_defaults(tmp_path, monkeypatch):
    path = write_settings(tmp_path, "anomalies: [\n")
    monkeypatch.setenv(settings.ENV_VAR, str(path))

    assert settings.anomaly_setting("queue_spike_depth") == 5


def test_configured_queue_depth_changes_the_anomaly(client, tmp_path, monkeypatch):
    path = write_settings(tmp_path, "anomalies:\n  queue_spike_depth: 2\n")
    monkeypatch.setenv(settings.ENV_VAR, str(path))
    settings.clear_cache()

    store = "STORE_SETTINGS_QUEUE"
    event = make_event(
        store_id=store,
        event_type="BILLING_QUEUE_JOIN",
        zone_id="BILLING",
        queue_depth=3,
    )
    client.post("/events/ingest", json={"events": [event]})

    response = client.get(f"/stores/{store}/anomalies")
    spikes = [a for a in response.json()["anomalies"] if a["type"] == "BILLING_QUEUE_SPIKE"]
    assert len(spikes) == 1
    assert spikes[0]["severity"] == "WARN"


# A configured value has to reach the running check, not just the loader.


def test_batch_limit_comes_from_settings(client, tmp_path, monkeypatch):
    path = write_settings(tmp_path, "ingestion:\n  max_batch_size: 2\n")
    monkeypatch.setenv(settings.ENV_VAR, str(path))
    settings.clear_cache()

    events = [
        make_event(store_id="STORE_SETTINGS_BATCH", visitor_id=f"VIS_{i}")
        for i in range(3)
    ]
    response = client.post("/events/ingest", json={"events": events})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "BATCH_TOO_LARGE"
    assert "2 events" in response.json()["error"]["message"]


def test_batch_model_follows_the_same_limit(tmp_path, monkeypatch):
    from pydantic import ValidationError

    from app.models import EventBatchIn

    path = write_settings(tmp_path, "ingestion:\n  max_batch_size: 1\n")
    monkeypatch.setenv(settings.ENV_VAR, str(path))
    settings.clear_cache()

    EventBatchIn(events=[{}])
    with pytest.raises(ValidationError):
        EventBatchIn(events=[{}, {}])

# A configured limit has to reach the endpoint and the model, not just the loader.
