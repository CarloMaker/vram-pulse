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


def _find_node_by_pid(nodes: list[dict[str, Any]], pid: int) -> dict[str, Any] | None:
    for node in nodes:
        if node.get("pid") == pid:
            return node
        found = _find_node_by_pid(node.get("children") or [], pid)
        if found is not None:
            return found
    return None


def _slim_gpu_tree(
    nodes: list[dict[str, Any]],
    keep_detail_pid: int | None,
    search: str = "",
) -> list[dict[str, Any]]:
    """Optionally filter by full exe/cmdline and strip heavy strings from unselected GPU rows."""
    q = (search or "").strip().lower()

    def matches(n: dict[str, Any]) -> bool:
        if not q:
            return True
        return (
            q in str(n.get("name", "")).lower()
            or q in str(n.get("pid", ""))
            or q in str(n.get("cmdline", "")).lower()
            or q in str(n.get("exe", "")).lower()
        )

    out: list[dict[str, Any]] = []
    for n in nodes:
        kids = _slim_gpu_tree(n.get("children") or [], keep_detail_pid, search=q)
        if q and not matches(n) and not kids:
            continue
        pid = n["pid"]
        keep = pid == keep_detail_pid
        item: dict[str, Any] = {
            "pid": pid,
            "ppid": n["ppid"],
            "name": n["name"],
            "color": n["color"],
            "api_type": n["api_type"],
            "protected": n["protected"],
            "tree_has_protected": n["tree_has_protected"],
            "self_dedicated_mib": n["self_dedicated_mib"],
            "tree_dedicated_mib": n["tree_dedicated_mib"],
            "self_shared_mib": n["self_shared_mib"],
            "tree_shared_mib": n["tree_shared_mib"],
            "gpu_util": n["gpu_util"],
            "tree_gpu_util": n["tree_gpu_util"],
            "descendant_count": n["descendant_count"],
            "children": kids,
        }
        if keep:
            item["exe"] = n.get("exe", "")
            item["cmdline"] = n.get("cmdline", "")
            item["user"] = n.get("user", "N/D")
            item["started"] = n.get("started", "N/D")
            item["ram_mib"] = n.get("ram_mib", 0.0)
            item["engines"] = n.get("engines", {})
        out.append(item)
    return out


def _filter_sort_slim_sys_tree(
    roots: list[dict[str, Any]],
    search: str = "",
    flt: str = "ALL",
    sort_by: str = "ram",
    keep_detail_pid: int | None = None,
    root_limit: int = 160,
) -> list[dict[str, Any]]:
    """Filter, sort, cap, and slim the system process tree server-side (cuts IPC ~15-20x)."""
    q = (search or "").strip().lower()
    flt_u = (flt or "ALL").upper()
    sort_k = (sort_by or "ram").lower()

    def matches(n: dict[str, Any]) -> bool:
        if flt_u == "CPU" and float(n.get("tree_cpu_pct", 0.0)) < 0.5:
            return False
        if flt_u == "RAM" and float(n.get("tree_ram_mib", 0.0)) < 100.0:
            return False
        if flt_u == "PROT" and not n.get("protected", False):
            return False
        if not q:
            return True
        return (
            q in str(n.get("name", "")).lower()
            or q in str(n.get("pid", ""))
            or q in str(n.get("user", "")).lower()
            or q in str(n.get("cmdline", "")).lower()
            or q in str(n.get("exe", "")).lower()
        )

    def sort_key(n: dict[str, Any]) -> Any:
        if sort_k == "name":
            return (str(n.get("name", "")).lower(), int(n.get("pid", 0)))
        if sort_k == "pid":
            return (int(n.get("pid", 0)),)
        if sort_k == "cpu":
            return (-float(n.get("tree_cpu_pct", 0.0)), -float(n.get("tree_ram_mib", 0.0)), str(n.get("name", "")).lower())
        return (-float(n.get("tree_ram_mib", 0.0)), -float(n.get("tree_cpu_pct", 0.0)), str(n.get("name", "")).lower())

    def filter_nodes(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        res: list[dict[str, Any]] = []
        for n in nodes:
            kids = filter_nodes(n.get("children") or [])
            if matches(n) or kids:
                res.append((n, kids))
        res.sort(key=lambda pair: sort_key(pair[0]))
        return res

    filtered = filter_nodes(roots)
    if not q and root_limit > 0 and len(filtered) > root_limit:
        filtered = filtered[:root_limit]

    effective_detail_pid = keep_detail_pid
    if effective_detail_pid is None and filtered:
        effective_detail_pid = filtered[0][0]["pid"]

    def slim_pairs(pairs: list[tuple[dict[str, Any], list[Any]]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for n, kids in pairs:
            pid = n["pid"]
            keep = pid == effective_detail_pid
            item: dict[str, Any] = {
                "pid": pid,
                "ppid": n["ppid"],
                "name": n["name"],
                "user": n.get("user", "N/D"),
                "threads": n.get("threads", 0),
                "color": n["color"],
                "protected": n["protected"],
                "tree_has_protected": n["tree_has_protected"],
                "self_ram_mib": n["self_ram_mib"],
                "tree_ram_mib": n["tree_ram_mib"],
                "self_cpu_pct": n["self_cpu_pct"],
                "tree_cpu_pct": n["tree_cpu_pct"],
                "descendant_count": n["descendant_count"],
                "children": slim_pairs(kids),
            }
            if keep:
                item["exe"] = n.get("exe", "")
                item["cmdline"] = n.get("cmdline", "")
                item["started"] = n.get("started", "N/D")
            out.append(item)
        return out

    return slim_pairs(filtered)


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
        self._window_visible = True

        self._stop_event = threading.Event()
        self._poll_wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._gpu_seq = 0
        self._sys_seq = 0
        self._last_sys_proc_ts = 0.0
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
        self._poll_wake.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self.tray.stop()
        self.gpu_monitor.close()
        self.sys_monitor.close()

    def is_window_visible(self) -> bool:
        with self._state_lock:
            return self._window_visible

    def _notify_ui_visibility(self, visible: bool) -> None:
        win = self.window
        if win is None or self.quitting:
            return
        flag = "true" if visible else "false"

        def _push() -> None:
            try:
                win.evaluate_js(
                    f"window.__vramPulseSetVisible && window.__vramPulseSetVisible({flag})"
                )
            except Exception:
                pass

        threading.Thread(target=_push, name="ui-vis-sync", daemon=True).start()

    def set_window_visible(self, visible: bool, notify_ui: bool = True) -> None:
        vis = bool(visible)
        with self._state_lock:
            prev = self._window_visible
            self._window_visible = vis
            if vis and not prev:
                self._last_sys_proc_ts = 0.0
        if vis and not prev:
            self._poll_wake.set()
        if notify_ui and vis != prev:
            self._notify_ui_visibility(vis)

    def set_active_tab(self, tab: str) -> None:
        normalized = str(tab or "gpu").lower()
        if normalized not in ("gpu", "sys", "startup"):
            normalized = "gpu"
        with self._state_lock:
            changed = normalized != self._active_tab
            self._active_tab = normalized
            if changed:
                self._last_sys_proc_ts = 0.0
        if changed:
            if normalized == "sys":
                try:
                    now = time.time()
                    sys_info = self.sys_monitor.sample_global(include_details=True, read_temp=True)
                    sys_procs = self.sys_monitor.sample_processes()
                    with self._state_lock:
                        self._latest_sys = sys_info
                        self._latest_sys_processes = sys_procs
                        self._sys_updated_at = now
                        self._last_sys_proc_ts = time.monotonic()
                        self._sys_seq += 1
                except Exception:
                    pass
            elif normalized == "gpu":
                try:
                    self._sample_once(force_procs=True)
                except Exception:
                    pass

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            cfg = self.config.get()
            base_interval = float(cfg.get("poll_interval_sec", 1.0))
            with self._state_lock:
                visible = self._window_visible
                tab = self._active_tab
            # Slow down gently when hidden in tray or on static Startup tab.
            if not visible or tab == "startup":
                wait_sec = max(base_interval, 2.0)
            else:
                wait_sec = base_interval

            woken = self._poll_wake.wait(wait_sec)
            if woken:
                self._poll_wake.clear()
            if self._stop_event.is_set():
                break
            try:
                self._sample_once()
            except Exception:
                pass

    def _sample_once(self, force_procs: bool = False) -> None:
        now = time.time()
        mono = time.monotonic()
        with self._state_lock:
            tab = self._active_tab
            visible = self._window_visible
            last_sys_proc_ts = self._last_sys_proc_ts

        cfg = self.config.get()
        tray_metrics = cfg.get("tray_metrics") or {}

        need_gpu_procs = force_procs or (visible and tab == "gpu")
        gpu_info, per_pid = self.gpu_monitor.sample(include_processes=need_gpu_procs)
        tree: list[dict[str, Any]] | None = None
        if need_gpu_procs:
            tree = build_process_tree(per_pid, self_pid=os.getpid())

        if gpu_info.get("total_mib", 0) > 0:
            self.history.append(gpu_info, ts=now)

        need_sys_details = force_procs or (visible and tab == "sys")
        need_cpu_temp = visible or bool(tray_metrics.get("cpu_temp", False))
        sys_info = self.sys_monitor.sample_global(
            include_details=need_sys_details,
            read_temp=need_cpu_temp,
        )
        self.sys_history.append(sys_info, ts=now)

        sys_tree: list[dict[str, Any]] | None = None
        need_sys_procs = (visible and tab == "sys") and (
            force_procs or (mono - last_sys_proc_ts) >= 1.85
        )
        if need_sys_procs:
            try:
                sys_tree = self.sys_monitor.sample_processes()
            except Exception:
                sys_tree = None

        with self._state_lock:
            self._latest_gpu = gpu_info
            if tree is not None:
                self._latest_processes = tree
            self._latest_sys = sys_info
            self._updated_at = now
            self._gpu_seq += 1
            if sys_tree is not None:
                self._latest_sys_processes = sys_tree
                self._sys_updated_at = now
                self._last_sys_proc_ts = mono
                self._sys_seq += 1
            elif visible and tab == "sys":
                # Still bump sys_seq so CPU/RAM gauges & chart update smoothly at 1s even between 2s tree scans
                self._sys_seq += 1

        threshold = int(cfg.get("alert_threshold_pct", 90))
        self.tray.update(
            gpu_info,
            sys_info=sys_info,
            threshold=threshold,
            tray_metrics=tray_metrics,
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
            # If alert fired while hidden in tray, fetch top GPU consumer once on-demand.
            alert_tree = tree
            if alert_tree is None:
                try:
                    _, alert_pids = self.gpu_monitor.sample(include_processes=True)
                    alert_tree = build_process_tree(alert_pids, self_pid=os.getpid())
                    with self._state_lock:
                        self._latest_processes = alert_tree
                except Exception:
                    alert_tree = []
            used_gb = float(gpu_info.get("used_mib", 0)) / 1024.0
            total_gb = float(gpu_info.get("total_mib", 0)) / 1024.0
            top_name = alert_tree[0]["name"] if alert_tree else "N/D"
            self.tray.notify(
                f"VRAM Critica: {gpu_info.get('pct', 0):.0f}%",
                f"{used_gb:.2f} / {total_gb:.2f} GB in uso. Principale: {top_name}",
            )

    def get_snapshot(
        self,
        window_sec: int = 60,
        selected_pid: int | None = None,
        slim: bool = False,
        last_seq: int = -1,
        search: str = "",
    ) -> dict[str, Any]:
        with self._state_lock:
            seq = self._gpu_seq
            if last_seq >= 0 and seq == last_seq:
                return {"unchanged": True, "seq": seq}
            gpu = dict(self._latest_gpu)
            procs = list(self._latest_processes)
            sys_info = dict(self._latest_sys)
            updated_at = self._updated_at

        history = self.history.get_series(window_sec=window_sec)
        total_gpu_procs = sum(1 + p.get("descendant_count", 0) for p in procs)
        out_procs = procs
        if slim:
            keep_pid = selected_pid if (selected_pid is not None and _find_node_by_pid(procs, selected_pid)) else (
                procs[0]["pid"] if procs else None
            )
            out_procs = _slim_gpu_tree(procs, keep_pid, search=search)

        return {
            "seq": seq,
            "gpu": gpu,
            "history": history,
            "processes": out_procs,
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

    def get_system_snapshot(
        self,
        window_sec: int = 60,
        search: str = "",
        flt: str = "ALL",
        sort_by: str = "ram",
        selected_pid: int | None = None,
        slim: bool = False,
        last_seq: int = -1,
    ) -> dict[str, Any]:
        with self._state_lock:
            seq = self._sys_seq
            if last_seq >= 0 and seq == last_seq:
                return {"unchanged": True, "seq": seq}
            sys_info = dict(self._latest_sys)
            sys_procs = list(self._latest_sys_processes)
            gpu = dict(self._latest_gpu)
            updated_at = self._sys_updated_at or self._updated_at

        history = self.sys_history.get_series(window_sec=window_sec)
        total_procs = sum(1 + p.get("descendant_count", 0) for p in sys_procs)
        out_procs = (
            _filter_sort_slim_sys_tree(
                sys_procs,
                search=search,
                flt=flt,
                sort_by=sort_by,
                keep_detail_pid=selected_pid,
                root_limit=160,
            )
            if slim
            else sys_procs
        )
        return {
            "seq": seq,
            "system": sys_info,
            "history": history,
            "processes": out_procs,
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

    def get_process_detail(self, pid: int, source: str = "gpu") -> dict[str, Any]:
        """Return full metadata for one selected PID without sending all cmdlines every tick."""
        target_pid = int(pid)
        with self._state_lock:
            roots = self._latest_processes if source == "gpu" else self._latest_sys_processes
            node = _find_node_by_pid(roots, target_pid)
        if node is not None:
            return {
                "ok": True,
                "pid": target_pid,
                "exe": node.get("exe", ""),
                "cmdline": node.get("cmdline", ""),
                "user": node.get("user", "N/D"),
                "started": node.get("started", "N/D"),
                "ram_mib": node.get("ram_mib", node.get("self_ram_mib", 0.0)),
                "engines": node.get("engines", {}),
            }
        meta = self.sys_monitor.get_process_detail(target_pid)
        return {
            "ok": True,
            "pid": target_pid,
            "exe": meta.get("exe", ""),
            "cmdline": meta.get("cmdline", ""),
            "user": meta.get("user", "N/D"),
            "started": "N/D",
            "ram_mib": 0.0,
            "engines": {},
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
        self.set_window_visible(True, notify_ui=True)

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
            self._gpu_seq += 1
            self._sys_seq += 1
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
        try:
            self._sample_once(force_procs=True)
        except Exception:
            pass
        snap = self.get_snapshot(window_sec=300, slim=False)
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

    def get_state(
        self,
        window_sec: int = 60,
        selected_pid: int | None = None,
        last_seq: int = -1,
        search: str = "",
    ) -> dict[str, Any]:
        sel = int(selected_pid) if selected_pid is not None else None
        return self._ctrl.get_snapshot(
            window_sec=int(window_sec),
            selected_pid=sel,
            slim=True,
            last_seq=int(last_seq),
            search=str(search or ""),
        )

    def get_system_state(
        self,
        window_sec: int = 60,
        search: str = "",
        flt: str = "ALL",
        sort_by: str = "ram",
        selected_pid: int | None = None,
        last_seq: int = -1,
    ) -> dict[str, Any]:
        sel = int(selected_pid) if selected_pid is not None else None
        return self._ctrl.get_system_snapshot(
            window_sec=int(window_sec),
            search=str(search or ""),
            flt=str(flt or "ALL"),
            sort_by=str(sort_by or "ram"),
            selected_pid=sel,
            slim=True,
            last_seq=int(last_seq),
        )

    def get_process_detail(self, pid: int, source: str = "gpu") -> dict[str, Any]:
        return self._ctrl.get_process_detail(int(pid), source=str(source or "gpu"))

    def is_window_visible(self) -> bool:
        return self._ctrl.is_window_visible()

    def set_active_tab(self, tab: str) -> dict[str, Any]:
        self._ctrl.set_active_tab(tab)
        return {"ok": True, "tab": self._ctrl._active_tab}

    def refresh_now(self, window_sec: int = 60, selected_pid: int | None = None) -> dict[str, Any]:
        try:
            self._ctrl._sample_once(force_procs=True)
        except Exception:
            pass
        sel = int(selected_pid) if selected_pid is not None else None
        return self._ctrl.get_snapshot(window_sec=int(window_sec), selected_pid=sel, slim=True)

    def refresh_system_now(
        self,
        window_sec: int = 60,
        search: str = "",
        flt: str = "ALL",
        sort_by: str = "ram",
        selected_pid: int | None = None,
    ) -> dict[str, Any]:
        try:
            self._ctrl.set_active_tab("sys")
            self._ctrl._sample_once(force_procs=True)
        except Exception:
            pass
        sel = int(selected_pid) if selected_pid is not None else None
        return self._ctrl.get_system_snapshot(
            window_sec=int(window_sec),
            search=str(search or ""),
            flt=str(flt or "ALL"),
            sort_by=str(sort_by or "ram"),
            selected_pid=sel,
            slim=True,
        )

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
            self._ctrl._sample_once(force_procs=True)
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
            self._ctrl._sample_once(force_procs=True)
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
        with self._ctrl._state_lock:
            self._ctrl._gpu_seq += 1
            self._ctrl._sys_seq += 1
        return cfg

    def export_snapshot(self, fmt: str = "json", window_sec: int = 300) -> dict[str, Any]:
        kind = "csv" if str(fmt).lower() == "csv" else "json"
        ts = time.strftime("%Y%m%d_%H%M%S")
        default_name = f"vram-snapshot-{ts}.{kind}"
        target = _save_dialog(self._ctrl.window, default_name, kind)
        if not target:
            return {"ok": False, "cancelled": True, "message": "Esportazione annullata"}

        # Ensure GPU process tree is populated even if user exports immediately after opening from tray.
        try:
            self._ctrl._sample_once(force_procs=True)
        except Exception:
            pass
        snap = self._ctrl.get_snapshot(window_sec=int(window_sec), slim=False)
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
