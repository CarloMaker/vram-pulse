"""Unit tests for multi-metric tray rendering, tooltips, and config persistence."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.config import ConfigStore
from backend.tray import (
    format_tray_tooltip,
    format_vram_badge_text,
    render_metric_icon,
)


class TrayMetricsTests(unittest.TestCase):
    def test_config_persists_and_merges_tray_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            store = ConfigStore(path=path)
            cfg = store.get()
            self.assertTrue(cfg["tray_metrics"]["vram"])
            self.assertFalse(cfg["tray_metrics"]["cpu_temp"])
            self.assertEqual(cfg["vram_tray_unit"], "pct")

            updated = store.update(tray_metrics={"cpu_temp": True, "mem_usage": True}, vram_tray_unit="gb")
            self.assertTrue(updated["tray_metrics"]["vram"])
            self.assertTrue(updated["tray_metrics"]["cpu_temp"])
            self.assertTrue(updated["tray_metrics"]["mem_usage"])
            self.assertFalse(updated["tray_metrics"]["cpu_usage"])
            self.assertEqual(updated["vram_tray_unit"], "gb")

            # Reload from disk
            reloaded = ConfigStore(path=path).get()
            self.assertEqual(reloaded["tray_metrics"], updated["tray_metrics"])
            self.assertEqual(reloaded["vram_tray_unit"], "gb")

    def test_vram_badge_text_modes(self) -> None:
        self.assertEqual(format_vram_badge_text(13870, 85.1, "pct"), "85")
        self.assertEqual(format_vram_badge_text(13870, 85.1, "gb"), "14G")
        self.assertEqual(format_vram_badge_text(4300, 26.4, "gb"), "4.2")

    def test_tooltip_contains_all_metrics_and_respects_windows_limit(self) -> None:
        gpu = {"used_mib": 13870, "total_mib": 16303, "pct": 85.1}
        sys_info = {
            "cpu_pct": 35.0,
            "cpu_temp_c": 72.4,
            "ram_pct": 62.8,
            "ram_used_mib": 40600,
            "ram_total_mib": 64629,
        }
        tip = format_tray_tooltip(gpu, sys_info, {"vram": True, "cpu_temp": True, "cpu_usage": True, "mem_usage": True})
        self.assertLessEqual(len(tip), 127)
        self.assertIn("VRAM", tip)
        self.assertIn("CPU 35%", tip)
        self.assertIn("72°C", tip)
        self.assertIn("RAM", tip)

    def test_render_metric_icon_outputs_rgba_image(self) -> None:
        img = render_metric_icon("94°", (255, 61, 113, 255), fill_pct=91.0, size=64)
        self.assertIsNotNone(img)
        self.assertEqual(img.size, (64, 64))
        self.assertEqual(img.mode, "RGBA")


if __name__ == "__main__":
    unittest.main()
