"""Live CPU/RAM telemetry (including real boost & DIMM clocks) and system process tree."""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import threading
import time
from ctypes import wintypes
from typing import Any

import psutil

from backend.process_tree import (
    _color_for_name,
    _format_start_time,
    is_protected_process,
)

_HAS_WIN32 = os.name == "nt"
_UNIX_TO_FILETIME_DIFF = 11644473600

if _HAS_WIN32:
    _k32 = ctypes.WinDLL("kernel32")
    _psapi = ctypes.WinDLL("psapi")

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", ctypes.c_wchar * 260),
        ]

    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    _k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    _k32.Process32FirstW.restype = wintypes.BOOL
    _k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    _k32.Process32NextW.restype = wintypes.BOOL
    _k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.CloseHandle.restype = wintypes.BOOL
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.GetProcessTimes.restype = wintypes.BOOL
    _k32.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    _psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    _psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_PROCESS_MEMORY_COUNTERS),
        wintypes.DWORD,
    ]
    _k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    _k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]


def _query_exe_path(handle: Any) -> str:
    buf = ctypes.create_unicode_buffer(1024)
    size = wintypes.DWORD(len(buf))
    if _k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
        return buf.value
    return ""


def _filetime_to_int(ft: Any) -> int:
    return (int(ft.dwHighDateTime) << 32) | int(ft.dwLowDateTime)


def _filetime_to_unix(ft_int: int) -> float:
    if ft_int <= 0:
        return 0.0
    return max(0.0, (ft_int / 10_000_000.0) - _UNIX_TO_FILETIME_DIFF)


def _read_static_meta(pid: int, name: str, ppid: int, exe_hint: str = "") -> tuple[str, str, str]:
    """Read (exe, cmdline, user) once per PID (fast on Windows; cached by caller)."""
    exe = exe_hint
    cmdline = exe_hint or name
    user = "SYSTEM" if ppid == 0 else "N/D"
    try:
        p = psutil.Process(pid)
        if not exe:
            try:
                exe = p.exe() or ""
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                exe = ""
        try:
            parts = p.cmdline()
            cmdline = " ".join(parts) if parts else (exe or name)
        except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
            cmdline = exe or name
        try:
            u = p.username() or ""
            if "\\" in u:
                u = u.split("\\")[-1]
            if u:
                user = u
        except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
            pass
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
        pass
    return exe, cmdline, user

try:
    import win32pdh  # type: ignore

    _HAS_PDH = True
except Exception:
    win32pdh = None
    _HAS_PDH = False

try:
    import winreg
except Exception:
    winreg = None  # type: ignore

try:
    import pythoncom  # type: ignore
    import win32com.client  # type: ignore

    _HAS_WMI = True
except Exception:
    pythoncom = None
    win32com = None
    _HAS_WMI = False

_MIB = 1024 * 1024
_SYS_TREE_STOP_NAMES: frozenset[str] = frozenset(
    {
        "system",
        "system idle process",
        "idle",
        "smss.exe",
        "csrss.exe",
        "wininit.exe",
        "services.exe",
        "winlogon.exe",
        "explorer.exe",
        "userinit.exe",
    }
)


def _read_cpu_name() -> str:
    if winreg is None:
        return "CPU"
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "ProcessorNameString")
            return str(val).strip()
    except Exception:
        return "CPU"


def _probe_ram_hardware() -> dict[str, Any]:
    """One-shot Win32_PhysicalMemory query for RAM clock speed and DIMM layout."""
    result: dict[str, Any] = {
        "ram_speed_mhz": None,
        "ram_dimm_count": 0,
        "ram_dimm_summary": "N/D",
    }
    try:
        cmd = [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Get-CimInstance Win32_PhysicalMemory -ErrorAction Stop | "
            "Select-Object Speed,ConfiguredClockSpeed,Capacity | ConvertTo-Json -Compress",
        ]
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=creationflags,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return result
        raw = json.loads(proc.stdout.strip())
        dimms = raw if isinstance(raw, list) else [raw]
        if not dimms:
            return result

        speeds = [
            int(d.get("ConfiguredClockSpeed") or d.get("Speed") or 0)
            for d in dimms
            if isinstance(d, dict)
        ]
        caps_gb = [
            int(round(int(d.get("Capacity") or 0) / (1024 ** 3)))
            for d in dimms
            if isinstance(d, dict) and d.get("Capacity")
        ]
        valid_speeds = [s for s in speeds if s > 0]
        speed_mhz = max(valid_speeds) if valid_speeds else None
        count = len(caps_gb) or len(dimms)
        if count > 0 and caps_gb and len(set(caps_gb)) == 1:
            summary = f"{count} × {caps_gb[0]} GB"
        elif caps_gb:
            summary = f"{count} mod. ({sum(caps_gb)} GB)"
        else:
            summary = f"{count} mod."
        if speed_mhz:
            summary = f"{summary} · {speed_mhz} MT/s"

        result["ram_speed_mhz"] = speed_mhz
        result["ram_dimm_count"] = count
        result["ram_dimm_summary"] = summary
    except Exception:
        pass
    return result


class _CpuTempReader:
    """Reads CPU Package/Tctl temperature from OpenHardwareMonitor / LibreHardwareMonitor WMI."""

    _QUERY = "SELECT Name, Value, Identifier FROM Sensor WHERE SensorType = 'Temperature'"
    _NAMESPACES = ("OpenHardwareMonitor", "LibreHardwareMonitor")

    def __init__(self, retry_interval_sec: float = 15.0, min_interval_sec: float = 2.5) -> None:
        self._retry_interval = retry_interval_sec
        self._min_interval = max(0.5, float(min_interval_sec))
        self._next_probe_ts = 0.0
        self._last_read_ts = 0.0
        self._last_result: tuple[float | None, str | None] = (None, None)
        self._active_ns: str | None = None
        self._wmi_by_tid: dict[int, Any] = {}
        self._coinit_tids: set[int] = set()

    def _connect_for_thread(self) -> tuple[Any, str | None]:
        tid = threading.get_ident()
        if tid not in self._coinit_tids:
            try:
                pythoncom.CoInitialize()
            except Exception:
                pass
            self._coinit_tids.add(tid)

        if tid in self._wmi_by_tid and self._active_ns:
            return self._wmi_by_tid[tid], self._active_ns

        now = time.monotonic()
        if now < self._next_probe_ts:
            return None, None

        namespaces = (
            (self._active_ns,) + tuple(n for n in self._NAMESPACES if n != self._active_ns)
            if self._active_ns
            else self._NAMESPACES
        )
        for ns in namespaces:
            try:
                svc = win32com.client.GetObject(f"winmgmts:root/{ns}")
                self._wmi_by_tid[tid] = svc
                self._active_ns = ns
                return svc, ns
            except Exception:
                continue

        self._next_probe_ts = now + self._retry_interval
        return None, None

    def read(self) -> tuple[float | None, str | None]:
        """Return (temp_c, source_name) or (None, None) when no supported WMI sensor is active."""
        if not _HAS_WMI:
            return (None, None)
        now = time.monotonic()
        if self._last_read_ts > 0.0 and (now - self._last_read_ts) < self._min_interval:
            return self._last_result
        svc, ns = self._connect_for_thread()
        if svc is None or ns is None:
            return (None, None)
        try:
            rows = svc.ExecQuery(self._QUERY)
            best_score = -1
            best_temp: float | None = None
            for row in rows:
                name = str(getattr(row, "Name", "") or "").lower()
                ident = str(getattr(row, "Identifier", "") or "").lower()
                if "gpu" in ident or "gpu" in name:
                    continue
                is_cpu = any(k in ident for k in ("cpu", "amdcpu", "intelcpu")) or "cpu" in name
                if not is_cpu:
                    continue
                score = 1
                if "package" in name or "tctl" in name or "tdie" in name:
                    score = 3
                elif "ccd" in name or "core" in name:
                    score = 2
                try:
                    val = float(getattr(row, "Value", 0.0))
                except (TypeError, ValueError):
                    continue
                if 5.0 <= val <= 130.0 and score > best_score:
                    best_score = score
                    best_temp = round(val, 1)
            res = (best_temp, ns if best_temp is not None else None)
            self._last_result = res
            self._last_read_ts = now
            return res
        except Exception:
            tid = threading.get_ident()
            self._wmi_by_tid.pop(tid, None)
            self._next_probe_ts = time.monotonic() + self._retry_interval
            self._last_result = (None, None)
            self._last_read_ts = 0.0
            return (None, None)

    def close(self) -> None:
        self._wmi_by_tid.clear()


class _PdhCpuClock:
    """Reads live Windows CPU boost clock using % Processor Performance * base frequency."""

    def __init__(self) -> None:
        self._query: Any = None
        self._h_perf: Any = None
        self._h_freq: Any = None
        self._ready = False
        self.open()

    def open(self) -> None:
        self.close()
        if not _HAS_PDH:
            return
        try:
            q = win32pdh.OpenQuery()
            h_perf = win32pdh.AddEnglishCounter(
                q, r"\Processor Information(_Total)\% Processor Performance"
            )
            h_freq = win32pdh.AddEnglishCounter(
                q, r"\Processor Information(_Total)\Processor Frequency"
            )
            win32pdh.CollectQueryData(q)
            self._query = q
            self._h_perf = h_perf
            self._h_freq = h_freq
            self._ready = True
        except Exception:
            self.close()

    def close(self) -> None:
        if self._query is not None and _HAS_PDH:
            try:
                win32pdh.CloseQuery(self._query)
            except Exception:
                pass
        self._query = None
        self._h_perf = None
        self._h_freq = None
        self._ready = False

    def read(self, fallback_mhz: float) -> tuple[float, float, float]:
        """Return (live_mhz, base_mhz, perf_pct)."""
        if not self._ready or not _HAS_PDH:
            return (fallback_mhz, fallback_mhz, 100.0)
        try:
            win32pdh.CollectQueryData(self._query)
            _, perf_pct = win32pdh.GetFormattedCounterValue(self._h_perf, win32pdh.PDH_FMT_DOUBLE)
            _, base_mhz = win32pdh.GetFormattedCounterValue(self._h_freq, win32pdh.PDH_FMT_DOUBLE)
            base = float(base_mhz) if base_mhz and base_mhz > 100 else fallback_mhz
            perf = float(perf_pct) if perf_pct and perf_pct > 0 else 100.0
            live = base * (perf / 100.0)
            return (round(live, 0), round(base, 0), round(perf, 1))
        except Exception:
            self.open()
            return (fallback_mhz, fallback_mhz, 100.0)


def build_system_process_tree(
    proc_entries: list[dict[str, Any]],
    self_pid: int | None = None,
) -> list[dict[str, Any]]:
    """Group live OS process entries into a non-double-counted RAM/CPU parent->child tree."""
    if not proc_entries:
        return []

    current_pid = os.getpid() if self_pid is None else self_pid
    by_pid: dict[int, dict[str, Any]] = {int(e["pid"]): e for e in proc_entries if int(e["pid"]) >= 0}
    children_of: dict[int, list[int]] = {pid: [] for pid in by_pid}
    has_parent: set[int] = set()

    for pid, entry in by_pid.items():
        ppid = int(entry.get("ppid", 0) or 0)
        if ppid <= 0 or ppid == pid or ppid not in by_pid:
            continue
        parent = by_pid[ppid]
        p_name = str(parent.get("name", "")).strip().lower()
        if p_name in _SYS_TREE_STOP_NAMES:
            continue
        # PID reuse guard
        p_ct = float(parent.get("create_time", 0.0) or 0.0)
        c_ct = float(entry.get("create_time", 0.0) or 0.0)
        if p_ct > 0 and c_ct > 0 and p_ct > c_ct + 1.0:
            continue
        children_of[ppid].append(pid)
        has_parent.add(pid)

    visited_guard: set[int] = set()

    def make_node(pid: int) -> dict[str, Any]:
        visited_guard.add(pid)
        e = by_pid[pid]
        name = str(e.get("name", f"pid_{pid}"))
        protected = is_protected_process(pid, name, current_pid)
        self_ram = round(float(e.get("ram_mib", 0.0)), 1)
        self_cpu = round(float(e.get("cpu_pct", 0.0)), 1)

        kid_nodes: list[dict[str, Any]] = []
        for cpid in children_of.get(pid, []):
            if cpid not in visited_guard:
                kid_nodes.append(make_node(cpid))
        kid_nodes.sort(key=lambda n: (-n["tree_ram_mib"], -n["tree_cpu_pct"], n["name"].lower()))

        tree_ram = round(self_ram + sum(c["tree_ram_mib"] for c in kid_nodes), 1)
        tree_cpu = round(min(100.0, self_cpu + sum(c["tree_cpu_pct"] for c in kid_nodes)), 1)
        tree_pids = [pid]
        for c in kid_nodes:
            tree_pids.extend(c["tree_pids"])

        desc_count = sum(1 + c["descendant_count"] for c in kid_nodes)
        tree_has_protected = protected or any(c["tree_has_protected"] for c in kid_nodes)

        return {
            "pid": pid,
            "ppid": int(e.get("ppid", 0) or 0),
            "name": name,
            "exe": str(e.get("exe", "")),
            "cmdline": str(e.get("cmdline", "")),
            "user": str(e.get("user", "N/D")),
            "started": _format_start_time(float(e.get("create_time", 0.0) or 0.0)),
            "create_time": float(e.get("create_time", 0.0) or 0.0),
            "threads": int(e.get("threads", 0) or 0),
            "color": _color_for_name(name, protected),
            "protected": protected,
            "tree_has_protected": tree_has_protected,
            "self_ram_mib": self_ram,
            "tree_ram_mib": tree_ram,
            "self_cpu_pct": self_cpu,
            "tree_cpu_pct": tree_cpu,
            "descendant_count": desc_count,
            "tree_pids": tree_pids,
            "children": kid_nodes,
        }

    roots = [make_node(pid) for pid in by_pid if pid not in has_parent and pid not in visited_guard]
    # Safety: include any cycle leftovers as roots
    for pid in by_pid:
        if pid not in visited_guard:
            roots.append(make_node(pid))
    roots.sort(key=lambda n: (-n["tree_ram_mib"], -n["tree_cpu_pct"], n["name"].lower()))
    return roots


class SystemMonitor:
    """Monitors CPU%, per-core load, live boost clock, RAM usage/speed, and OS process tree."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cpu_name = _read_cpu_name()
        self._cores = int(psutil.cpu_count(logical=False) or 1)
        self._threads = int(psutil.cpu_count(logical=True) or 1)
        self._pdh_clock = _PdhCpuClock()
        self._temp_reader = _CpuTempReader()
        self._meta_cache: dict[tuple[int, int], tuple[str, str, str]] = {}
        self._meta_warming = False
        self._cpu_time_prev: dict[tuple[int, int], int] = {}
        self._last_scan_ts = 0.0
        self._last_proc_count = 0
        self._last_per_core: list[float] = []
        self._last_swap: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._last_fallback_mhz = 0.0
        self._last_temp: tuple[float | None, str | None] = (None, None)
        self._ram_hw: dict[str, Any] = {
            "ram_speed_mhz": None,
            "ram_dimm_count": 0,
            "ram_dimm_summary": "Rilevamento...",
        }
        # Prime psutil CPU counters
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)
        # Fetch RAM DIMM speed once in the background without blocking startup
        threading.Thread(target=self._load_ram_hw, name="ram-hw-probe", daemon=True).start()

    def _load_ram_hw(self) -> None:
        info = _probe_ram_hardware()
        with self._lock:
            self._ram_hw = info

    def close(self) -> None:
        with self._lock:
            self._pdh_clock.close()
            self._temp_reader.close()
            self._meta_cache.clear()
            self._cpu_time_prev.clear()

    def sample_global(self, include_details: bool = True, read_temp: bool = True) -> dict[str, Any]:
        """Fast global CPU/RAM/clock snapshot.

        Pass include_details=False when UI CPU tab is not active/visible to skip per-core/swap/pids work.
        """
        cpu_pct = round(float(psutil.cpu_percent(interval=None)), 1)
        vm = psutil.virtual_memory()

        if include_details:
            per_core = [round(float(x), 1) for x in psutil.cpu_percent(interval=None, percpu=True)]
            sw = psutil.swap_memory()
            swap_vals = (round(sw.total / _MIB, 1), round(sw.used / _MIB, 1), round(float(sw.percent), 1))
            freq = psutil.cpu_freq()
            fallback_mhz = float(freq.current) if freq and freq.current else self._last_fallback_mhz
            proc_count = len(psutil.pids())
            self._last_per_core = per_core
            self._last_swap = swap_vals
            self._last_fallback_mhz = fallback_mhz
            self._last_proc_count = proc_count
        else:
            per_core = self._last_per_core
            swap_vals = self._last_swap
            fallback_mhz = self._last_fallback_mhz
            proc_count = self._last_proc_count

        with self._lock:
            live_mhz, base_mhz, perf_pct = self._pdh_clock.read(fallback_mhz)
            if read_temp:
                cpu_temp_c, cpu_temp_src = self._temp_reader.read()
                self._last_temp = (cpu_temp_c, cpu_temp_src)
            else:
                cpu_temp_c, cpu_temp_src = self._last_temp
            ram_hw = dict(self._ram_hw)

        uptime_sec = int(max(0.0, time.time() - float(psutil.boot_time())))
        return {
            "cpu_name": self._cpu_name,
            "cpu_pct": cpu_pct,
            "cpu_per_core": per_core,
            "cpu_cores": self._cores,
            "cpu_threads": self._threads,
            "cpu_clock_mhz": int(round(live_mhz)),
            "cpu_base_mhz": int(round(base_mhz)),
            "cpu_perf_pct": perf_pct,
            "cpu_temp_c": cpu_temp_c,
            "cpu_temp_source": cpu_temp_src,
            "ram_total_mib": round(vm.total / _MIB, 1),
            "ram_used_mib": round(vm.used / _MIB, 1),
            "ram_avail_mib": round(vm.available / _MIB, 1),
            "ram_pct": round(float(vm.percent), 1),
            "ram_speed_mhz": ram_hw["ram_speed_mhz"],
            "ram_dimm_count": ram_hw["ram_dimm_count"],
            "ram_dimm_summary": ram_hw["ram_dimm_summary"],
            "swap_total_mib": swap_vals[0],
            "swap_used_mib": swap_vals[1],
            "swap_pct": swap_vals[2],
            "uptime_sec": uptime_sec,
            "process_count": proc_count,
        }

    def get_process_detail(self, pid: int) -> dict[str, str]:
        """Return full (exe, cmdline, user) for one PID from cache or live lookup."""
        with self._lock:
            for (k_pid, _), meta in self._meta_cache.items():
                if k_pid == pid:
                    return {"exe": meta[0], "cmdline": meta[1], "user": meta[2]}
        exe, cmdline, user = _read_static_meta(pid, f"pid_{pid}", 0)
        return {"exe": exe, "cmdline": cmdline, "user": user}

    def _warm_metadata_bg(self, pending: list[tuple[tuple[int, int], int, str, int, str]]) -> None:
        """Populate cmdline and username asynchronously in small chunks without starving locks."""
        batch: list[tuple[tuple[int, int], tuple[str, str, str]]] = []
        try:
            for idx, (key, pid, name, ppid, exe_hint) in enumerate(pending):
                exe, cmdline, user = _read_static_meta(pid, name, ppid, exe_hint=exe_hint)
                batch.append((key, (exe, cmdline, user)))
                if len(batch) >= 24:
                    with self._lock:
                        for bkey, bval in batch:
                            if bkey in self._meta_cache:
                                self._meta_cache[bkey] = bval
                    batch.clear()
                    time.sleep(0.004)
            if batch:
                with self._lock:
                    for bkey, bval in batch:
                        if bkey in self._meta_cache:
                            self._meta_cache[bkey] = bval
        finally:
            with self._lock:
                self._meta_warming = False

    def sample_processes(self) -> list[dict[str, Any]]:
        """Fast Win32 snapshot (~25-45ms for 500+ processes) with lock-free OS queries & CPU deltas."""
        if not _HAS_WIN32:
            return []

        snap = _k32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
        if not snap or snap == wintypes.HANDLE(-1).value:
            return []

        raw_rows: list[tuple[int, int, int, str]] = []
        pe = _PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(pe)
        try:
            if _k32.Process32FirstW(snap, ctypes.byref(pe)):
                while True:
                    pid = int(pe.th32ProcessID)
                    if pid > 0:
                        raw_rows.append(
                            (
                                pid,
                                int(pe.th32ParentProcessID),
                                int(pe.cntThreads),
                                pe.szExeFile or f"pid_{pid}",
                            )
                        )
                    if not _k32.Process32NextW(snap, ctypes.byref(pe)):
                        break
        finally:
            _k32.CloseHandle(snap)

        now_ts = time.monotonic()
        with self._lock:
            elapsed = (now_ts - self._last_scan_ts) if self._last_scan_ts > 0 else 0.0
            prev_cpu = dict(self._cpu_time_prev)
            meta_snapshot = dict(self._meta_cache)

        divisor = elapsed * float(max(1, self._threads)) if elapsed > 0.05 else 0.0
        entries: list[dict[str, Any]] = []
        alive_keys: set[tuple[int, int]] = set()
        next_cpu: dict[tuple[int, int], int] = {}
        new_meta: dict[tuple[int, int], tuple[str, str, str]] = {}
        pending_meta: list[tuple[tuple[int, int], int, str, int, str]] = []
        ft_c = wintypes.FILETIME()
        ft_e = wintypes.FILETIME()
        ft_k = wintypes.FILETIME()
        ft_u = wintypes.FILETIME()
        pmc = _PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)

        for pid, ppid, threads, name in raw_rows:
            ram_mib = 0.0
            create_ft = 0
            cpu_total_100ns = 0
            exe_fast = ""
            h = _k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                try:
                    if _psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                        ram_mib = round(pmc.WorkingSetSize / _MIB, 1)
                    if _k32.GetProcessTimes(
                        h,
                        ctypes.byref(ft_c),
                        ctypes.byref(ft_e),
                        ctypes.byref(ft_k),
                        ctypes.byref(ft_u),
                    ):
                        create_ft = _filetime_to_int(ft_c)
                        cpu_total_100ns = _filetime_to_int(ft_k) + _filetime_to_int(ft_u)
                    key_probe = (pid, create_ft)
                    if key_probe not in meta_snapshot:
                        exe_fast = _query_exe_path(h)
                finally:
                    _k32.CloseHandle(h)

            key = (pid, create_ft)
            alive_keys.add(key)

            cpu_pct = 0.0
            if cpu_total_100ns > 0:
                next_cpu[key] = cpu_total_100ns
                prev_val = prev_cpu.get(key)
                if prev_val is not None and divisor > 0 and cpu_total_100ns >= prev_val:
                    delta_sec = (cpu_total_100ns - prev_val) / 10_000_000.0
                    cpu_pct = round(min(100.0, max(0.0, (delta_sec / divisor) * 100.0)), 1)

            meta = meta_snapshot.get(key)
            if meta is None:
                fallback_user = "SYSTEM" if ppid == 0 else "N/D"
                meta = (exe_fast, exe_fast or name, fallback_user)
                new_meta[key] = meta
                pending_meta.append((key, pid, name, ppid, exe_fast))
            exe, cmdline, user = meta

            entries.append(
                {
                    "pid": pid,
                    "ppid": ppid,
                    "name": name,
                    "ram_mib": ram_mib,
                    "cpu_pct": cpu_pct,
                    "threads": threads,
                    "exe": exe,
                    "cmdline": cmdline,
                    "user": user,
                    "create_time": _filetime_to_unix(create_ft),
                }
            )

        with self._lock:
            for k, v in new_meta.items():
                self._meta_cache.setdefault(k, v)
            for stale_key in [k for k in self._meta_cache if k not in alive_keys]:
                self._meta_cache.pop(stale_key, None)
            self._cpu_time_prev = next_cpu
            self._last_scan_ts = now_ts
            self._last_proc_count = len(entries)

            if pending_meta and not self._meta_warming:
                self._meta_warming = True
                threading.Thread(
                    target=self._warm_metadata_bg,
                    args=(pending_meta,),
                    name="sys-meta-warm",
                    daemon=True,
                ).start()

        return build_system_process_tree(entries, self_pid=os.getpid())
