"""Dynamic multi-metric Windows system tray icons and threshold alert controller."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable

try:
    from PIL import Image, ImageDraw, ImageFont

    _HAS_PIL = True
except Exception:
    Image = None
    ImageDraw = None
    ImageFont = None
    _HAS_PIL = False

try:
    import pystray

    _HAS_PYSTRAY = True
except Exception:
    pystray = None
    _HAS_PYSTRAY = False

from backend.config import ALLOWED_THRESHOLDS, DEFAULT_TRAY_METRICS

_EXTRA_METRIC_KEYS = ("cpu_temp", "cpu_usage", "mem_usage")
_FONT_CACHE: dict[int, Any] = {}
_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\seguisb.ttf",
)


class AlertTracker:
    """Threshold alert logic with hysteresis and cooldown to prevent notification spam."""

    def __init__(self) -> None:
        self._armed = True
        self._last_alert_ts = 0.0

    def check(
        self,
        pct: float,
        threshold_pct: int,
        hysteresis_pct: int = 5,
        cooldown_sec: int = 60,
        enabled: bool = True,
        now: float | None = None,
    ) -> bool:
        """Return True when a new threshold notification should be emitted."""
        if not enabled:
            return False

        ts = time.time() if now is None else float(now)
        reset_level = max(0.0, float(threshold_pct) - float(hysteresis_pct))

        if pct < reset_level:
            self._armed = True
            return False

        if pct >= float(threshold_pct) and self._armed:
            if (ts - self._last_alert_ts) >= float(cooldown_sec):
                self._armed = False
                self._last_alert_ts = ts
                return True
        return False

    def reset(self) -> None:
        self._armed = True
        self._last_alert_ts = 0.0


def _load_bold_font(size: int) -> Any:
    if not _HAS_PIL:
        return None
    cached = _FONT_CACHE.get(size)
    if cached is not None:
        return cached
    font = None
    for path in _FONT_CANDIDATES:
        try:
            font = ImageFont.truetype(path, size=size)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[size] = font
    return font


def _color_for_pct(pct: float, threshold: int) -> tuple[int, int, int, int]:
    if pct >= threshold:
        return (255, 61, 113, 255)  # Crimson/Magenta neon
    if pct >= max(65, threshold - 15):
        return (255, 184, 0, 255)  # Amber
    return (0, 240, 255, 255)  # Cyber cyan


def _color_for_cpu_temp(temp_c: float | None) -> tuple[int, int, int, int]:
    if temp_c is None:
        return (148, 163, 184, 255)
    if temp_c >= 85.0:
        return (255, 61, 113, 255)
    if temp_c >= 65.0:
        return (255, 184, 0, 255)
    return (0, 255, 156, 255)


def _color_for_cpu_usage(pct: float) -> tuple[int, int, int, int]:
    if pct >= 85.0:
        return (255, 61, 113, 255)
    if pct >= 65.0:
        return (255, 184, 0, 255)
    return (56, 189, 248, 255)


def _color_for_mem_usage(pct: float) -> tuple[int, int, int, int]:
    if pct >= 90.0:
        return (255, 61, 113, 255)
    if pct >= 75.0:
        return (255, 184, 0, 255)
    return (192, 132, 252, 255)


def render_tray_icon(pct: float, threshold: int = 90, size: int = 64) -> Any:
    """Render a crisp circular VRAM gauge icon for the Windows notification area."""
    if not _HAS_PIL:
        return None
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = 3
    draw.ellipse(
        (pad, pad, size - pad, size - pad),
        fill=(6, 11, 22, 255),
        outline=(28, 48, 72, 255),
        width=2,
    )

    ring_pad = 9
    bbox = (ring_pad, ring_pad, size - ring_pad, size - ring_pad)
    draw.arc(bbox, start=0, end=360, fill=(30, 50, 74, 255), width=8)

    clamped = max(0.0, min(100.0, float(pct)))
    sweep = int(round((clamped / 100.0) * 360))
    accent = _color_for_pct(clamped, threshold)
    if sweep > 0:
        draw.arc(bbox, start=-90, end=-90 + sweep, fill=accent, width=8)

    dot_r = 7
    cx = cy = size // 2
    draw.ellipse((cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r), fill=accent)
    return img


def render_metric_icon(
    text: str,
    accent: tuple[int, int, int, int],
    fill_pct: float | None = None,
    size: int = 64,
) -> Any:
    """Render a high-contrast numeric tray badge designed to stay sharp at 16x16."""
    if not _HAS_PIL:
        return None
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    border = (accent[0], accent[1], accent[2], 175)
    draw.rounded_rectangle((1, 1, size - 2, size - 2), radius=10, fill=(6, 11, 22, 255), outline=border, width=2)

    # Top accent bar identifies metric category and thermal/load band at a glance
    draw.rounded_rectangle((6, 5, size - 7, 13), radius=3, fill=accent)

    # Bottom mini load bar (optional)
    if fill_pct is not None:
        clamped = max(0.0, min(100.0, float(fill_pct)))
        bar_left, bar_right = 6, size - 7
        bar_top, bar_bot = size - 11, size - 5
        draw.rounded_rectangle((bar_left, bar_top, bar_right, bar_bot), radius=2, fill=(30, 41, 59, 255))
        fill_w = int(round((bar_right - bar_left) * (clamped / 100.0)))
        if fill_w > 0:
            draw.rounded_rectangle(
                (bar_left, bar_top, bar_left + fill_w, bar_bot), radius=2, fill=accent
            )

    # Auto-fit bold text cleanly in the central zone
    display = str(text or "--")
    max_w = size - 10
    max_h = size - 28
    chosen_font = _load_bold_font(22)
    for fsize in (38, 34, 30, 26, 22, 18):
        font = _load_bold_font(fsize)
        bbox = draw.textbbox((0, 0), display, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= max_w and th <= max_h:
            chosen_font = font
            break

    bbox = draw.textbbox((0, 0), display, font=chosen_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (size - tw) / 2.0 - bbox[0]
    # Vertical center inside the gap between top strip (13) and bottom bar (size-11)
    top_edge = 14
    bot_edge = (size - 12) if fill_pct is not None else (size - 4)
    ty = top_edge + ((bot_edge - top_edge) - th) / 2.0 - bbox[1]
    draw.text((tx, ty), display, font=chosen_font, fill=(248, 250, 252, 255))
    return img


def format_vram_badge_text(used_mib: float, pct: float, unit: str = "pct") -> str:
    if unit == "gb":
        used_gb = max(0.0, float(used_mib) / 1024.0)
        if used_gb >= 10.0:
            return f"{used_gb:.0f}G"
        return f"{used_gb:.1f}"
    return f"{int(round(max(0.0, min(100.0, float(pct)))))}"


def format_tray_tooltip(
    gpu_info: dict[str, Any],
    sys_info: dict[str, Any] | None = None,
    tray_metrics: dict[str, bool] | None = None,
) -> str:
    """Build a concise multiline Windows tooltip strictly within 127 characters."""
    tm = tray_metrics or DEFAULT_TRAY_METRICS
    pct = float(gpu_info.get("pct", 0.0))
    used_gb = float(gpu_info.get("used_mib", 0)) / 1024.0
    total_gb = float(gpu_info.get("total_mib", 0)) / 1024.0
    lines = [f"VRAM {used_gb:.1f}/{total_gb:.1f}G ({pct:.0f}%)"]

    if sys_info:
        cpu_pct = float(sys_info.get("cpu_pct", 0.0))
        cpu_temp = sys_info.get("cpu_temp_c")
        ram_pct = float(sys_info.get("ram_pct", 0.0))
        ram_used = float(sys_info.get("ram_used_mib", 0.0)) / 1024.0
        ram_tot = float(sys_info.get("ram_total_mib", 0.0)) / 1024.0

        show_cpu_line = tm.get("cpu_usage") or tm.get("cpu_temp") or True
        if show_cpu_line:
            temp_part = f" · {cpu_temp:.0f}°C" if cpu_temp is not None else ""
            lines.append(f"CPU {cpu_pct:.0f}%{temp_part}")
        if tm.get("mem_usage") or ram_tot > 0:
            lines.append(f"RAM {ram_used:.1f}/{ram_tot:.1f}G ({ram_pct:.0f}%)")

    return "\n".join(lines)[:127]


def _metric_visual_spec(
    key: str,
    gpu_info: dict[str, Any],
    sys_info: dict[str, Any],
    threshold: int,
    vram_unit: str,
) -> tuple[str, tuple[int, int, int, int], float | None, str, tuple[Any, ...]]:
    """Return (text, accent, fill_pct, tooltip, cache_key)."""
    if key == "vram":
        pct = float(gpu_info.get("pct", 0.0))
        used_mib = float(gpu_info.get("used_mib", 0.0))
        used_gb = used_mib / 1024.0
        total_gb = float(gpu_info.get("total_mib", 0.0)) / 1024.0
        text = format_vram_badge_text(used_mib, pct, vram_unit)
        accent = _color_for_pct(pct, threshold)
        band = 2 if pct >= threshold else (1 if pct >= max(65, threshold - 15) else 0)
        tip = f"VRAM occupata: {used_gb:.2f} / {total_gb:.2f} GB ({pct:.0f}%)"
        return (text, accent, pct, tip, ("vram", text, band, int(pct // 4)))

    if key == "cpu_temp":
        temp = sys_info.get("cpu_temp_c")
        if temp is None:
            tip = "Temp CPU: sensore non disponibile (avvia OpenHardwareMonitor / LibreHardwareMonitor)"
            return ("--", _color_for_cpu_temp(None), None, tip, ("cpu_temp", "--", -1))
        t_val = float(temp)
        text = f"{int(round(t_val))}°"
        accent = _color_for_cpu_temp(t_val)
        band = 2 if t_val >= 85.0 else (1 if t_val >= 65.0 else 0)
        fill = max(0.0, min(100.0, ((t_val - 30.0) / 70.0) * 100.0))
        src = sys_info.get("cpu_temp_source") or "WMI"
        tip = f"Temp CPU: {t_val:.1f} °C ({src})"
        return (text, accent, fill, tip, ("cpu_temp", text, band))

    if key == "cpu_usage":
        pct = float(sys_info.get("cpu_pct", 0.0))
        ghz = float(sys_info.get("cpu_clock_mhz", 0.0)) / 1000.0
        text = f"{int(round(max(0.0, min(99.0 if pct < 99.5 else 100.0, pct))))}"
        accent = _color_for_cpu_usage(pct)
        band = 2 if pct >= 85.0 else (1 if pct >= 65.0 else 0)
        tip = f"CPU Usage: {pct:.1f}% · {ghz:.2f} GHz" if ghz > 0 else f"CPU Usage: {pct:.1f}%"
        return (text, accent, pct, tip, ("cpu_usage", text, band, int(pct // 5)))

    # mem_usage
    pct = float(sys_info.get("ram_pct", 0.0))
    used_gb = float(sys_info.get("ram_used_mib", 0.0)) / 1024.0
    total_gb = float(sys_info.get("ram_total_mib", 0.0)) / 1024.0
    text = f"{int(round(max(0.0, min(100.0, pct))))}"
    accent = _color_for_mem_usage(pct)
    band = 2 if pct >= 90.0 else (1 if pct >= 75.0 else 0)
    tip = f"MEM Usage: {used_gb:.1f} / {total_gb:.1f} GB ({pct:.0f}%)"
    return (text, accent, pct, tip, ("mem_usage", text, band, int(pct // 5)))


class TrayManager:
    """Manages primary VRAM Pulse icon plus optional toggleable numeric metric icons."""

    def __init__(
        self,
        on_open: Callable[[], None],
        on_export_json: Callable[[], None],
        on_set_threshold: Callable[[int], None],
        on_toggle_alerts: Callable[[], None],
        on_toggle_metric: Callable[[str], None],
        on_set_vram_unit: Callable[[str], None],
        on_quit: Callable[[], None],
        get_config: Callable[[], dict[str, Any]],
    ) -> None:
        self._on_open = on_open
        self._on_export_json = on_export_json
        self._on_set_threshold = on_set_threshold
        self._on_toggle_alerts = on_toggle_alerts
        self._on_toggle_metric = on_toggle_metric
        self._on_set_vram_unit = on_set_vram_unit
        self._on_quit = on_quit
        self._get_config = get_config

        self._lock = threading.Lock()
        self._icon: Any = None
        self._extra_icons: dict[str, Any] = {}
        self._visual_keys: dict[str, tuple[Any, ...]] = {}
        self._last_gpu: dict[str, Any] = {}
        self._last_sys: dict[str, Any] = {}
        self._stopped = False

    def _build_menu(self) -> Any:
        def make_threshold_action(val: int) -> Callable[[Any, Any], None]:
            return lambda icon, item: self._on_set_threshold(val)

        def make_threshold_checked(val: int) -> Callable[[Any], bool]:
            return lambda item: int(self._get_config().get("alert_threshold_pct", 90)) == val

        def make_metric_action(key: str) -> Callable[[Any, Any], None]:
            return lambda icon, item: self._on_toggle_metric(key)

        def make_metric_checked(key: str) -> Callable[[Any], bool]:
            return lambda item: bool(
                (self._get_config().get("tray_metrics") or DEFAULT_TRAY_METRICS).get(key, False)
            )

        def make_unit_action(unit: str) -> Callable[[Any, Any], None]:
            return lambda icon, item: self._on_set_vram_unit(unit)

        def make_unit_checked(unit: str) -> Callable[[Any], bool]:
            return lambda item: str(self._get_config().get("vram_tray_unit", "pct")) == unit

        threshold_items = [
            pystray.MenuItem(
                f"{t}%",
                make_threshold_action(t),
                checked=make_threshold_checked(t),
                radio=True,
            )
            for t in ALLOWED_THRESHOLDS
        ]

        tray_metric_items = [
            pystray.MenuItem("VRAM occupata", make_metric_action("vram"), checked=make_metric_checked("vram")),
            pystray.MenuItem("Temp CPU (°C)", make_metric_action("cpu_temp"), checked=make_metric_checked("cpu_temp")),
            pystray.MenuItem("CPU Usage (%)", make_metric_action("cpu_usage"), checked=make_metric_checked("cpu_usage")),
            pystray.MenuItem("MEM Usage (%)", make_metric_action("mem_usage"), checked=make_metric_checked("mem_usage")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Badge VRAM: %", make_unit_action("pct"), checked=make_unit_checked("pct"), radio=True),
            pystray.MenuItem("Badge VRAM: GB", make_unit_action("gb"), checked=make_unit_checked("gb"), radio=True),
        ]

        return pystray.Menu(
            pystray.MenuItem("Apri Dashboard", lambda icon, item: self._on_open(), default=True),
            pystray.MenuItem("Esporta Snapshot JSON", lambda icon, item: self._on_export_json()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Metriche nella Tray", pystray.Menu(*tray_metric_items)),
            pystray.MenuItem("Soglia Alert", pystray.Menu(*threshold_items)),
            pystray.MenuItem(
                "Notifiche attive",
                lambda icon, item: self._on_toggle_alerts(),
                checked=lambda item: bool(self._get_config().get("alerts_enabled", True)),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Esci", lambda icon, item: self._on_quit()),
        )

    def _launch_icon(self, icon: Any, name: str) -> None:
        try:
            icon.run_detached()
        except Exception:
            threading.Thread(target=icon.run, name=f"tray-{name}", daemon=True).start()

    def start(self) -> bool:
        if not (_HAS_PYSTRAY and _HAS_PIL):
            return False
        cfg = self._get_config()
        threshold = int(cfg.get("alert_threshold_pct", 90))
        img = render_tray_icon(0.0, threshold)
        icon = pystray.Icon("vram-pulse", img, "VRAM Pulse — Avvio...", menu=self._build_menu())
        with self._lock:
            self._stopped = False
            self._icon = icon
        self._launch_icon(icon, "main")
        self.reconcile_async()
        return True

    def reconcile_async(self) -> None:
        """Reconcile extra tray icons on a background thread (safe from pystray callbacks)."""
        threading.Thread(target=self._reconcile_extra_icons, name="tray-sync", daemon=True).start()

    def _reconcile_extra_icons(self) -> None:
        if not (_HAS_PYSTRAY and _HAS_PIL):
            return
        cfg = self._get_config()
        metrics = cfg.get("tray_metrics") or DEFAULT_TRAY_METRICS
        threshold = int(cfg.get("alert_threshold_pct", 90))
        vram_unit = str(cfg.get("vram_tray_unit", "pct"))

        to_start: list[tuple[str, Any]] = []
        to_stop: list[Any] = []

        with self._lock:
            if self._stopped or self._icon is None:
                return
            gpu_info = dict(self._last_gpu)
            sys_info = dict(self._last_sys)

            for key in _EXTRA_METRIC_KEYS:
                want = bool(metrics.get(key, False))
                existing = self._extra_icons.get(key)
                if want and existing is None:
                    text, accent, fill, tip, vkey = _metric_visual_spec(
                        key, gpu_info, sys_info, threshold, vram_unit
                    )
                    img = render_metric_icon(text, accent, fill)
                    extra = pystray.Icon(
                        f"vram-pulse-{key}", img, tip[:127], menu=self._build_menu()
                    )
                    self._extra_icons[key] = extra
                    self._visual_keys[key] = vkey
                    to_start.append((key, extra))
                elif not want and existing is not None:
                    self._extra_icons.pop(key, None)
                    self._visual_keys.pop(key, None)
                    to_stop.append(existing)

        for key, extra in to_start:
            self._launch_icon(extra, key)
        for extra in to_stop:
            try:
                extra.stop()
            except Exception:
                pass

    def update(
        self,
        gpu_info: dict[str, Any],
        sys_info: dict[str, Any] | None = None,
        threshold: int = 90,
        tray_metrics: dict[str, bool] | None = None,
        vram_unit: str = "pct",
    ) -> None:
        tm = tray_metrics or DEFAULT_TRAY_METRICS
        s_info = sys_info or {}

        with self._lock:
            if self._stopped:
                return
            self._last_gpu = dict(gpu_info)
            self._last_sys = dict(s_info)
            main_icon = self._icon
            extras = dict(self._extra_icons)

        if main_icon is None:
            return

        # Keep main icon always alive: numeric VRAM badge when enabled, compact ring otherwise.
        try:
            main_icon.title = format_tray_tooltip(gpu_info, s_info, tm)
        except Exception:
            pass

        if tm.get("vram", True):
            text, accent, fill, _, vkey = _metric_visual_spec(
                "vram", gpu_info, s_info, threshold, vram_unit
            )
            with self._lock:
                changed = self._visual_keys.get("main") != vkey
                if changed:
                    self._visual_keys["main"] = vkey
            if changed:
                try:
                    main_icon.icon = render_metric_icon(text, accent, fill)
                except Exception:
                    pass
        else:
            pct = float(gpu_info.get("pct", 0.0))
            band = 2 if pct >= threshold else (1 if pct >= max(65, threshold - 15) else 0)
            vkey = ("ring", int(pct // 2), band)
            with self._lock:
                changed = self._visual_keys.get("main") != vkey
                if changed:
                    self._visual_keys["main"] = vkey
            if changed:
                try:
                    main_icon.icon = render_tray_icon(pct, threshold)
                except Exception:
                    pass

        for key, icon in extras.items():
            text, accent, fill, tip, vkey = _metric_visual_spec(
                key, gpu_info, s_info, threshold, vram_unit
            )
            try:
                icon.title = tip[:127]
            except Exception:
                pass
            with self._lock:
                changed = self._visual_keys.get(key) != vkey
                if changed:
                    self._visual_keys[key] = vkey
            if changed:
                try:
                    icon.icon = render_metric_icon(text, accent, fill)
                except Exception:
                    pass

        # Ensure extra icons match config if toggled externally
        want_set = {k for k in _EXTRA_METRIC_KEYS if tm.get(k, False)}
        if want_set != set(extras.keys()):
            self.reconcile_async()

    def notify(self, title: str, message: str) -> None:
        with self._lock:
            icon = self._icon
        if icon is None:
            return
        try:
            icon.notify(message, title)
        except Exception:
            pass

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            main_icon = self._icon
            self._icon = None
            extras = list(self._extra_icons.values())
            self._extra_icons.clear()
            self._visual_keys.clear()
        for extra in extras:
            try:
                extra.stop()
            except Exception:
                pass
        if main_icon is not None:
            try:
                main_icon.stop()
            except Exception:
                pass
