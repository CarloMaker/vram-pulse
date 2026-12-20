"""Unit tests for HistoryBuffer, AlertTracker, and snapshot exports."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from backend.history import HistoryBuffer, export_snapshot_csv, export_snapshot_json
from backend.tray import AlertTracker


class HistoryAndAlertTests(unittest.TestCase):
    def test_ring_buffer_window_and_peak_downsample(self) -> None:
        buf = HistoryBuffer(max_samples=900)
        base_ts = 1_700_000_000.0
        for i in range(300):
            pct = 98.0 if i == 150 else 50.0 + (i % 10)
            buf.append(
                {
                    "used_mib": int(pct * 160),
                    "free_mib": int((100 - pct) * 160),
                    "total_mib": 16000,
                    "pct": pct,
                    "gpu_util": 25,
                    "temp_c": 55,
                    "power_w": 110.0,
                },
                ts=base_ts + i,
            )

        s60 = buf.get_series(window_sec=60)
        self.assertEqual(s60["sample_count"], 61)
        self.assertLess(s60["peak_pct"], 70.0)

        s300 = buf.get_series(window_sec=300, max_points=60)
        self.assertEqual(s300["sample_count"], 300)
        self.assertEqual(len(s300["points"]), 60)
        # Peak spike must survive peak-preserving downsampling!
        self.assertEqual(max(p["pct"] for p in s300["points"]), 98.0)

    def test_export_json_and_csv(self) -> None:
        gpu = {"name": "RTX 5070 Ti", "used_mib": 10000, "free_mib": 6303, "total_mib": 16303}
        procs = [
            {
                "pid": 100,
                "ppid": 10,
                "name": "ollama.exe",
                "api_type": "CUDA",
                "self_dedicated_mib": 0.0,
                "tree_dedicated_mib": 4096.0,
                "self_shared_mib": 0.0,
                "tree_shared_mib": 120.0,
                "gpu_util": 0.0,
                "tree_gpu_util": 18.0,
                "user": "USER",
                "started": "10:00:00",
                "protected": False,
                "exe": r"C:\Apps\ollama.exe",
                "cmdline": "ollama serve",
                "children": [
                    {
                        "pid": 101,
                        "ppid": 100,
                        "name": "runner.exe",
                        "api_type": "CUDA",
                        "self_dedicated_mib": 4096.0,
                        "tree_dedicated_mib": 4096.0,
                        "self_shared_mib": 120.0,
                        "tree_shared_mib": 120.0,
                        "gpu_util": 18.0,
                        "tree_gpu_util": 18.0,
                        "user": "USER",
                        "started": "10:00:02",
                        "protected": False,
                        "exe": r"C:\Apps\runner.exe",
                        "cmdline": "runner --gpu",
                        "children": [],
                    }
                ],
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            json_path = export_snapshot_json(Path(tmp) / "snap.json", gpu, procs, {"peak_pct": 61.3})
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["gpu"]["name"], "RTX 5070 Ti")
            self.assertEqual(data["processes"][0]["children"][0]["pid"], 101)

            csv_path = export_snapshot_csv(Path(tmp) / "snap.csv", gpu, procs)
            with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["depth"], "0")
            self.assertEqual(rows[1]["depth"], "1")
            self.assertEqual(rows[1]["pid"], "101")

    def test_alert_tracker_hysteresis_and_cooldown(self) -> None:
        tr = AlertTracker()
        # Triggers at 90%
        self.assertTrue(tr.check(91.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=100.0))
        # Does not re-trigger while still high
        self.assertFalse(tr.check(93.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=110.0))
        # Dipping only to 86% does not re-arm (reset level is 85%)
        self.assertFalse(tr.check(86.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=120.0))
        self.assertFalse(tr.check(92.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=130.0))
        # Drops below 85% -> re-armed, but blocked by cooldown until t=160
        self.assertFalse(tr.check(80.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=140.0))
        self.assertFalse(tr.check(92.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=150.0))
        # After cooldown expires, fires again
        self.assertTrue(tr.check(92.0, threshold_pct=90, hysteresis_pct=5, cooldown_sec=60, now=165.0))


if __name__ == "__main__":
    unittest.main()
