"""Unit tests for WDDM PDH sanitization and API classification."""

from __future__ import annotations

import unittest

from backend.gpu_monitor import classify_api_type, sanitize_dedicated_mib


class GpuMonitorHelpersTests(unittest.TestCase):
    def test_sanitize_dwm_dedicated_overflow_uses_local_usage(self) -> None:
        # Matches real RTX 5070 Ti capture where dwm.exe reported 63,621.9 MiB Dedicated
        # while Total Committed was 1,480.9 MiB and Local Usage was 1,139.8 MiB.
        self.assertEqual(
            sanitize_dedicated_mib(
                dedicated_mib=63621.9,
                local_mib=1139.8,
                committed_mib=1480.9,
                gpu_total_mib=16303,
            ),
            1139.8,
        )

    def test_sanitize_keeps_valid_dedicated_usage(self) -> None:
        self.assertEqual(
            sanitize_dedicated_mib(
                dedicated_mib=8992.8,
                local_mib=4567.7,
                committed_mib=9068.4,
                gpu_total_mib=16303,
            ),
            8992.8,
        )

    def test_classify_api_type_handles_wddm_compute_mirroring(self) -> None:
        # Pure compute PID (not in graphics_pids) -> CUDA
        self.assertEqual(classify_api_type(10, {}, {10}, set()), "CUDA")
        # Mirrored in both compute and graphics with 3D engine -> 3D (not CUDA!)
        self.assertEqual(classify_api_type(20, {"3D": 15.0}, {20}, {20}), "3D")
        # Mirrored in both with Compute engine active -> Compute
        self.assertEqual(classify_api_type(30, {"Compute": 42.0, "3D": 1.0}, {30}, {30}), "Compute")
        # Mirrored in both with VideoDecode engine -> Video
        self.assertEqual(classify_api_type(40, {"Video": 12.0}, {40}, {40}), "Video")
        # Neither -> WDDM
        self.assertEqual(classify_api_type(50, {}, set(), set()), "WDDM")


if __name__ == "__main__":
    unittest.main()
