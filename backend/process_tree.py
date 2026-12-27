"""Process tree builder, metadata inspection, safety guards, and termination."""

from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Any, Callable

import psutil

_HAS_WIN32 = os.name == "nt"
_MIB = 1024 * 1024
_UNIX_TO_FILETIME_DIFF = 11644473600

if _HAS_WIN32:
    _pt_k32 = ctypes.WinDLL("kernel32")
    _pt_psapi = ctypes.WinDLL("psapi")

    class _PT_PROCESSENTRY32W(ctypes.Structure):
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

    class _PT_PROCESS_MEMORY_COUNTERS(ctypes.Structure):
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

    _pt_k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _pt_k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    _pt_k32.Process32FirstW.restype = wintypes.BOOL
    _pt_k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PT_PROCESSENTRY32W)]
    _pt_k32.Process32NextW.restype = wintypes.BOOL
    _pt_k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PT_PROCESSENTRY32W)]
    _pt_k32.OpenProcess.restype = wintypes.HANDLE
    _pt_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _pt_k32.CloseHandle.restype = wintypes.BOOL
    _pt_k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _pt_k32.GetProcessTimes.restype = wintypes.BOOL
    _pt_k32.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    _pt_psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    _pt_psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_PT_PROCESS_MEMORY_COUNTERS),
        wintypes.DWORD,
    ]
    _pt_k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    _pt_k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]

# System-critical processes that must never be terminated from the UI.
PROTECTED_NAMES: frozenset[str] = frozenset(
    {
        "system",
        "system idle process",
        "idle",
        "registry",
        "memory compression",
        "memcompression",
        "smss.exe",
        "csrss.exe",
        "wininit.exe",
        "services.exe",
        "lsass.exe",
        "winlogon.exe",
        "dwm.exe",
        "fontdrvhost.exe",
        "wudfhost.exe",
    }
)

# Generic OS/shell/IDE containers: stop upward tree grouping before these
# so unrelated user apps are not lumped into one giant tree.
SHELL_STOP_NAMES: frozenset[str] = frozenset(
    {
        "explorer.exe",
        "wininit.exe",
        "services.exe",
        "svchost.exe",
        "winlogon.exe",
        "smss.exe",
        "csrss.exe",
        "sihost.exe",
        "applicationframehost.exe",
        "searchhost.exe",
        "runtimebroker.exe",
        "taskhostw.exe",
        "userinit.exe",
        "cmd.exe",
        "powershell.exe",
        "pwsh.exe",
        "windowsterminal.exe",
        "conhost.exe",
        "code.exe",
        "cursor.exe",
        "windsurf.exe",
        "devenv.exe",
        "antigravity.exe",
    }
)

API_PRIORITY: dict[str, int] = {
    "CUDA": 6,
    "Compute": 5,
    "3D": 4,
    "Video": 3,
    "Copy": 2,
    "WDDM": 1,
}

# Distinct Neon Cyber-HUD palette assigned deterministically by process name.
_PALETTE = (
    "#00ff9c",
    "#00f0ff",
    "#a855f7",
    "#38bdf8",
    "#f59e0b",
    "#fb7185",
    "#2dd4bf",
    "#818cf8",
)


@dataclass
class ProcMeta:
    pid: int
    ppid: int
    name: str
    exe: str = ""
    cmdline: str = ""
    user: str = ""
    create_time: float = 0.0
    ram_mib: float = 0.0
    cpu_pct: float = 0.0


def _color_for_name(name: str, protected: bool) -> str:
    if protected:
        return "#64748b"
    h = 0
    for ch in name.lower():
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return _PALETTE[h % len(_PALETTE)]


def _format_start_time(ts: float) -> str:
    if ts <= 0:
        return "N/D"
    try:
        return time.strftime("%H:%M:%S", time.localtime(ts))
    except Exception:
        return "N/D"


def _dir_of(exe_path: str) -> str:
    if not exe_path:
        return ""
    return os.path.dirname(os.path.normcase(exe_path))


def _base_stem(name: str) -> str:
    stem = os.path.splitext(name.lower())[0]
    for sep in ("_", "-", "."):
        if sep in stem:
            return stem.split(sep)[0]
    return stem


def is_protected_process(pid: int, name: str, self_pid: int | None = None) -> bool:
    if self_pid is None:
        self_pid = os.getpid()
    if pid in (0, 4, self_pid):
        return True
    return name.strip().lower() in PROTECTED_NAMES


def _ft_to_int(ft: Any) -> int:
    return (int(ft.dwHighDateTime) << 32) | int(ft.dwLowDateTime)


def _ft_to_unix(ft_int: int) -> float:
    if ft_int <= 0:
        return 0.0
    return max(0.0, (ft_int / 10_000_000.0) - _UNIX_TO_FILETIME_DIFF)


def _query_win32_exe(handle: Any) -> str:
    buf = ctypes.create_unicode_buffer(1024)
    size = wintypes.DWORD(len(buf))
    if _pt_k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
        return buf.value
    return ""


def _read_cmdline_and_user(pid: int, name: str, ppid: int, exe_hint: str) -> tuple[str, str, str]:
    """Read (exe, cmdline, user) once per (pid, create_time) without calling slow ppid/memory_info."""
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


class ProcessMetaCache:
    """Fast single-snapshot Win32 metadata provider with persistent (pid, create_ft) cache."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._static_cache: dict[tuple[int, int], tuple[str, str, str]] = {}

    def clear(self) -> None:
        with self._lock:
            self._static_cache.clear()

    @staticmethod
    def _snapshot_pids() -> dict[int, tuple[int, str]]:
        """Take one Toolhelp32 snapshot mapping pid -> (ppid, name) in ~1-2ms."""
        snap = _pt_k32.CreateToolhelp32Snapshot(0x00000002, 0)
        if not snap or snap == wintypes.HANDLE(-1).value:
            return {}
        table: dict[int, tuple[int, str]] = {}
        pe = _PT_PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(pe)
        try:
            if _pt_k32.Process32FirstW(snap, ctypes.byref(pe)):
                while True:
                    pid = int(pe.th32ProcessID)
                    if pid > 0:
                        table[pid] = (int(pe.th32ParentProcessID), pe.szExeFile or f"pid_{pid}")
                    if not _pt_k32.Process32NextW(snap, ctypes.byref(pe)):
                        break
        finally:
            _pt_k32.CloseHandle(snap)
        return table

    def make_provider(self) -> Callable[[int], ProcMeta | None]:
        """Return a per-tick metadata lookup backed by one OS process snapshot and static cache."""
        if not _HAS_WIN32:
            return read_live_proc_meta

        snap_table = self._snapshot_pids()
        if not snap_table:
            return read_live_proc_meta

        with self._lock:
            for stale_key in [k for k in self._static_cache if k[0] not in snap_table]:
                self._static_cache.pop(stale_key, None)

        ft_c = wintypes.FILETIME()
        ft_e = wintypes.FILETIME()
        ft_k = wintypes.FILETIME()
        ft_u = wintypes.FILETIME()
        pmc = _PT_PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)

        def lookup(pid: int) -> ProcMeta | None:
            row = snap_table.get(pid)
            if row is None:
                return None
            ppid, name = row
            create_ft = 0
            ram_mib = 0.0
            exe_hint = ""
            opened = False

            h = _pt_k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                opened = True
                try:
                    if _pt_k32.GetProcessTimes(
                        h,
                        ctypes.byref(ft_c),
                        ctypes.byref(ft_e),
                        ctypes.byref(ft_k),
                        ctypes.byref(ft_u),
                    ):
                        create_ft = _ft_to_int(ft_c)
                    if _pt_psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                        ram_mib = round(pmc.WorkingSetSize / _MIB, 1)
                    key = (pid, create_ft)
                    with self._lock:
                        cached = self._static_cache.get(key)
                    if cached is None:
                        exe_hint = _query_win32_exe(h)
                finally:
                    _pt_k32.CloseHandle(h)
            else:
                cached = None

            if opened:
                key = (pid, create_ft)
                if cached is None:
                    cached = _read_cmdline_and_user(pid, name, ppid, exe_hint)
                    with self._lock:
                        self._static_cache[key] = cached
                exe, cmdline, user = cached
            else:
                exe = ""
                cmdline = name
                user = "SYSTEM" if ppid == 0 else "PROTETTO"

            return ProcMeta(
                pid=pid,
                ppid=ppid,
                name=name,
                exe=exe,
                cmdline=cmdline,
                user=user,
                create_time=_ft_to_unix(create_ft),
                ram_mib=ram_mib,
                cpu_pct=0.0,
            )

        return lookup


_DEFAULT_META_CACHE = ProcessMetaCache()


def read_live_proc_meta(pid: int) -> ProcMeta | None:
    """Safely read OS metadata for a single PID using psutil."""
    try:
        p = psutil.Process(pid)
        with p.oneshot():
            name = p.name() or f"pid_{pid}"
            ppid = int(p.ppid() or 0)
            create_time = float(p.create_time() or 0.0)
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
                user = p.username() or ""
                if "\\" in user:
                    user = user.split("\\")[-1]
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                user = "SYSTEM" if ppid == 0 else "N/D"
            try:
                ram_mib = round(p.memory_info().rss / (1024 * 1024), 1)
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                ram_mib = 0.0
            try:
                cpu_pct = round(float(p.cpu_percent(interval=None)), 1)
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                cpu_pct = 0.0
        return ProcMeta(
            pid=pid,
            ppid=ppid,
            name=name,
            exe=exe,
            cmdline=cmdline,
            user=user,
            create_time=create_time,
            ram_mib=ram_mib,
            cpu_pct=cpu_pct,
        )
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        return None
    except psutil.AccessDenied:
        return ProcMeta(pid=pid, ppid=0, name=f"pid_{pid}", user="PROTETTO")


def _same_app_family(parent: ProcMeta, child: ProcMeta) -> bool:
    p_name = parent.name.lower()
    if p_name in SHELL_STOP_NAMES or p_name in PROTECTED_NAMES:
        return False
    if p_name == child.name.lower():
        return True
    p_dir = _dir_of(parent.exe)
    c_dir = _dir_of(child.exe)
    if p_dir and c_dir and (c_dir == p_dir or c_dir.startswith(p_dir + os.sep)):
        # Avoid lumping everything under generic System32 / Windows roots.
        low = p_dir.lower()
        if not low.endswith(("\\system32", "\\syswow64", "\\windows")):
            return True
    p_stem = _base_stem(parent.name)
    c_stem = _base_stem(child.name)
    if len(p_stem) >= 4 and p_stem == c_stem:
        return True
    return False


def build_process_tree(
    gpu_stats_by_pid: dict[int, dict[str, Any]],
    proc_provider: Callable[[int], ProcMeta | None] | None = None,
    self_pid: int | None = None,
) -> list[dict[str, Any]]:
    """Build a non-double-counted parent->child GPU process tree."""
    if not gpu_stats_by_pid:
        return []

    get_meta = proc_provider if proc_provider is not None else _DEFAULT_META_CACHE.make_provider()
    current_pid = os.getpid() if self_pid is None else self_pid
    meta_cache: dict[int, ProcMeta | None] = {}

    def fetch(pid: int) -> ProcMeta | None:
        if pid not in meta_cache:
            meta_cache[pid] = get_meta(pid)
        return meta_cache[pid]

    # Step 1: Collect metadata for every active GPU PID.
    gpu_pids: set[int] = set()
    for pid in gpu_stats_by_pid:
        meta = fetch(pid)
        if meta is not None:
            gpu_pids.add(pid)

    if not gpu_pids:
        return []

    # Step 2: Walk upward from each GPU PID to map real ancestor links (with PID-reuse guard).
    ancestor_chain: dict[int, list[int]] = {}
    gpu_descendants_by_ancestor: dict[int, set[int]] = {}

    for pid in gpu_pids:
        chain: list[int] = []
        visited = {pid}
        child_meta = fetch(pid)
        cur_meta = child_meta
        while cur_meta is not None and cur_meta.ppid > 0 and cur_meta.ppid not in visited:
            parent_pid = cur_meta.ppid
            parent_meta = fetch(parent_pid)
            if parent_meta is None:
                break
            # PID reuse guard: parent must not be newer than child.
            if (
                parent_meta.create_time > 0
                and cur_meta.create_time > 0
                and parent_meta.create_time > cur_meta.create_time + 1.0
            ):
                break
            visited.add(parent_pid)
            if parent_meta.name.lower() in SHELL_STOP_NAMES:
                break
            if is_protected_process(parent_pid, parent_meta.name, current_pid):
                break
            chain.append(parent_pid)
            gpu_descendants_by_ancestor.setdefault(parent_pid, set()).add(pid)
            cur_meta = parent_meta
        ancestor_chain[pid] = chain

    # Step 3: Decide which nodes belong in the tree.
    # Include all GPU PIDs + any non-shell ancestor that either:
    #   - groups 2+ GPU descendants, OR
    #   - is a direct parent belonging to the same app family (e.g. ollama.exe -> ollama_llama_server.exe).
    included: set[int] = set(gpu_pids)
    for anc_pid, desc in gpu_descendants_by_ancestor.items():
        if len(desc) >= 2:
            included.add(anc_pid)

    for pid in gpu_pids:
        chain = ancestor_chain.get(pid, [])
        if chain:
            direct_parent = chain[0]
            p_meta = fetch(direct_parent)
            c_meta = fetch(pid)
            if p_meta and c_meta and _same_app_family(p_meta, c_meta):
                included.add(direct_parent)

    # Step 4: Link each included node to its closest included ancestor.
    parent_of: dict[int, int] = {}
    children_of: dict[int, list[int]] = {pid: [] for pid in included}

    for pid in included:
        # Walk up from pid until we hit an included ancestor (guard cycles & stop names).
        visited = {pid}
        cur = fetch(pid)
        linked = None
        while cur is not None and cur.ppid > 0 and cur.ppid not in visited:
            p_pid = cur.ppid
            p_meta = fetch(p_pid)
            if p_meta is None:
                break
            if (
                p_meta.create_time > 0
                and cur.create_time > 0
                and p_meta.create_time > cur.create_time + 1.0
            ):
                break
            if p_meta.name.lower() in SHELL_STOP_NAMES:
                break
            visited.add(p_pid)
            if p_pid in included:
                linked = p_pid
                break
            cur = p_meta
        if linked is not None:
            parent_of[pid] = linked
            children_of[linked].append(pid)

    # Step 5: Materialize nodes and aggregate bottom-up without double-counting.
    def make_node(pid: int) -> dict[str, Any]:
        meta = fetch(pid)
        assert meta is not None
        g = gpu_stats_by_pid.get(pid, {})
        self_ded = round(float(g.get("dedicated_mib", 0.0)), 1)
        self_shr = round(float(g.get("shared_mib", 0.0)), 1)
        self_util = round(float(g.get("gpu_util", 0.0)), 1)
        self_api = str(g.get("api_type", "WDDM"))
        engines = dict(g.get("engines", {}))
        protected = is_protected_process(pid, meta.name, current_pid)

        child_nodes = [make_node(cpid) for cpid in children_of.get(pid, [])]
        child_nodes.sort(key=lambda n: (-n["tree_dedicated_mib"], -n["tree_gpu_util"], n["name"].lower()))

        tree_ded = round(self_ded + sum(c["tree_dedicated_mib"] for c in child_nodes), 1)
        tree_shr = round(self_shr + sum(c["tree_shared_mib"] for c in child_nodes), 1)
        tree_util = round(min(100.0, self_util + sum(c["tree_gpu_util"] for c in child_nodes)), 1)

        # Strongest API badge across node & children (prefer own non-WDDM API if present)
        best_api = self_api if self_ded > 0 or not child_nodes else child_nodes[0]["api_type"]
        for c in child_nodes:
            if API_PRIORITY.get(c["api_type"], 0) > API_PRIORITY.get(best_api, 0):
                best_api = c["api_type"]

        tree_pids = [pid]
        for c in child_nodes:
            tree_pids.extend(c["tree_pids"])

        descendant_count = sum(1 + c["descendant_count"] for c in child_nodes)
        tree_has_protected = protected or any(c["tree_has_protected"] for c in child_nodes)
        color = _color_for_name(meta.name, protected)

        return {
            "pid": pid,
            "ppid": meta.ppid,
            "name": meta.name,
            "exe": meta.exe,
            "cmdline": meta.cmdline,
            "user": meta.user,
            "started": _format_start_time(meta.create_time),
            "create_time": meta.create_time,
            "ram_mib": meta.ram_mib,
            "cpu_pct": meta.cpu_pct,
            "color": color,
            "api_type": best_api,
            "engines": engines,
            "protected": protected,
            "tree_has_protected": tree_has_protected,
            "self_dedicated_mib": self_ded,
            "tree_dedicated_mib": tree_ded,
            "self_shared_mib": self_shr,
            "tree_shared_mib": tree_shr,
            "gpu_util": self_util,
            "tree_gpu_util": tree_util,
            "descendant_count": descendant_count,
            "tree_pids": tree_pids,
            "children": child_nodes,
        }

    roots = [make_node(pid) for pid in included if pid not in parent_of]
    roots.sort(key=lambda n: (-n["tree_dedicated_mib"], -n["tree_gpu_util"], n["name"].lower()))
    return roots


def _terminate_single(
    pid: int,
    force: bool,
    timeout: float,
    self_pid: int,
    process_factory: Callable[[int], Any] = psutil.Process,
) -> tuple[str, str, str]:
    """Return (status, name, reason) where status in {'closed', 'protected', 'gone', 'denied', 'error'}."""
    try:
        proc = process_factory(pid)
        name = proc.name() or f"pid_{pid}"
    except psutil.NoSuchProcess:
        return ("gone", f"pid_{pid}", "Processo già terminato")
    except psutil.AccessDenied:
        return ("denied", f"pid_{pid}", "Accesso negato (richiede privilegi Amministratore)")
    except Exception as exc:
        return ("error", f"pid_{pid}", str(exc))

    if is_protected_process(pid, name, self_pid):
        return ("protected", name, "Processo di sistema protetto")

    try:
        if force:
            proc.kill()
        else:
            proc.terminate()
        try:
            proc.wait(timeout=timeout)
        except psutil.TimeoutExpired:
            if force:
                return ("error", name, "Timeout dopo kill forzato")
            return ("error", name, "Non ha risposto entro il timeout — prova chiusura forzata")
        return ("closed", name, "")
    except psutil.NoSuchProcess:
        return ("closed", name, "")
    except psutil.AccessDenied:
        return ("denied", name, "Accesso negato (richiede privilegi Amministratore)")
    except Exception as exc:
        return ("error", name, str(exc))


def terminate_process(
    pid: int,
    force: bool = False,
    timeout: float = 2.0,
    estimated_vram_mib: float = 0.0,
    self_pid: int | None = None,
    process_factory: Callable[[int], Any] = psutil.Process,
) -> dict[str, Any]:
    """Safely terminate a single PID and return a structured result report."""
    current_pid = os.getpid() if self_pid is None else self_pid
    status, name, reason = _terminate_single(pid, force, timeout, current_pid, process_factory)
    ok = status in ("closed", "gone")
    return {
        "ok": ok,
        "mode": "single",
        "closed_pids": [pid] if status == "closed" else [],
        "already_gone_pids": [pid] if status == "gone" else [],
        "failed": [] if ok else [{"pid": pid, "name": name, "reason": reason}],
        "access_denied": status == "denied",
        "freed_estimated_mib": round(estimated_vram_mib, 1) if ok else 0.0,
        "message": (
            f"Terminato {name} (PID {pid})"
            if status == "closed"
            else (
                f"{name} (PID {pid}) era già stato chiuso"
                if status == "gone"
                else f"Impossibile chiudere {name} (PID {pid}): {reason}"
            )
        ),
    }


def terminate_tree(
    root_pid: int,
    force: bool = False,
    timeout: float = 2.5,
    estimated_vram_mib: float = 0.0,
    self_pid: int | None = None,
    process_factory: Callable[[int], Any] = psutil.Process,
) -> dict[str, Any]:
    """Terminate a process subtree bottom-up (children first, then root)."""
    current_pid = os.getpid() if self_pid is None else self_pid
    try:
        root = process_factory(root_pid)
        root_name = root.name() or f"pid_{root_pid}"
    except psutil.NoSuchProcess:
        return {
            "ok": True,
            "mode": "tree",
            "closed_pids": [],
            "already_gone_pids": [root_pid],
            "failed": [],
            "access_denied": False,
            "freed_estimated_mib": 0.0,
            "message": f"PID {root_pid} era già terminato",
        }
    except psutil.AccessDenied:
        return {
            "ok": False,
            "mode": "tree",
            "closed_pids": [],
            "already_gone_pids": [],
            "failed": [
                {
                    "pid": root_pid,
                    "name": f"pid_{root_pid}",
                    "reason": "Accesso negato (richiede privilegi Amministratore)",
                }
            ],
            "access_denied": True,
            "freed_estimated_mib": 0.0,
            "message": f"Accesso negato sul processo radice PID {root_pid}",
        }

    if is_protected_process(root_pid, root_name, current_pid):
        return {
            "ok": False,
            "mode": "tree",
            "closed_pids": [],
            "already_gone_pids": [],
            "failed": [{"pid": root_pid, "name": root_name, "reason": "Processo di sistema protetto"}],
            "access_denied": False,
            "freed_estimated_mib": 0.0,
            "message": f"{root_name} (PID {root_pid}) è un processo protetto e non può essere chiuso.",
        }

    # Collect descendants in reverse DFS order (leaves before parents, then root last).
    try:
        descendants = list(root.children(recursive=True))
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        descendants = []

    ordered_pids = [int(c.pid) for c in reversed(descendants)] + [int(root_pid)]
    # Deduplicate preserving bottom-up order.
    seen: set[int] = set()
    targets: list[int] = []
    for tpid in ordered_pids:
        if tpid not in seen:
            seen.add(tpid)
            targets.append(tpid)

    closed: list[int] = []
    gone: list[int] = []
    failed: list[dict[str, Any]] = []
    any_denied = False

    per_proc_timeout = max(0.6, min(timeout, 2.0))
    for tpid in targets:
        status, name, reason = _terminate_single(
            tpid, force, per_proc_timeout, current_pid, process_factory
        )
        if status == "closed":
            closed.append(tpid)
        elif status == "gone":
            gone.append(tpid)
        else:
            if status == "denied":
                any_denied = True
            failed.append({"pid": tpid, "name": name, "reason": reason})

    ok = len(failed) == 0
    if ok:
        msg = f"Albero di {root_name} terminato ({len(closed)} processi chiusi)"
    else:
        msg = f"Chiusura parziale per {root_name}: {len(closed)} chiusi, {len(failed)} non riusciti"

    return {
        "ok": ok,
        "mode": "tree",
        "closed_pids": closed,
        "already_gone_pids": gone,
        "failed": failed,
        "access_denied": any_denied,
        "freed_estimated_mib": round(estimated_vram_mib, 1) if closed else 0.0,
        "message": msg,
    }
