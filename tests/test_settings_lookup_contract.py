"""Pins a known mismatch between config/settings.yaml and the detection pipeline.

settings.yaml documents two windows the pipeline does not read:

  session.reentry_window_minutes: 30
  deduplication.entry_camera_window_seconds: 4

pipeline/process_store.py instead asks for the top-level keys
``reentry_window_sec`` and ``entry_dedup_window_sec``, which the file does not
define, so the fallbacks (3600 seconds and 4 seconds) are what actually run.
That means the documented 30-minute re-entry window is really 60 minutes.

These tests fail if anyone changes those lookup paths, the fallbacks, or the
documented keys without deciding to. They are a tripwire, not an endorsement:
fixing the reading path is a deliberate change that also changes which events
the pipeline emits, so it should arrive with updated pipeline tests.
"""
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE = REPO_ROOT / "pipeline" / "process_store.py"
SETTINGS = REPO_ROOT / "config" / "settings.yaml"


def test_pipeline_reads_top_level_window_keys():
    source = PIPELINE.read_text(encoding="utf-8")

    assert 'settings.get("reentry_window_sec", 3600.0)' in source
    assert 'settings.get("entry_dedup_window_sec", 4.0)' in source


def test_settings_file_documents_different_keys():
    settings = yaml.safe_load(SETTINGS.read_text(encoding="utf-8"))

    assert settings["session"]["reentry_window_minutes"] == 30
    assert settings["deduplication"]["entry_camera_window_seconds"] == 4
    # The keys the pipeline asks for are not in the file at all.
    assert "reentry_window_sec" not in settings
    assert "entry_dedup_window_sec" not in settings


# Tripwire: a change here is a decision, not a tidy-up.
