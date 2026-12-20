"""Unit tests for SystemMonitor tree builder, SystemHistoryBuffer, and Startup helpers."""

from __future__ import annotations

import unittest

from backend.history import SystemHistoryBuffer
from backend.startup_manager import (
    build_startup_command,
    decode_startup_approved,
    encode_startup_approved,
    extract_executable_path,
    validate_startup_name,
)
from backend.system_monitor import build_system_process_tree


class SystemAndStartupTests(unittest.TestCase):
    def test_system_process_tree_aggregates_without_double_counting(self) -> None:
        entries = [
            {"pid": 100, "ppid": 4, "name": "explorer.exe", "ram_mib": 150.0, "cpu_pct": 0.5, "threads": 40, "create_time": 10.0},
            {"pid": 200, "ppid": 100, "name": "chrome.exe", "ram_mib": 300.0, "cpu_pct": 1.2, "threads": 30, "create_time": 20.0},
            {"pid": 201, "ppid": 200, "name": "chrome.exe", "ram_mib": 500.0, "cpu_pct": 3.5, "threads": 18, "create_time": 22.0},
            {"pid": 202, "ppid": 201, "name": "chrome.exe", "ram_mib": 200.0, "cpu_pct": 0.8, "threads": 10, "create_time": 24.0},
            {"pid": 300, "ppid": 100, "name": "notepad.exe", "ram_mib": 50.0, "cpu_pct": 0.0, "threads": 4, "create_time": 30.0},
        ]
        roots = build_system_process_tree(entries, self_pid=9999)
        # explorer.exe is in stop list, so chrome.exe and notepad.exe stay separate roots
        self.assertEqual([r["name"] for r in roots], ["chrome.exe", "explorer.exe", "notepad.exe"])

        chrome = roots[0]
        self.assertEqual(chrome["self_ram_mib"], 300.0)
        self.assertEqual(chrome["tree_ram_mib"], 1000.0)
        self.assertEqual(chrome["tree_cpu_pct"], 5.5)
        self.assertEqual(chrome["descendant_count"], 2)
        self.assertEqual(chrome["tree_pids"], [200, 201, 202])

    def test_system_history_buffer_stats_and_downsample(self) -> None:
        buf = SystemHistoryBuffer(max_samples=900)
        base_ts = 1_700_000_000.0
        for i in range(250):
            cpu = 96.0 if i == 100 else 15.0 + (i % 10)
            buf.append(
                {
                    "cpu_pct": cpu,
                    "cpu_clock_mhz": 5050 if i == 100 else 4400,
                    "ram_pct": 55.0,
                    "ram_used_mib": 35000,
                    "ram_total_mib": 65536,
                },
                ts=base_ts + i,
            )
        series = buf.get_series(window_sec=300, max_points=60)
        self.assertEqual(series["sample_count"], 250)
        self.assertEqual(len(series["points"]), 60)
        self.assertEqual(series["cpu_peak"], 96.0)
        self.assertEqual(max(p["cpu_pct"] for p in series["points"]), 96.0)

    def test_startup_approved_encode_decode_roundtrip(self) -> None:
        en_blob = encode_startup_approved(True)
        self.assertEqual(len(en_blob), 12)
        enabled, dt = decode_startup_approved(en_blob)
        self.assertTrue(enabled)
        self.assertIsNone(dt)

        dis_blob = encode_startup_approved(False, now=1_760_000_000.0)
        self.assertEqual(len(dis_blob), 12)
        enabled2, dt2 = decode_startup_approved(dis_blob)
        self.assertFalse(enabled2)
        self.assertIsNotNone(dt2)

        # Windows also uses 0x01 for Disabled (observed live on Docker Desktop) and 0x06 for Enabled
        self.assertFalse(decode_startup_approved(b"\x01" + b"\x00" * 11)[0])
        self.assertTrue(decode_startup_approved(b"\x06" + b"\x00" * 11)[0])

    def test_extract_executable_path(self) -> None:
        self.assertEqual(
            extract_executable_path(r'"C:\Program Files\App\app.exe" --minimized'),
            r"C:\Program Files\App\app.exe",
        )
        self.assertEqual(
            extract_executable_path(r"C:\Tools\helper.exe /tray"),
            r"C:\Tools\helper.exe",
        )
        self.assertEqual(
            extract_executable_path(r"C:\Program Files\ClipClip\ClipClip.exe -hide"),
            r"C:\Program Files\ClipClip\ClipClip.exe",
        )
        self.assertIsNone(extract_executable_path(""))

    def test_validate_startup_name_and_build_command(self) -> None:
        self.assertEqual(validate_startup_name("  VRAM Pulse  "), "VRAM Pulse")
        with self.assertRaises(ValueError):
            validate_startup_name("   ")
        with self.assertRaises(ValueError):
            validate_startup_name(r"Bad\Name")

        self.assertEqual(
            build_startup_command(r'C:\Program Files\App\app.exe', "--minimized"),
            r'"C:\Program Files\App\app.exe" --minimized',
        )
        self.assertEqual(
            build_startup_command(r'"G:\Lab\vram-pulse\launch.vbs"'),
            r'wscript.exe "G:\Lab\vram-pulse\launch.vbs"',
        )
        with self.assertRaises(ValueError):
            build_startup_command("")


if __name__ == "__main__":
    unittest.main()
