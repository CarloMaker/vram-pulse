"""Thread-safe ring buffer for VRAM telemetry history and snapshot export."""

from __future__ import annotations

import csv
import json
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any


class HistoryBuffer:
    """Stores 1s GPU utilization samples in a bounded ring buffer."""

    def __init__(self, max_samples: int = 900) -> None:
        self._lock = threading.Lock()
        self._samples: deque[dict[str, Any]] = deque(maxlen=max(60, int(max_samples)))

    def append(self, gpu_info: dict[str, Any], ts: float | None = None) -> dict[str, Any]:
        sample = {
            "ts": round(time.time() if ts is None else float(ts), 2),
            "used_mib": int(gpu_info.get("used_mib", 0)),
            "free_mib": int(gpu_info.get("free_mib", 0)),
            "total_mib": int(gpu_info.get("total_mib", 0)),
            "pct": round(float(gpu_info.get("pct", 0.0)), 1),
            "gpu_util": int(gpu_info.get("gpu_util", 0)),
            "temp_c": int(gpu_info.get("temp_c", 0)),
            "power_w": round(float(gpu_info.get("power_w", 0.0)), 1),
        }
        with self._lock:
            self._samples.append(sample)
        return sample

    def get_series(self, window_sec: int = 60, max_points: int = 180) -> dict[str, Any]:
        window = max(10, int(window_sec))
        with self._lock:
            if not self._samples:
                return {
                    "window_sec": window,
                    "points": [],
                    "peak_pct": 0.0,
                    "avg_pct": 0.0,
                    "min_pct": 0.0,
                    "sample_count": 0,
                }
            cutoff = self._samples[-1]["ts"] - window
            filtered = [s for s in self._samples if s["ts"] >= cutoff]
            if not filtered:
                filtered = [self._samples[-1]]

        pcts = [s["pct"] for s in filtered]
        peak_pct = round(max(pcts), 1)
        avg_pct = round(sum(pcts) / len(pcts), 1)
        min_pct = round(min(pcts), 1)

        points = _downsample_peak(filtered, max_points) if len(filtered) > max_points else filtered
        return {
            "window_sec": window,
            "points": points,
            "peak_pct": peak_pct,
            "avg_pct": avg_pct,
            "min_pct": min_pct,
            "sample_count": len(filtered),
        }

    def __len__(self) -> int:
        with self._lock:
            return len(self._samples)


class SystemHistoryBuffer:
    """Stores 1s CPU/RAM/clock samples in a bounded ring buffer."""

    def __init__(self, max_samples: int = 900) -> None:
        self._lock = threading.Lock()
        self._samples: deque[dict[str, Any]] = deque(maxlen=max(60, int(max_samples)))

    def append(self, sys_info: dict[str, Any], ts: float | None = None) -> dict[str, Any]:
        sample = {
            "ts": round(time.time() if ts is None else float(ts), 2),
            "cpu_pct": round(float(sys_info.get("cpu_pct", 0.0)), 1),
            "cpu_clock_mhz": int(round(float(sys_info.get("cpu_clock_mhz", 0.0)))),
            "ram_pct": round(float(sys_info.get("ram_pct", 0.0)), 1),
            "ram_used_mib": int(round(float(sys_info.get("ram_used_mib", 0.0)))),
            "ram_total_mib": int(round(float(sys_info.get("ram_total_mib", 0.0)))),
        }
        with self._lock:
            self._samples.append(sample)
        return sample

    def get_series(self, window_sec: int = 60, max_points: int = 180) -> dict[str, Any]:
        window = max(10, int(window_sec))
        with self._lock:
            if not self._samples:
                return {
                    "window_sec": window,
                    "points": [],
                    "cpu_peak": 0.0,
                    "cpu_avg": 0.0,
                    "ram_peak": 0.0,
                    "ram_avg": 0.0,
                    "sample_count": 0,
                }
            cutoff = self._samples[-1]["ts"] - window
            filtered = [s for s in self._samples if s["ts"] >= cutoff]
            if not filtered:
                filtered = [self._samples[-1]]

        cpus = [s["cpu_pct"] for s in filtered]
        rams = [s["ram_pct"] for s in filtered]
        points = (
            _downsample_peak_key(filtered, max_points, "cpu_pct")
            if len(filtered) > max_points
            else filtered
        )
        return {
            "window_sec": window,
            "points": points,
            "cpu_peak": round(max(cpus), 1),
            "cpu_avg": round(sum(cpus) / len(cpus), 1),
            "ram_peak": round(max(rams), 1),
            "ram_avg": round(sum(rams) / len(rams), 1),
            "sample_count": len(filtered),
        }

    def __len__(self) -> int:
        with self._lock:
            return len(self._samples)


def _downsample_peak(samples: list[dict[str, Any]], max_points: int) -> list[dict[str, Any]]:
    return _downsample_peak_key(samples, max_points, "pct")


def _downsample_peak_key(
    samples: list[dict[str, Any]], max_points: int, key: str
) -> list[dict[str, Any]]:
    """Bucket samples into at most max_points, preserving peak value per bucket and final point."""
    if max_points <= 2 or len(samples) <= max_points:
        return list(samples)

    inner = samples[:-1]
    buckets = max_points - 1
    out: list[dict[str, Any]] = []
    size = len(inner) / buckets
    for idx in range(buckets):
        start = int(idx * size)
        end = int((idx + 1) * size)
        if end <= start:
            end = start + 1
        chunk = inner[start:end]
        if chunk:
            peak_sample = max(chunk, key=lambda s: s[key])
            out.append(peak_sample)
    out.append(samples[-1])
    return out


def flatten_process_tree(roots: list[dict[str, Any]], depth: int = 0) -> list[dict[str, Any]]:
    """Flatten process tree rows with depth marker for CSV exports."""
    rows: list[dict[str, Any]] = []
    for node in roots:
        rows.append(
            {
                "depth": depth,
                "pid": node.get("pid"),
                "ppid": node.get("ppid"),
                "name": node.get("name", ""),
                "api_type": node.get("api_type", ""),
                "self_dedicated_mib": round(float(node.get("self_dedicated_mib", 0.0)), 1),
                "tree_dedicated_mib": round(float(node.get("tree_dedicated_mib", 0.0)), 1),
                "self_shared_mib": round(float(node.get("self_shared_mib", 0.0)), 1),
                "tree_shared_mib": round(float(node.get("tree_shared_mib", 0.0)), 1),
                "gpu_util": round(float(node.get("gpu_util", 0.0)), 1),
                "tree_gpu_util": round(float(node.get("tree_gpu_util", 0.0)), 1),
                "user": node.get("user", ""),
                "started": node.get("started", ""),
                "protected": bool(node.get("protected", False)),
                "exe": node.get("exe", ""),
                "cmdline": node.get("cmdline", ""),
            }
        )
        children = node.get("children") or []
        if children:
            rows.extend(flatten_process_tree(children, depth + 1))
    return rows


def export_snapshot_json(
    filepath: str | Path,
    gpu_info: dict[str, Any],
    processes: list[dict[str, Any]],
    history_summary: dict[str, Any],
) -> Path:
    """Write a complete telemetry snapshot as UTF-8 JSON."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "gpu": gpu_info,
        "history": history_summary,
        "processes": processes,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def export_snapshot_csv(
    filepath: str | Path,
    gpu_info: dict[str, Any],
    processes: list[dict[str, Any]],
) -> Path:
    """Write GPU summary header plus flattened process rows as UTF-8 BOM CSV."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    flat = flatten_process_tree(processes)
    fieldnames = [
        "gpu_name",
        "gpu_used_mib",
        "gpu_free_mib",
        "gpu_total_mib",
        "depth",
        "pid",
        "ppid",
        "name",
        "api_type",
        "self_dedicated_mib",
        "tree_dedicated_mib",
        "self_shared_mib",
        "tree_shared_mib",
        "gpu_util",
        "tree_gpu_util",
        "user",
        "started",
        "protected",
        "exe",
        "cmdline",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in flat:
            out = dict(row)
            out["gpu_name"] = gpu_info.get("name", "")
            out["gpu_used_mib"] = gpu_info.get("used_mib", 0)
            out["gpu_free_mib"] = gpu_info.get("free_mib", 0)
            out["gpu_total_mib"] = gpu_info.get("total_mib", 0)
            writer.writerow(out)
    return path
