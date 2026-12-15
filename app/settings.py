"""Thresholds read from config/settings.yaml.

The settings file states that code must read thresholds from it rather than
duplicating them as Python constants. This module is the one place that does
that, so changing a value in the YAML changes the service instead of being
silently ignored. Every value keeps the same fallback the code used before, so
a missing or partial file still starts.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parent.parent / "config" / "settings.yaml"
ENV_VAR = "STORE_INTELLIGENCE_SETTINGS"

# Same defaults the anomaly checks used when they were hardcoded.
FALLBACKS: dict[str, dict[str, int]] = {
    "ingestion": {
        "max_batch_size": 500,
    },
    "anomalies": {
        "queue_spike_depth": 5,
        "stale_feed_minutes": 10,
        "dead_zone_minutes": 30,
    },
}


def settings_path() -> Path:
    """Path of the settings file, overridable for tests and deployments."""
    override = os.environ.get(ENV_VAR)
    return Path(override) if override else DEFAULT_SETTINGS_PATH


@lru_cache(maxsize=8)
def _load(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def setting(section: str, key: str) -> Any:
    """Read one value, falling back to the built-in default when it is absent."""
    section_values = _load(str(settings_path())).get(section)
    value = section_values.get(key) if isinstance(section_values, dict) else None
    return value if value is not None else FALLBACKS[section][key]


def ingestion_setting(key: str) -> int:
    """An integer ingestion limit, e.g. max_batch_size."""
    return int(setting("ingestion", key))


def anomaly_setting(key: str) -> int:
    """An integer anomaly threshold, e.g. stale_feed_minutes."""
    return int(setting("anomalies", key))


def clear_cache() -> None:
    """Drop cached file contents; used by tests that rewrite the settings file."""
    _load.cache_clear()


# Values are read per call, so a restart is the only thing needed after an edit.
