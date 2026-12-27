"""Live GPU telemetry via NVML (pynvml) and per-process WDDM counters (win32pdh)."""

from __future__ import annotations

import re
import threading
import warnings
from typing import Any

warnings.filterwarnings("ignore", category=FutureWarning)

try:
    import pynvml  # type: ignore

    _HAS_NVML = True
except Exception:
    pynvml = None
    _HAS_NVML = False

try:
    import win32pdh  # type: ignore

    _HAS_PDH = True
except Exception:
    win32pdh = None
    _HAS_PDH = False

_MEM_INSTANCE_RE = re.compile(
    r"^pid_(\d+)_luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)_phys_(\d+)", re.IGNORECASE
)
_ENG_INSTANCE_RE = re.compile(
    r"^pid_(\d+)_luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)_phys_(\d+).*?engtype_([A-Za-z0-9_]+)",
    re.IGNORECASE,
)

_MIB = 1024 * 1024


def _decode_str(val: Any) -> str:
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    return str(val)


def _normalize_engine(raw: str) -> str:
    key = raw.lower()
    if "compute" in key or "cuda" in key:
        return "Compute"
    if "video" in key:
        return "Video"
    if "copy" in key:
        return "Copy"
    if "3d" in key or "vr" in key or "graphics" in key:
        return "3D"
    return "WDDM"


def _iter_pdh_array(counter_handle: Any, fmt: int) -> list[tuple[str, float]]:
    raw = win32pdh.GetFormattedCounterArray(counter_handle, fmt)
    if isinstance(raw, dict):
        return [(str(k), float(v)) for k, v in raw.items()]
    return [(str(k), float(v)) for k, v in raw]


class _PdhGpuReader:
    """Persistent English-counter PDH reader for Windows WDDM GPU process stats."""

    def __init__(self, refresh_every: int = 12) -> None:
        self._query: Any = None
        self._h_ded: Any = None
        self._h_loc: Any = None
        self._h_com: Any = None
        self._h_shr: Any = None
        self._h_eng: Any = None
        self._ticks = 0
        self._refresh_every = max(4, refresh_every)
        self._last_eng: dict[tuple[int, str], dict[str, float]] = {}
        self.status = "init"

    def open(self) -> bool:
        self.close()
        if not _HAS_PDH:
            self.status = "unavailable"
            return False
        try:
            q = win32pdh.OpenQuery()
            h_ded = win32pdh.AddEnglishCounter(q, r"\GPU Process Memory(*)\Dedicated Usage")
            h_shr = win32pdh.AddEnglishCounter(q, r"\GPU Process Memory(*)\Shared Usage")
            h_loc = None
            h_com = None
            h_eng = None
            try:
                h_loc = win32pdh.AddEnglishCounter(q, r"\GPU Process Memory(*)\Local Usage")
            except Exception:
                h_loc = None
            try:
                h_com = win32pdh.AddEnglishCounter(q, r"\GPU Process Memory(*)\Total Committed")
            except Exception:
                h_com = None
            try:
                h_eng = win32pdh.AddEnglishCounter(q, r"\GPU Engine(*)\Utilization Percentage")
            except Exception:
                h_eng = None
            win32pdh.CollectQueryData(q)
            self._query = q
            self._h_ded = h_ded
            self._h_loc = h_loc
            self._h_com = h_com
            self._h_shr = h_shr
            self._h_eng = h_eng
            self._ticks = 0
            self.status = "ok"
            return True
        except Exception as exc:
            self.close()
            self.status = f"error: {exc}"
            return False

    def close(self) -> None:
        if self._query is not None and _HAS_PDH:
            try:
                win32pdh.CloseQuery(self._query)
            except Exception:
                pass
        self._query = None
        self._h_ded = None
        self._h_loc = None
        self._h_com = None
        self._h_shr = None
        self._h_eng = None

    def read(self) -> dict[str, Any]:
        """Return per-(pid, luid) memory & engine stats keyed by LUID."""
        if not _HAS_PDH:
            self.status = "unavailable"
            return {"status": self.status, "by_luid": {}}

        refreshed_this_tick = False
        if self._query is None or self._ticks >= self._refresh_every:
            if not self.open():
                return {"status": self.status, "by_luid": {}}
            refreshed_this_tick = True

        self._ticks += 1
        try:
            win32pdh.CollectQueryData(self._query)
        except Exception as exc:
            if not self.open():
                self.status = f"error: {exc}"
                return {"status": self.status, "by_luid": {}}
            refreshed_this_tick = True

        ded_map: dict[tuple[int, str], float] = {}
        loc_map: dict[tuple[int, str], float] = {}
        com_map: dict[tuple[int, str], float] = {}
        shr_map: dict[tuple[int, str], float] = {}
        eng_map: dict[tuple[int, str], dict[str, float]] = {}

        def _read_mem_counter(handle: Any, target: dict[tuple[int, str], float], track_err: bool = False) -> None:
            if handle is None:
                return
            try:
                for inst, val in _iter_pdh_array(handle, win32pdh.PDH_FMT_LARGE):
                    if val <= 0:
                        continue
                    m = _MEM_INSTANCE_RE.match(inst)
                    if not m:
                        continue
                    key = (int(m.group(1)), m.group(2).lower())
                    target[key] = target.get(key, 0.0) + val
            except Exception as exc:
                if track_err and "NO_DATA" not in str(exc) and "-2147481643" not in str(exc):
                    self.status = f"error: {exc}"

        _read_mem_counter(self._h_ded, ded_map, track_err=True)
        _read_mem_counter(self._h_loc, loc_map)
        _read_mem_counter(self._h_com, com_map)
        _read_mem_counter(self._h_shr, shr_map)

        if self._h_eng is not None:
            try:
                for inst, val in _iter_pdh_array(self._h_eng, win32pdh.PDH_FMT_DOUBLE):
                    if val <= 0.01:
                        continue
                    m = _ENG_INSTANCE_RE.match(inst)
                    if not m:
                        continue
                    key = (int(m.group(1)), m.group(2).lower())
                    etype = _normalize_engine(m.group(4))
                    bucket = eng_map.setdefault(key, {})
                    bucket[etype] = bucket.get(etype, 0.0) + val
            except Exception:
                pass

        if refreshed_this_tick and not eng_map and self._last_eng:
            eng_map = self._last_eng
        elif eng_map or not refreshed_this_tick:
            self._last_eng = eng_map

        by_luid: dict[str, dict[int, dict[str, Any]]] = {}
        all_keys = set(ded_map.keys()) | set(loc_map.keys()) | set(shr_map.keys()) | set(eng_map.keys())
        for pid, luid in all_keys:
            if pid <= 0:
                continue
            ded_mib = ded_map.get((pid, luid), 0.0) / _MIB
            loc_mib = loc_map.get((pid, luid), 0.0) / _MIB
            com_mib = com_map.get((pid, luid), 0.0) / _MIB
            shr_mib = shr_map.get((pid, luid), 0.0) / _MIB
            engines = eng_map.get((pid, luid), {})
            gpu_util = min(100.0, sum(engines.values()))
            luid_bucket = by_luid.setdefault(luid, {})
            luid_bucket[pid] = {
                "dedicated_mib": round(ded_mib, 1),
                "local_mib": round(loc_mib, 1),
                "committed_mib": round(com_mib, 1),
                "shared_mib": round(shr_mib, 1),
                "gpu_util": round(gpu_util, 1),
                "engines": {k: round(v, 1) for k, v in engines.items()},
            }

        self.status = "ok"
        return {"status": "ok", "by_luid": by_luid}


def sanitize_dedicated_mib(
    dedicated_mib: float,
    local_mib: float,
    committed_mib: float,
    gpu_total_mib: int,
) -> float:
    """Guard against Windows WDDM PDH Dedicated Usage overflows (e.g. dwm.exe reporting 60+ GB)."""
    ded = max(0.0, float(dedicated_mib))
    loc = max(0.0, float(local_mib))
    com = max(0.0, float(committed_mib))
    cap = float(gpu_total_mib) if gpu_total_mib > 0 else 0.0

    # If Dedicated exceeds Total Committed or physical GPU VRAM, prefer Local Usage.
    invalid_vs_committed = com > 0.0 and ded > com * 1.15
    invalid_vs_physical = cap > 0.0 and ded > cap * 1.05
    if invalid_vs_committed or invalid_vs_physical:
        if loc > 0.0:
            return min(loc, cap) if cap > 0.0 else loc
        if com > 0.0:
            return min(com, cap) if cap > 0.0 else com
        return cap if cap > 0.0 else ded
    return ded


def classify_api_type(
    pid: int,
    engines: dict[str, float],
    compute_pids: set[int],
    graphics_pids: set[int],
) -> str:
    """Classify process GPU API accurately on Windows WDDM drivers."""
    # On WDDM drivers (e.g. 616.x), NVML mirrors graphics PIDs into ComputeRunningProcesses,
    # so only treat a PID as CUDA when it is exclusively a compute process.
    if pid in compute_pids and pid not in graphics_pids:
        return "CUDA"
    if engines:
        top_engine = max(engines.items(), key=lambda kv: kv[1])[0]
        if top_engine == "Compute":
            return "Compute"
        if top_engine == "Video":
            return "Video"
        if top_engine == "3D":
            return "3D"
        if top_engine == "Copy":
            return "Copy"
    if pid in graphics_pids:
        return "3D"
    return "WDDM"


class GpuMonitor:
    """Combines NVML global stats with Windows PDH per-process VRAM stats."""

    def __init__(self, gpu_index: int = 0) -> None:
        self._gpu_index = gpu_index
        self._lock = threading.Lock()
        self._nvml_ready = False
        self._handle: Any = None
        self._gpu_count = 0
        self._gpu_name: str = "GPU non rilevata"
        self._driver_version: str = "N/D"
        self._power_limit_w: float = 0.0
        self._pdh = _PdhGpuReader()
        self._selected_luid: str | None = None
        self._init_nvml()

    def _init_nvml(self) -> bool:
        if not _HAS_NVML:
            self._nvml_ready = False
            return False
        try:
            pynvml.nvmlInit()
            self._gpu_count = int(pynvml.nvmlDeviceGetCount())
            if self._gpu_count <= 0:
                self._nvml_ready = False
                return False
            idx = min(self._gpu_index, self._gpu_count - 1)
            self._handle = pynvml.nvmlDeviceGetHandleByIndex(idx)
            self._nvml_ready = True
            try:
                self._gpu_name = _decode_str(pynvml.nvmlDeviceGetName(self._handle))
            except Exception:
                self._gpu_name = "NVIDIA GPU"
            try:
                self._driver_version = _decode_str(pynvml.nvmlSystemGetDriverVersion())
            except Exception:
                self._driver_version = "N/D"
            try:
                lim_mw = pynvml.nvmlDeviceGetPowerManagementLimit(self._handle)
                self._power_limit_w = round(float(lim_mw) / 1000.0, 0)
            except Exception:
                self._power_limit_w = 0.0
            return True
        except Exception:
            self._nvml_ready = False
            self._handle = None
            return False

    def close(self) -> None:
        with self._lock:
            self._pdh.close()
            if self._nvml_ready and _HAS_NVML:
                try:
                    pynvml.nvmlShutdown()
                except Exception:
                    pass
            self._nvml_ready = False
            self._handle = None

    def _read_nvml_processes(self) -> tuple[dict[int, float], set[int], set[int]]:
        """Return (mem_mib_by_pid, compute_pids, graphics_pids)."""
        mem_by_pid: dict[int, float] = {}
        compute_pids: set[int] = set()
        graphics_pids: set[int] = set()
        if not self._handle:
            return mem_by_pid, compute_pids, graphics_pids

        for fn_name, target_set in (
            ("nvmlDeviceGetComputeRunningProcesses", compute_pids),
            ("nvmlDeviceGetGraphicsRunningProcesses", graphics_pids),
        ):
            fn = getattr(pynvml, fn_name, None)
            if fn is None:
                continue
            try:
                procs = fn(self._handle)
                for p in procs:
                    pid = int(p.pid)
                    if pid <= 0:
                        continue
                    target_set.add(pid)
                    used = getattr(p, "usedGpuMemory", None)
                    if used is not None and isinstance(used, (int, float)) and used > 0 and used < (1 << 60):
                        mib = round(float(used) / _MIB, 1)
                        mem_by_pid[pid] = max(mem_by_pid.get(pid, 0.0), mib)
            except Exception:
                pass
        return mem_by_pid, compute_pids, graphics_pids

    def _pick_luid(
        self,
        by_luid: dict[str, dict[int, dict[str, Any]]],
        nvml_pids: set[int],
        nvml_used_mib: int,
    ) -> str | None:
        if not by_luid:
            return None
        if len(by_luid) == 1:
            return next(iter(by_luid.keys()))

        best_luid = None
        best_score: tuple[int, float] = (-1, float("-inf"))
        for luid, pid_map in by_luid.items():
            overlap = len(nvml_pids.intersection(pid_map.keys()))
            total_ded = sum(item["dedicated_mib"] for item in pid_map.values())
            diff = abs(total_ded - nvml_used_mib)
            # Prefer NVML PID overlap, then closeness to NVML reported VRAM usage.
            score = (overlap, -diff)
            if score > best_score:
                best_score = score
                best_luid = luid
        return best_luid

    def _select_api_type(
        self,
        pid: int,
        engines: dict[str, float],
        compute_pids: set[int],
        graphics_pids: set[int],
    ) -> str:
        return classify_api_type(pid, engines, compute_pids, graphics_pids)

    def sample(self, include_processes: bool = True) -> tuple[dict[str, Any], dict[int, dict[str, Any]]]:
        """Collect one snapshot returning (gpu_info, per_pid_gpu_stats).

        Pass include_processes=False for ultra-lightweight (~0.5ms) tray/background polling.
        """
        with self._lock:
            if not self._nvml_ready:
                self._init_nvml()

            gpu_info: dict[str, Any] = {
                "name": self._gpu_name if self._nvml_ready else "GPU non rilevata",
                "driver": self._driver_version if self._nvml_ready else "N/D",
                "total_mib": 0,
                "used_mib": 0,
                "free_mib": 0,
                "pct": 0.0,
                "gpu_util": 0,
                "mem_util": 0,
                "temp_c": 0,
                "fan_pct": None,
                "power_w": 0.0,
                "power_limit_w": self._power_limit_w if self._nvml_ready else 0.0,
                "pstate": "N/D",
                "clock_graphics_mhz": None,
                "clock_mem_mhz": None,
                "nvml_status": "ok" if self._nvml_ready else "unavailable",
                "pdh_status": self._pdh.status,
                "selected_luid": self._selected_luid,
            }

            nvml_mem: dict[int, float] = {}
            compute_pids: set[int] = set()
            graphics_pids: set[int] = set()

            if self._nvml_ready and self._handle is not None:
                try:
                    mem = pynvml.nvmlDeviceGetMemoryInfo(self._handle)
                    total_mib = int(round(mem.total / _MIB))
                    used_mib = int(round(mem.used / _MIB))
                    free_mib = int(round(mem.free / _MIB))
                    pct = round((used_mib / total_mib) * 100.0, 1) if total_mib > 0 else 0.0
                    gpu_info.update(
                        {
                            "total_mib": total_mib,
                            "used_mib": used_mib,
                            "free_mib": free_mib,
                            "pct": pct,
                        }
                    )

                    try:
                        util = pynvml.nvmlDeviceGetUtilizationRates(self._handle)
                        gpu_info["gpu_util"] = int(util.gpu)
                        gpu_info["mem_util"] = int(util.memory)
                    except Exception:
                        pass

                    try:
                        gpu_info["temp_c"] = int(
                            pynvml.nvmlDeviceGetTemperature(
                                self._handle, pynvml.NVML_TEMPERATURE_GPU
                            )
                        )
                    except Exception:
                        pass

                    try:
                        pwr_mw = pynvml.nvmlDeviceGetPowerUsage(self._handle)
                        gpu_info["power_w"] = round(float(pwr_mw) / 1000.0, 1)
                    except Exception:
                        pass

                    if include_processes:
                        try:
                            gpu_info["fan_pct"] = int(pynvml.nvmlDeviceGetFanSpeed(self._handle))
                        except Exception:
                            gpu_info["fan_pct"] = None

                        try:
                            ps = pynvml.nvmlDeviceGetPerformanceState(self._handle)
                            gpu_info["pstate"] = f"P{int(ps)}"
                        except Exception:
                            pass

                        try:
                            gpu_info["clock_graphics_mhz"] = int(
                                pynvml.nvmlDeviceGetClockInfo(
                                    self._handle, pynvml.NVML_CLOCK_GRAPHICS
                                )
                            )
                            gpu_info["clock_mem_mhz"] = int(
                                pynvml.nvmlDeviceGetClockInfo(self._handle, pynvml.NVML_CLOCK_MEM)
                            )
                        except Exception:
                            pass

                        nvml_mem, compute_pids, graphics_pids = self._read_nvml_processes()
                except Exception as exc:
                    gpu_info["nvml_status"] = f"error: {exc}"
                    self._nvml_ready = False
                    self._handle = None

            if not include_processes:
                return gpu_info, {}

            pdh_data = self._pdh.read()
            gpu_info["pdh_status"] = pdh_data["status"]
            by_luid: dict[str, dict[int, dict[str, Any]]] = pdh_data["by_luid"]
            nvml_pids = compute_pids | graphics_pids

            chosen_luid = self._pick_luid(by_luid, nvml_pids, gpu_info["used_mib"])
            self._selected_luid = chosen_luid
            gpu_info["selected_luid"] = chosen_luid

            pdh_pids = by_luid.get(chosen_luid, {}) if chosen_luid else {}
            per_pid: dict[int, dict[str, Any]] = {}

            for pid in set(pdh_pids.keys()) | set(nvml_mem.keys()) | nvml_pids:
                if pid <= 0:
                    continue
                p_pdh = pdh_pids.get(pid, {})
                ded_mib = sanitize_dedicated_mib(
                    dedicated_mib=float(p_pdh.get("dedicated_mib", 0.0)),
                    local_mib=float(p_pdh.get("local_mib", 0.0)),
                    committed_mib=float(p_pdh.get("committed_mib", 0.0)),
                    gpu_total_mib=int(gpu_info["total_mib"]),
                )
                if ded_mib <= 0.0 and pid in nvml_mem:
                    ded_mib = float(nvml_mem[pid])
                shr_mib = float(p_pdh.get("shared_mib", 0.0))
                engines = dict(p_pdh.get("engines", {}))
                gpu_util = float(p_pdh.get("gpu_util", 0.0))

                # Filter pure noise entries that hold no memory and no active engine
                if ded_mib < 0.5 and shr_mib < 0.5 and gpu_util < 0.2 and pid not in nvml_pids:
                    continue

                per_pid[pid] = {
                    "dedicated_mib": round(ded_mib, 1),
                    "shared_mib": round(shr_mib, 1),
                    "gpu_util": round(gpu_util, 1),
                    "engines": engines,
                    "api_type": self._select_api_type(pid, engines, compute_pids, graphics_pids),
                }

            return gpu_info, per_pid
