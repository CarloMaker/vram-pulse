"""Persistent configuration store for VRAM Pulse."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

TRAY_METRIC_KEYS = ("vram", "cpu_temp", "cpu_usage", "mem_usage")

DEFAULT_TRAY_METRICS: dict[str, bool] = {
    "vram": True,
    "cpu_temp": False,
    "cpu_usage": False,
    "mem_usage": False,
}

DEFAULT_CONFIG: dict[str, Any] = {
    "alert_threshold_pct": 90,
    "alert_hysteresis_pct": 5,
    "alert_cooldown_sec": 60,
    "poll_interval_sec": 1.0,
    "alerts_enabled": True,
    "minimize_to_tray": True,
    "history_max_samples": 900,
    "tray_metrics": dict(DEFAULT_TRAY_METRICS),
    "vram_tray_unit": "pct",
}

ALLOWED_THRESHOLDS = (80, 85, 90, 95)


def default_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "vram-pulse" / "config.json"
    return Path.home() / ".config" / "vram-pulse" / "config.json"


def _sanitize_tray_metrics(raw: Any) -> dict[str, bool]:
    out = dict(DEFAULT_TRAY_METRICS)
    if isinstance(raw, dict):
        for key in TRAY_METRIC_KEYS:
            if key in raw:
                out[key] = bool(raw[key])
    return out


def _sanitize(raw: dict[str, Any]) -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    cfg["tray_metrics"] = dict(DEFAULT_TRAY_METRICS)
    if not isinstance(raw, dict):
        return cfg

    if "alert_threshold_pct" in raw:
        try:
            val = int(raw["alert_threshold_pct"])
            cfg["alert_threshold_pct"] = max(50, min(99, val))
        except (TypeError, ValueError):
            pass

    if "alert_hysteresis_pct" in raw:
        try:
            val = int(raw["alert_hysteresis_pct"])
            cfg["alert_hysteresis_pct"] = max(1, min(20, val))
        except (TypeError, ValueError):
            pass

    if "alert_cooldown_sec" in raw:
        try:
            val = int(raw["alert_cooldown_sec"])
            cfg["alert_cooldown_sec"] = max(10, min(3600, val))
        except (TypeError, ValueError):
            pass

    if "poll_interval_sec" in raw:
        try:
            val = float(raw["poll_interval_sec"])
            cfg["poll_interval_sec"] = max(0.5, min(10.0, val))
        except (TypeError, ValueError):
            pass

    for key in ("alerts_enabled", "minimize_to_tray"):
        if key in raw:
            cfg[key] = bool(raw[key])

    if "history_max_samples" in raw:
        try:
            val = int(raw["history_max_samples"])
            cfg["history_max_samples"] = max(60, min(3600, val))
        except (TypeError, ValueError):
            pass

    if "tray_metrics" in raw:
        cfg["tray_metrics"] = _sanitize_tray_metrics(raw["tray_metrics"])

    if "vram_tray_unit" in raw:
        unit = str(raw["vram_tray_unit"]).lower()
        cfg["vram_tray_unit"] = unit if unit in ("pct", "gb") else "pct"

    return cfg


class ConfigStore:
    """Thread-safe JSON config store."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or default_config_path()
        self._lock = threading.Lock()
        self._config = self._load()

    def _load(self) -> dict[str, Any]:
        try:
            if self._path.exists():
                data = json.loads(self._path.read_text(encoding="utf-8"))
                return _sanitize(data)
        except Exception:
            pass
        cfg = dict(DEFAULT_CONFIG)
        cfg["tray_metrics"] = dict(DEFAULT_TRAY_METRICS)
        return cfg

    def _save(self, data: dict[str, Any]) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except Exception:
            pass

    def _clone(self, data: dict[str, Any]) -> dict[str, Any]:
        out = dict(data)
        out["tray_metrics"] = dict(data.get("tray_metrics", DEFAULT_TRAY_METRICS))
        return out

    def get(self) -> dict[str, Any]:
        with self._lock:
            return self._clone(self._config)

    def update(self, **kwargs: Any) -> dict[str, Any]:
        with self._lock:
            merged = self._clone(self._config)
            if "tray_metrics" in kwargs and isinstance(kwargs["tray_metrics"], dict):
                tm = dict(merged["tray_metrics"])
                tm.update(kwargs["tray_metrics"])
                kwargs = dict(kwargs)
                kwargs["tray_metrics"] = tm
            merged.update(kwargs)
            self._config = _sanitize(merged)
            self._save(self._config)
            return self._clone(self._config)
