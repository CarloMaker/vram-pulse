"""Application controller and pywebview js_api bridge."""

from __future__ import annotations

import ctypes
import os
import threading
import time
import sys
from pathlib import Path
from typing import Any

from backend.config import ConfigStore
from backend.gpu_monitor import GpuMonitor
from backend.history import (
    HistoryBuffer,
    SystemHistoryBuffer,
    export_snapshot_csv,
    export_snapshot_json,
)
from backend.process_tree import build_process_tree, terminate_process, terminate_tree
from backend.startup_manager import (
    add_startup_item,
    public_startup_items,
    remove_startup_item,
    set_startup_item_enabled,
)
from backend.system_monitor import SystemMonitor
from backend.tray import AlertTracker, TrayManager


def check_is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _save_dialog(window: Any, default_filename: str, fmt: str) -> str | None:
    if window is None:
        return None
    try:
        import webview  # type: ignore

        file_dialog = getattr(webview, "FileDialog", None)
        save_mode = getattr(file_dialog, "SAVE", None) if file_dialog else getattr(webview, "SAVE_DIALOG", 30)
        file_types = (
            ("JSON Snapshot (*.json)",)
            if fmt == "json"
            else ("CSV Report (*.csv)",)
        )
        result = window.create_file_dialog(
            save_mode,
            directory=str(Path.home() / "Desktop"),
            save_filename=default_filename,
            file_types=file_types,
        )
        if not result:
            return None
        if isinstance(result, (list, tuple)):
            return str(result[0]) if result else None
        return str(result)
    except Exception:
        return None


def _open_exe_dialog(window: Any) -> str | None:
    if window is None:
        return None
    try:
        import webview  # type: ignore

        file_dialog = getattr(webview, "FileDialog", None)
        open_mode = getattr(file_dialog, "OPEN", None) if file_dialog else getattr(webview, "OPEN_DIALOG", 10)
        result = window.create_file_dialog(
            open_mode,
            allow_multiple=False,
            file_types=(
                "Eseguibili e script (*.exe;*.bat;*.cmd;*.vbs;*.lnk)",
                "Tutti i file (*.*)",
            ),
        )
        if not result:
            return None
        if isinstance(result, (list, tuple)):
            return str(result[0]) if result else None
        return str(result)
    except Exception:
        return None


class AppController:
    """Owns background telemetry loop, state cache, history, alerts, and tray."""

    def __init__(self) -> None:
        self.config = ConfigStore()
        cfg = self.config.get()
        max_samples = int(cfg.get("history_max_samples", 900))
        self.gpu_monitor = GpuMonitor(gpu_index=0)
        self.sys_monitor = SystemMonitor()
        self.history = HistoryBuffer(max_samples=max_samples)
        self.sys_history = SystemHistoryBuffer(max_samples=max_samples)
        self.alerts = AlertTracker()
        self.window: Any = None
        self.quitting = False
        self._is_admin = check_is_admin()
        self._active_tab = "gpu"

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._latest_gpu: dict[str, Any] = {
            "name": "Inizializzazione GPU...",
            "driver": "N/D",
            "total_mib": 0,
            "used_mib": 0,
            "free_mib": 0,
            "pct": 0.0,
            "gpu_util": 0,
            "mem_util": 0,
            "temp_c": 0,
            "fan_pct": None,
            "power_w": 0.0,
            "power_limit_w": 0.0,
            "pstate": "N/D",
            "nvml_status": "init",
            "pdh_status": "init",
        }
        self._latest_processes: list[dict[str, Any]] = []
        self._latest_sys: dict[str, Any] = {
            "cpu_name": "Inizializzazione CPU...",
            "cpu_pct": 0.0,
            "cpu_per_core": [],
            "cpu_cores": 0,
            "cpu_threads": 0,
            "cpu_clock_mhz": 0,
            "cpu_base_mhz": 0,
            "cpu_perf_pct": 100.0,
            "cpu_temp_c": None,
            "cpu_temp_source": None,
            "ram_total_mib": 0.0,
            "ram_used_mib": 0.0,
            "ram_avail_mib": 0.0,
            "ram_pct": 0.0,
            "ram_speed_mhz": None,
            "ram_dimm_count": 0,
            "ram_dimm_summary": "Rilevamento...",
            "swap_total_mib": 0.0,
            "swap_used_mib": 0.0,
            "swap_pct": 0.0,
            "uptime_sec": 0,
            "process_count": 0,
        }
        self._latest_sys_processes: list[dict[str, Any]] = []
        self._updated_at = 0.0
        self._sys_updated_at = 0.0

        self.tray = TrayManager(
            on_open=self.show_window,
            on_export_json=self._tray_export_json,
            on_set_threshold=self._tray_set_threshold,
            on_toggle_alerts=self._tray_toggle_alerts,
            on_toggle_metric=self._tray_toggle_metric,
            on_set_vram_unit=self._tray_set_vram_unit,
            on_quit=self.quit_app,
            get_config=self.config.get,
        )

    def start(self) -> None:
        self._sample_once()
        self._thread = threading.Thread(target=self._poll_loop, name="vram-collector", daemon=True)
        self._thread.start()
        self.tray.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self.tray.stop()
        self.gpu_monitor.close()
        self.sys_monitor.close()

    def set_active_tab(self, tab: str) -> None:
        normalized = str(tab or "gpu").lower()
        if normalized not in ("gpu", "sys", "startup"):
            normalized = "gpu"
        with self._state_lock:
            changed = normalized != self._active_tab
            self._active_tab = normalized
        if normalized == "sys" and changed:
            try:
                sys_procs = self.sys_monitor.sample_processes()
                with self._state_lock:
                    self._latest_sys_processes = sys_procs
                    self._sys_updated_at = time.time()
            except Exception:
                pass

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            interval = float(self.config.get().get("poll_interval_sec", 1.0))
            self._stop_event.wait(interval)
            if self._stop_event.is_set():
                break
            try:
                self._sample_once()
            except Exception:
                pass

    def _sample_once(self) -> None:
        now = time.time()
        with self._state_lock:
            tab = self._active_tab

        gpu_info, per_pid = self.gpu_monitor.sample()
        tree = build_process_tree(per_pid, self_pid=os.getpid())

        if gpu_info.get("total_mib", 0) > 0:
            self.history.append(gpu_info, ts=now)

        sys_info = self.sys_monitor.sample_global()
        self.sys_history.append(sys_info, ts=now)
        sys_tree: list[dict[str, Any]] | None = None
        if tab == "sys":
            try:
                sys_tree = self.sys_monitor.sample_processes()
            except Exception:
                sys_tree = None

        with self._state_lock:
            self._latest_gpu = gpu_info
            self._latest_processes = tree
            self._latest_sys = sys_info
            self._updated_at = now
            if sys_tree is not None:
                self._latest_sys_processes = sys_tree
                self._sys_updated_at = now

        cfg = self.config.get()
        threshold = int(cfg.get("alert_threshold_pct", 90))
        self.tray.update(
            gpu_info,
            sys_info=sys_info,
            threshold=threshold,
            tray_metrics=cfg.get("tray_metrics"),
            vram_unit=str(cfg.get("vram_tray_unit", "pct")),
        )

        if self.alerts.check(
            pct=float(gpu_info.get("pct", 0.0)),
            threshold_pct=threshold,
            hysteresis_pct=int(cfg.get("alert_hysteresis_pct", 5)),
            cooldown_sec=int(cfg.get("alert_cooldown_sec", 60)),
            enabled=bool(cfg.get("alerts_enabled", True)),
            now=now,
        ):
            used_gb = float(gpu_info.get("used_mib", 0)) / 1024.0
            total_gb = float(gpu_info.get("total_mib", 0)) / 1024.0
            top_name = tree[0]["name"] if tree else "N/D"
            self.tray.notify(
                f"VRAM Critica: {gpu_info.get('pct', 0):.0f}%",
                f"{used_gb:.2f} / {total_gb:.2f} GB in uso. Principale: {top_name}",
            )

    def get_snapshot(self, window_sec: int = 60) -> dict[str, Any]:
        with self._state_lock:
            gpu = dict(self._latest_gpu)
            procs = list(self._latest_processes)
            sys_info = dict(self._latest_sys)
            updated_at = self._updated_at

        history = self.history.get_series(window_sec=window_sec)
        total_gpu_procs = sum(1 + p.get("descendant_count", 0) for p in procs)
        return {
            "gpu": gpu,
            "history": history,
            "processes": procs,
            "quick": {
                "gpu_pct": gpu.get("pct", 0.0),
                "cpu_pct": sys_info.get("cpu_pct", 0.0),
                "cpu_temp_c": sys_info.get("cpu_temp_c"),
                "ram_pct": sys_info.get("ram_pct", 0.0),
            },
            "stats": {
                "root_count": len(procs),
                "total_proc_count": total_gpu_procs,
                "samples_buffered": len(self.history),
            },
            "config": self.config.get(),
            "updated_at": updated_at,
            "is_admin": self._is_admin,
        }

    def get_system_snapshot(self, window_sec: int = 60) -> dict[str, Any]:
        with self._state_lock:
            sys_info = dict(self._latest_sys)
            sys_procs = list(self._latest_sys_processes)
            gpu = dict(self._latest_gpu)
            updated_at = self._sys_updated_at or self._updated_at

        history = self.sys_history.get_series(window_sec=window_sec)
        total_procs = sum(1 + p.get("descendant_count", 0) for p in sys_procs)
        return {
            "system": sys_info,
            "history": history,
            "processes": sys_procs,
            "quick": {
                "gpu_pct": gpu.get("pct", 0.0),
                "cpu_pct": sys_info.get("cpu_pct", 0.0),
                "cpu_temp_c": sys_info.get("cpu_temp_c"),
                "ram_pct": sys_info.get("ram_pct", 0.0),
            },
            "stats": {
                "root_count": len(sys_procs),
                "total_proc_count": total_procs,
                "samples_buffered": len(self.sys_history),
            },
            "config": self.config.get(),
            "updated_at": updated_at,
            "is_admin": self._is_admin,
        }

    def get_startup_snapshot(self) -> dict[str, Any]:
        items = public_startup_items(is_admin=self._is_admin)
        enabled_cnt = sum(1 for i in items if i["enabled"])
        reg_cnt = sum(1 for i in items if i["source_kind"] == "registry")
        folder_cnt = sum(1 for i in items if i["source_kind"] == "folder")
        return {
            "items": items,
            "stats": {
                "total": len(items),
                "enabled": enabled_cnt,
                "disabled": len(items) - enabled_cnt,
                "registry": reg_cnt,
                "folder": folder_cnt,
            },
            "config": self.config.get(),
            "is_admin": self._is_admin,
        }

    def show_window(self) -> None:
        win = self.window
        if win is None:
            return
        try:
            win.show()
            win.restore()
        except Exception:
            pass

    def _tray_set_threshold(self, value: int) -> None:
        self.config.update(alert_threshold_pct=value)
        self.alerts.reset()

    def _tray_toggle_alerts(self) -> None:
        current = bool(self.config.get().get("alerts_enabled", True))
        self.config.update(alerts_enabled=not current)

    def _tray_toggle_metric(self, key: str) -> None:
        cfg = self.config.get()
        tm = dict(cfg.get("tray_metrics") or {})
        tm[key] = not bool(tm.get(key, False))
        self.config.update(tray_metrics=tm)
        self.sync_tray_now()

    def _tray_set_vram_unit(self, unit: str) -> None:
        self.config.update(vram_tray_unit="gb" if unit == "gb" else "pct")
        self.sync_tray_now()

    def sync_tray_now(self) -> None:
        cfg = self.config.get()
        with self._state_lock:
            gpu = dict(self._latest_gpu)
            sys_info = dict(self._latest_sys)
        self.tray.update(
            gpu,
            sys_info=sys_info,
            threshold=int(cfg.get("alert_threshold_pct", 90)),
            tray_metrics=cfg.get("tray_metrics"),
            vram_unit=str(cfg.get("vram_tray_unit", "pct")),
        )
        self.tray.reconcile_async()

    def _tray_export_json(self) -> None:
        ts = time.strftime("%Y%m%d_%H%M%S")
        out_path = Path.home() / "Desktop" / f"vram-snapshot-{ts}.json"
        snap = self.get_snapshot(window_sec=300)
        try:
            saved = export_snapshot_json(out_path, snap["gpu"], snap["processes"], snap["history"])
            self.tray.notify("Snapshot esportato", str(saved))
        except Exception as exc:
            self.tray.notify("Errore esportazione", str(exc))

    def quit_app(self) -> None:
        self.quitting = True
        win = self.window
        self.stop()
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass


class JsApi:
    """Public bridge methods exposed to the Cyber-HUD frontend via pywebview."""

    def __init__(self, controller: AppController) -> None:
        self._ctrl = controller

    def get_state(self, window_sec: int = 60) -> dict[str, Any]:
        return self._ctrl.get_snapshot(window_sec=window_sec)

    def get_system_state(self, window_sec: int = 60) -> dict[str, Any]:
        return self._ctrl.get_system_snapshot(window_sec=window_sec)

    def set_active_tab(self, tab: str) -> dict[str, Any]:
        self._ctrl.set_active_tab(tab)
        return {"ok": True, "tab": self._ctrl._active_tab}

    def refresh_now(self, window_sec: int = 60) -> dict[str, Any]:
        try:
            self._ctrl._sample_once()
        except Exception:
            pass
        return self._ctrl.get_snapshot(window_sec=window_sec)

    def refresh_system_now(self, window_sec: int = 60) -> dict[str, Any]:
        try:
            self._ctrl.set_active_tab("sys")
            self._ctrl._sample_once()
        except Exception:
            pass
        return self._ctrl.get_system_snapshot(window_sec=window_sec)

    def get_startup_items(self) -> dict[str, Any]:
        return self._ctrl.get_startup_snapshot()

    def toggle_startup_item(self, item_id: str, enabled: bool) -> dict[str, Any]:
        res = set_startup_item_enabled(
            item_id=str(item_id),
            enabled=bool(enabled),
            is_admin=self._ctrl._is_admin,
        )
        items = res.get("items", [])
        res["stats"] = {
            "total": len(items),
            "enabled": sum(1 for i in items if i["enabled"]),
            "disabled": sum(1 for i in items if not i["enabled"]),
            "registry": sum(1 for i in items if i["source_kind"] == "registry"),
            "folder": sum(1 for i in items if i["source_kind"] == "folder"),
        }
        return res

    def pick_startup_file(self) -> dict[str, Any]:
        selected = _open_exe_dialog(self._ctrl.window)
        if not selected:
            return {"ok": False, "cancelled": True, "path": ""}
        p = Path(selected)
        return {"ok": True, "cancelled": False, "path": str(p), "suggested_name": p.stem}

    def get_self_launch_info(self) -> dict[str, Any]:
        if getattr(sys, "frozen", False):
            return {"name": "VRAM Pulse", "path": str(Path(sys.executable)), "args": ""}
        root = Path(__file__).resolve().parent.parent
        vbs = root / "launch.vbs"
        if vbs.exists():
            return {"name": "VRAM Pulse", "path": str(vbs), "args": ""}
        return {"name": "VRAM Pulse", "path": str(root / "main.py"), "args": ""}

    def add_startup_item(
        self, name: str, exe_path: str, args: str = "", scope: str = "user"
    ) -> dict[str, Any]:
        return add_startup_item(
            name=str(name),
            exe_path=str(exe_path),
            args=str(args or ""),
            scope=str(scope or "user"),
            is_admin=self._ctrl._is_admin,
        )

    def remove_startup_item(self, item_id: str) -> dict[str, Any]:
        return remove_startup_item(
            item_id=str(item_id),
            is_admin=self._ctrl._is_admin,
        )

    def terminate_pid(self, pid: int, force: bool = False, estimated_vram_mib: float = 0.0) -> dict[str, Any]:
        res = terminate_process(
            pid=int(pid),
            force=bool(force),
            estimated_vram_mib=float(estimated_vram_mib),
        )
        try:
            self._ctrl._sample_once()
        except Exception:
            pass
        return res

    def terminate_process_tree(
        self, pid: int, force: bool = False, estimated_vram_mib: float = 0.0
    ) -> dict[str, Any]:
        res = terminate_tree(
            root_pid=int(pid),
            force=bool(force),
            estimated_vram_mib=float(estimated_vram_mib),
        )
        try:
            self._ctrl._sample_once()
        except Exception:
            pass
        return res

    def set_config(self, updates: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(updates, dict):
            return self._ctrl.config.get()
        cfg = self._ctrl.config.update(**updates)
        if "alert_threshold_pct" in updates:
            self._ctrl.alerts.reset()
        if any(k in updates for k in ("tray_metrics", "vram_tray_unit", "alert_threshold_pct")):
            self._ctrl.sync_tray_now()
        return cfg

    def export_snapshot(self, fmt: str = "json", window_sec: int = 300) -> dict[str, Any]:
        kind = "csv" if str(fmt).lower() == "csv" else "json"
        ts = time.strftime("%Y%m%d_%H%M%S")
        default_name = f"vram-snapshot-{ts}.{kind}"
        target = _save_dialog(self._ctrl.window, default_name, kind)
        if not target:
            return {"ok": False, "cancelled": True, "message": "Esportazione annullata"}

        snap = self._ctrl.get_snapshot(window_sec=int(window_sec))
        try:
            if kind == "csv":
                saved = export_snapshot_csv(target, snap["gpu"], snap["processes"])
            else:
                saved = export_snapshot_json(target, snap["gpu"], snap["processes"], snap["history"])
            return {"ok": True, "path": str(saved), "message": f"Salvato in {saved.name}"}
        except Exception as exc:
            return {"ok": False, "cancelled": False, "message": f"Errore salvataggio: {exc}"}

    def quit_app(self) -> None:
        self._ctrl.quit_app()
