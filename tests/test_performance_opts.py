"""Regression tests for CPU/RAM/IPC performance optimizations."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from backend.api import _filter_sort_slim_sys_tree, _slim_gpu_tree
from backend.process_tree import ProcessMetaCache, build_process_tree
from backend.system_monitor import SystemMonitor, _CpuTempReader
from main import _should_start_minimized


class PerformanceOptimizationTests(unittest.TestCase):
    def test_should_start_minimized_flags(self) -> None:
        self.assertTrue(_should_start_minimized(["-minimized"]))
        self.assertTrue(_should_start_minimized(["--minimized"]))
        self.assertTrue(_should_start_minimized(["/MINIMIZED"]))
        self.assertTrue(_should_start_minimized(["--tray"]))
        self.assertFalse(_should_start_minimized([]))
        self.assertFalse(_should_start_minimized(["--debug"]))

    def test_slim_gpu_tree_strips_heavy_fields_except_selected_and_searches_cmdline(self) -> None:
        roots = [
            {
                "pid": 100,
                "ppid": 1,
                "name": "app_a.exe",
                "exe": r"C:\Apps\A\app_a.exe",
                "cmdline": "app_a.exe --secret-flag",
                "user": "USER",
                "started": "10:00:00",
                "ram_mib": 120.0,
                "color": "#00f0ff",
                "api_type": "3D",
                "engines": {"3D": 1.0},
                "protected": False,
                "tree_has_protected": False,
                "self_dedicated_mib": 200.0,
                "tree_dedicated_mib": 200.0,
                "self_shared_mib": 10.0,
                "tree_shared_mib": 10.0,
                "gpu_util": 1.0,
                "tree_gpu_util": 1.0,
                "descendant_count": 0,
                "tree_pids": [100],
                "children": [],
            },
            {
                "pid": 200,
                "ppid": 1,
                "name": "app_b.exe",
                "exe": r"C:\Apps\B\app_b.exe",
                "cmdline": "app_b.exe --other",
                "user": "USER",
                "started": "10:05:00",
                "ram_mib": 50.0,
                "color": "#a855f7",
                "api_type": "CUDA",
                "engines": {},
                "protected": False,
                "tree_has_protected": False,
                "self_dedicated_mib": 100.0,
                "tree_dedicated_mib": 100.0,
                "self_shared_mib": 5.0,
                "tree_shared_mib": 5.0,
                "gpu_util": 0.0,
                "tree_gpu_util": 0.0,
                "descendant_count": 0,
                "tree_pids": [200],
                "children": [],
            },
        ]

        slim = _slim_gpu_tree(roots, keep_detail_pid=100)
        self.assertEqual(len(slim), 2)
        self.assertIn("exe", slim[0])
        self.assertIn("cmdline", slim[0])
        self.assertNotIn("exe", slim[1])
        self.assertNotIn("cmdline", slim[1])
        self.assertNotIn("tree_pids", slim[0])

        # Searching by cmdline still matches unselected processes
        matched = _slim_gpu_tree(roots, keep_detail_pid=100, search="--other")
        self.assertEqual([n["pid"] for n in matched], [200])

    def test_filter_sort_slim_sys_tree_caps_and_matches_cmdline(self) -> None:
        roots = []
        for idx in range(200):
            roots.append(
                {
                    "pid": 1000 + idx,
                    "ppid": 4,
                    "name": f"proc_{idx}.exe",
                    "exe": rf"C:\Apps\proc_{idx}.exe",
                    "cmdline": f"proc_{idx}.exe --token-{idx}",
                    "user": "USER",
                    "started": "10:00:00",
                    "threads": 4,
                    "color": "#00f0ff",
                    "protected": False,
                    "tree_has_protected": False,
                    "self_ram_mib": float(idx),
                    "tree_ram_mib": float(idx),
                    "self_cpu_pct": 0.0,
                    "tree_cpu_pct": 2.0 if idx == 15 else 0.1,
                    "descendant_count": 0,
                    "tree_pids": [1000 + idx],
                    "children": [],
                }
            )

        slim = _filter_sort_slim_sys_tree(roots, sort_by="ram", root_limit=50)
        self.assertEqual(len(slim), 50)
        self.assertEqual(slim[0]["pid"], 1199)
        self.assertIn("cmdline", slim[0])  # first row keeps detail by default
        self.assertNotIn("cmdline", slim[1])

        by_cpu = _filter_sort_slim_sys_tree(roots, flt="CPU", sort_by="cpu", root_limit=50)
        self.assertEqual([n["pid"] for n in by_cpu], [1015])

        by_cmd = _filter_sort_slim_sys_tree(roots, search="--token-42", root_limit=50)
        self.assertEqual([n["pid"] for n in by_cmd], [1042])

    def test_cpu_temp_reader_uses_ttl_cache(self) -> None:
        reader = _CpuTempReader(min_interval_sec=2.5)
        fake_row = type("Row", (), {"Name": "CPU Package", "Identifier": "/amdcpu/0/temperature/2", "Value": 65.4})()

        class _FakeSvc:
            def __init__(self) -> None:
                self.calls = 0

            def ExecQuery(self, q: str):
                self.calls += 1
                return [fake_row]

        svc = _FakeSvc()
        with (
            patch("backend.system_monitor._HAS_WMI", True),
            patch.object(reader, "_connect_for_thread", return_value=(svc, "OpenHardwareMonitor")),
            patch("backend.system_monitor.time.monotonic", side_effect=[100.0, 101.0, 103.0]),
        ):
            self.assertEqual(reader.read(), (65.4, "OpenHardwareMonitor"))
            self.assertEqual(reader.read(), (65.4, "OpenHardwareMonitor"))
            self.assertEqual(svc.calls, 1)  # cached within 2.5s TTL
            self.assertEqual(reader.read(), (65.4, "OpenHardwareMonitor"))
            self.assertEqual(svc.calls, 2)  # refreshed after 2.5s

    def test_win32_process_meta_cache_coexists_with_system_monitor(self) -> None:
        if os.name != "nt":
            return
        cache = ProcessMetaCache()
        provider = cache.make_provider()
        self_pid = os.getpid()
        meta = provider(self_pid)
        self.assertIsNotNone(meta)
        assert meta is not None
        self.assertEqual(meta.pid, self_pid)
        # Ensure build_process_tree and SystemMonitor.sample_processes both work in the same process
        roots = build_process_tree({self_pid: {"dedicated_mib": 10.0, "shared_mib": 0.0, "gpu_util": 0.0, "api_type": "3D", "engines": {}}})
        self.assertEqual(len(roots), 1)
        mon = SystemMonitor()
        try:
            sys_roots = mon.sample_processes()
            self.assertTrue(len(sys_roots) >= 1)
        finally:
            mon.close()


if __name__ == "__main__":
    unittest.main()
