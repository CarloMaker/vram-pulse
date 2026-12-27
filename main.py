"""VRAM Pulse desktop application entry point."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

import webview

from backend.api import AppController, JsApi


def _resource_root() -> Path:
    """Resolve asset root both from source and inside a PyInstaller frozen bundle."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent


def _set_app_user_model_id(app_id: str) -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def _apply_windows_dark_titlebar(title: str) -> None:
    """Blend Windows 10/11 native titlebar into the Cyber-HUD obsidian theme."""
    try:
        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        # DWMWA_CAPTION_COLOR = 35 (COLORREF = 0x00BBGGRR for #060B16)
        caption = ctypes.c_int(0x00160B06)
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except Exception:
        pass


def _should_start_minimized(argv: list[str]) -> bool:
    return any(a.lower() in ("-minimized", "--minimized", "/minimized", "--tray", "-tray") for a in argv)


def main() -> int:
    _set_app_user_model_id("CarloMaker.VRAMPulse")
    res_root = _resource_root()
    ui_index = res_root / "ui" / "index.html"
    icon_path = res_root / "assets" / "vram-pulse.ico"

    if not ui_index.exists():
        msg = f"UI mancante: {ui_index}"
        if sys.stderr is not None:
            print(msg, file=sys.stderr)
        return 1

    start_minimized = _should_start_minimized(sys.argv[1:])
    title = "VRAM Pulse — System Telemetry HUD"
    controller = AppController()
    controller.set_window_visible(not start_minimized, notify_ui=False)
    api = JsApi(controller)

    window = webview.create_window(
        title=title,
        url=ui_index.as_uri(),
        js_api=api,
        width=1360,
        height=860,
        min_size=(980, 660),
        hidden=start_minimized,
        background_color="#050811",
        text_select=False,
    )
    controller.window = window

    def on_closing() -> bool:
        if controller.quitting:
            return True
        if bool(controller.config.get().get("minimize_to_tray", True)):
            controller.set_window_visible(False)
            try:
                window.hide()
            except Exception:
                pass
            return False
        controller.stop()
        return True

    def on_shown() -> None:
        _apply_windows_dark_titlebar(title)

    def on_minimized() -> None:
        controller.set_window_visible(False)

    def on_restored() -> None:
        _apply_windows_dark_titlebar(title)
        controller.set_window_visible(True)

    window.events.closing += on_closing
    window.events.shown += on_shown
    window.events.minimized += on_minimized
    window.events.restored += on_restored

    controller.start()
    try:
        start_kwargs: dict[str, object] = {"debug": False}
        if icon_path.exists():
            start_kwargs["icon"] = str(icon_path)
        webview.start(**start_kwargs)
    finally:
        controller.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
