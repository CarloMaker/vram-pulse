"""Windows Startup programs enumeration and Task-Manager-compatible toggling."""

from __future__ import annotations

import os
import re
import struct
import time
from pathlib import Path
from typing import Any

try:
    import winreg
except Exception:
    winreg = None  # type: ignore

_UNIX_TO_FILETIME_EPOCH_DIFF = 11644473600
_QUOTED_EXE_RE = re.compile(r'^\s*"([^"]+)"')
_UNQUOTED_EXE_RE = re.compile(
    r"^\s*(.+?\.(?:exe|bat|cmd|vbs|ps1|msc|lnk))(?:\s|$)", re.IGNORECASE
)

_REG_SOURCES = (
    (
        "hkcu_run",
        "HKCU",
        "user",
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
    ),
    (
        "hklm_run",
        "HKLM",
        "machine",
        "HKLM",
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
    ),
    (
        "hklm32_run",
        "HKLM",
        "machine",
        "HKLM32",
        r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32",
    ),
)

_IGNORE_FOLDER_FILES = frozenset({"desktop.ini", "thumbs.db"})


def decode_startup_approved(raw: bytes | None) -> tuple[bool, str | None]:
    """Decode Windows StartupApproved REG_BINARY into (is_enabled, disabled_at_iso)."""
    if not raw or len(raw) < 1:
        return (True, None)
    flag = raw[0]
    # Windows Task Manager treats even bytes (0x02, 0x06) as Enabled and odd (0x01, 0x03) as Disabled.
    enabled = (flag % 2) == 0
    disabled_at: str | None = None
    if not enabled and len(raw) >= 12:
        try:
            ft = struct.unpack("<Q", raw[4:12])[0]
            if ft > 0:
                unix_ts = (ft / 10_000_000.0) - _UNIX_TO_FILETIME_EPOCH_DIFF
                if 946684800 < unix_ts < 4102444800:  # 2000..2100 sanity range
                    disabled_at = time.strftime("%Y-%m-%d %H:%M", time.localtime(unix_ts))
        except Exception:
            disabled_at = None
    return (enabled, disabled_at)


def encode_startup_approved(enabled: bool, now: float | None = None) -> bytes:
    """Encode Enabled/Disabled state into standard 12-byte Windows StartupApproved REG_BINARY."""
    if enabled:
        return b"\x02" + (b"\x00" * 11)
    ts = time.time() if now is None else float(now)
    ft = int(max(0.0, ts + _UNIX_TO_FILETIME_EPOCH_DIFF) * 10_000_000)
    return b"\x03\x00\x00\x00" + struct.pack("<Q", ft)


def extract_executable_path(command: str) -> str | None:
    """Best-effort executable extraction from a Run command line."""
    if not command:
        return None
    expanded = os.path.expandvars(command.strip())
    m = _QUOTED_EXE_RE.match(expanded)
    if m:
        return m.group(1)
    m2 = _UNQUOTED_EXE_RE.match(expanded)
    if m2:
        return m2.group(1)
    return None


def _hive_handle(hive_name: str) -> Any:
    if winreg is None:
        return None
    return winreg.HKEY_CURRENT_USER if hive_name == "HKCU" else winreg.HKEY_LOCAL_MACHINE


def _folder_sources() -> list[tuple[str, str, str, Path, str, str]]:
    sources: list[tuple[str, str, str, Path, str, str]] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        sources.append(
            (
                "user_folder",
                "Cartella Utente",
                "user",
                Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup",
                "HKCU",
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder",
            )
        )
    progdata = os.environ.get("PROGRAMDATA")
    if progdata:
        sources.append(
            (
                "common_folder",
                "Cartella Sistema",
                "machine",
                Path(progdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "StartUp",
                "HKLM",
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder",
            )
        )
    return sources


def _read_approved_map(hive_name: str, subkey: str) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    hive = _hive_handle(hive_name)
    if hive is None:
        return out
    try:
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
            _, val_count, _ = winreg.QueryInfoKey(key)
            for idx in range(val_count):
                name, val, reg_type = winreg.EnumValue(key, idx)
                if reg_type == winreg.REG_BINARY and isinstance(val, (bytes, bytearray)):
                    out[name] = bytes(val)
    except OSError:
        pass
    return out


def validate_startup_name(name: str) -> str:
    """Validate a Windows Run registry value name."""
    cleaned = str(name or "").strip()
    if not cleaned:
        raise ValueError("Inserisci un nome per la voce di avvio.")
    if len(cleaned) > 120:
        raise ValueError("Il nome è troppo lungo (max 120 caratteri).")
    if any(ch in cleaned for ch in ("\\", "/", "\x00", "\r", "\n")):
        raise ValueError("Il nome non può contenere barre (\\ o /) o caratteri di controllo.")
    return cleaned


def build_startup_command(exe_path: str, args: str = "") -> str:
    """Format an executable/script path and optional args into a safe Windows Run command."""
    raw = str(exe_path or "").strip()
    if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
        raw = raw[1:-1].strip()
    if not raw:
        raise ValueError("Seleziona un file eseguibile o script valido.")
    ext = os.path.splitext(raw)[1].lower()
    quoted = f'"{raw}"'
    cmd = f"wscript.exe {quoted}" if ext == ".vbs" else quoted
    extra = str(args or "").strip()
    if extra:
        cmd = f"{cmd} {extra}"
    return cmd


def _stats_for_items(items: list[dict[str, Any]]) -> dict[str, int]:
    enabled_cnt = sum(1 for i in items if i["enabled"])
    return {
        "total": len(items),
        "enabled": enabled_cnt,
        "disabled": len(items) - enabled_cnt,
        "registry": sum(1 for i in items if i["source_kind"] == "registry"),
        "folder": sum(1 for i in items if i["source_kind"] == "folder"),
    }


def list_startup_items(is_admin: bool = False) -> list[dict[str, Any]]:
    """Enumerate all Windows Run registry and Startup folder entries with StartupApproved state."""
    items: list[dict[str, Any]] = []
    if winreg is None:
        return items

    for src_id, hive_name, scope, label, run_key, approved_key in _REG_SOURCES:
        hive = _hive_handle(hive_name)
        approved = _read_approved_map(hive_name, approved_key)
        try:
            with winreg.OpenKey(hive, run_key, 0, winreg.KEY_READ) as key:
                _, val_count, _ = winreg.QueryInfoKey(key)
                for idx in range(val_count):
                    name, val, _ = winreg.EnumValue(key, idx)
                    cmd = str(val or "").strip()
                    enabled, disabled_at = decode_startup_approved(approved.get(name))
                    exe = extract_executable_path(cmd)
                    file_exists = Path(exe).exists() if exe else None
                    items.append(
                        {
                            "id": f"{src_id}::{name}",
                            "name": name,
                            "command": cmd,
                            "source": label,
                            "source_kind": "registry",
                            "scope": scope,
                            "enabled": enabled,
                            "disabled_at": disabled_at,
                            "requires_admin": scope == "machine" and not is_admin,
                            "location": f"{hive_name}\\{run_key}",
                            "file_exists": file_exists,
                            "_meta": {
                                "hive": hive_name,
                                "run_key": run_key,
                                "approved_key": approved_key,
                                "value_name": name,
                                "source_kind": "registry",
                            },
                        }
                    )
        except OSError:
            continue

    for src_id, label, scope, folder, hive_name, approved_key in _folder_sources():
        if not folder.exists():
            continue
        approved = _read_approved_map(hive_name, approved_key)
        try:
            for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
                if not entry.is_file():
                    continue
                if entry.name.lower() in _IGNORE_FOLDER_FILES:
                    continue
                enabled, disabled_at = decode_startup_approved(approved.get(entry.name))
                items.append(
                    {
                        "id": f"{src_id}::{entry.name}",
                        "name": entry.stem,
                        "command": str(entry),
                        "source": label,
                        "source_kind": "folder",
                        "scope": scope,
                        "enabled": enabled,
                        "disabled_at": disabled_at,
                        "requires_admin": scope == "machine" and not is_admin,
                        "location": str(folder),
                        "file_exists": entry.exists(),
                        "_meta": {
                            "hive": hive_name,
                            "approved_key": approved_key,
                            "value_name": entry.name,
                            "source_kind": "folder",
                            "file_path": str(entry),
                        },
                    }
                )
        except OSError:
            continue

    items.sort(key=lambda x: (0 if x["enabled"] else 1, x["name"].lower(), x["source"]))
    return items


def public_startup_items(is_admin: bool = False) -> list[dict[str, Any]]:
    """Return startup entries without internal registry mutation metadata."""
    out: list[dict[str, Any]] = []
    for item in list_startup_items(is_admin=is_admin):
        clean = {k: v for k, v in item.items() if k != "_meta"}
        out.append(clean)
    return out


def set_startup_item_enabled(item_id: str, enabled: bool, is_admin: bool = False) -> dict[str, Any]:
    """Toggle a Windows startup item safely using the official StartupApproved key."""
    if winreg is None:
        return {
            "ok": False,
            "access_denied": False,
            "message": "Registro Windows non disponibile",
            "items": [],
        }

    target = None
    for item in list_startup_items(is_admin=is_admin):
        if item["id"] == item_id:
            target = item
            break

    if target is None:
        return {
            "ok": False,
            "access_denied": False,
            "message": "Elemento di avvio non trovato",
            "items": public_startup_items(is_admin=is_admin),
        }

    meta = target["_meta"]
    hive = _hive_handle(meta["hive"])
    blob = encode_startup_approved(bool(enabled))
    try:
        with winreg.CreateKeyEx(
            hive, meta["approved_key"], 0, winreg.KEY_SET_VALUE | winreg.KEY_READ
        ) as key:
            winreg.SetValueEx(key, meta["value_name"], 0, winreg.REG_BINARY, blob)
        state_lbl = "attivato" if enabled else "disattivato"
        return {
            "ok": True,
            "access_denied": False,
            "message": f"{target['name']} {state_lbl} all'avvio",
            "items": public_startup_items(is_admin=is_admin),
        }
    except PermissionError:
        return {
            "ok": False,
            "access_denied": True,
            "message": (
                f"Accesso negato per {target['name']} ({target['source']}). "
                "Riavvia VRAM Pulse come Amministratore per modificare voci di sistema."
            ),
            "items": public_startup_items(is_admin=is_admin),
        }
    except OSError as exc:
        denied = getattr(exc, "winerror", None) == 5
        return {
            "ok": False,
            "access_denied": denied,
            "message": (
                f"Accesso negato per {target['name']} ({target['source']}). Riavvia come Amministratore."
                if denied
                else f"Errore registro per {target['name']}: {exc}"
            ),
            "items": public_startup_items(is_admin=is_admin),
        }


def add_startup_item(
    name: str,
    exe_path: str,
    args: str = "",
    scope: str = "user",
    is_admin: bool = False,
) -> dict[str, Any]:
    """Add a new program to HKCU\\Run (default) or HKLM\\Run and enable it in StartupApproved."""
    if winreg is None:
        return {
            "ok": False,
            "access_denied": False,
            "message": "Registro Windows non disponibile",
            "items": [],
            "stats": _stats_for_items([]),
        }

    try:
        clean_name = validate_startup_name(name)
        raw_path = str(exe_path or "").strip()
        if len(raw_path) >= 2 and raw_path[0] == '"' and raw_path[-1] == '"':
            raw_path = raw_path[1:-1].strip()
        if not raw_path or not Path(os.path.expandvars(raw_path)).exists():
            raise ValueError("Il file selezionato non esiste sul disco.")
        command = build_startup_command(raw_path, args)
    except ValueError as exc:
        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": False,
            "access_denied": False,
            "message": str(exc),
            "items": items,
            "stats": _stats_for_items(items),
        }

    target_scope = "machine" if str(scope).lower() == "machine" else "user"
    hive_name = "HKLM" if target_scope == "machine" else "HKCU"
    hive = _hive_handle(hive_name)
    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    approved_key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

    try:
        with winreg.CreateKeyEx(hive, run_key, 0, winreg.KEY_SET_VALUE | winreg.KEY_READ) as key:
            winreg.SetValueEx(key, clean_name, 0, winreg.REG_SZ, command)
        with winreg.CreateKeyEx(
            hive, approved_key, 0, winreg.KEY_SET_VALUE | winreg.KEY_READ
        ) as key:
            winreg.SetValueEx(key, clean_name, 0, winreg.REG_BINARY, encode_startup_approved(True))
        items = public_startup_items(is_admin=is_admin)
        src_id = "hklm_run" if target_scope == "machine" else "hkcu_run"
        return {
            "ok": True,
            "access_denied": False,
            "created_id": f"{src_id}::{clean_name}",
            "message": f"{clean_name} aggiunto all'avvio automatico ({hive_name})",
            "items": items,
            "stats": _stats_for_items(items),
        }
    except PermissionError:
        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": False,
            "access_denied": True,
            "message": (
                f"Accesso negato per {hive_name}. "
                "Riavvia come Amministratore o seleziona 'Utente corrente (HKCU)'."
            ),
            "items": items,
            "stats": _stats_for_items(items),
        }
    except OSError as exc:
        denied = getattr(exc, "winerror", None) == 5
        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": False,
            "access_denied": denied,
            "message": (
                f"Accesso negato per {hive_name}. Riavvia come Amministratore."
                if denied
                else f"Errore registro durante l'aggiunta: {exc}"
            ),
            "items": items,
            "stats": _stats_for_items(items),
        }


def remove_startup_item(item_id: str, is_admin: bool = False) -> dict[str, Any]:
    """Remove a startup entry from Run registry or Startup folder and clean StartupApproved."""
    if winreg is None:
        return {
            "ok": False,
            "access_denied": False,
            "message": "Registro Windows non disponibile",
            "items": [],
            "stats": _stats_for_items([]),
        }

    target = None
    for item in list_startup_items(is_admin=is_admin):
        if item["id"] == item_id:
            target = item
            break

    if target is None:
        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": False,
            "access_denied": False,
            "message": "Elemento di avvio non trovato",
            "items": items,
            "stats": _stats_for_items(items),
        }

    meta = target["_meta"]
    hive = _hive_handle(meta["hive"])

    try:
        if meta["source_kind"] == "registry":
            with winreg.OpenKey(hive, meta["run_key"], 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, meta["value_name"])
        else:
            file_path = Path(meta["file_path"])
            if file_path.exists():
                file_path.unlink()

        # Best-effort cleanup of StartupApproved entry so no orphan remains
        try:
            with winreg.OpenKey(hive, meta["approved_key"], 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, meta["value_name"])
        except OSError:
            pass

        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": True,
            "access_denied": False,
            "message": f"{target['name']} rimosso dall'avvio automatico",
            "items": items,
            "stats": _stats_for_items(items),
        }
    except PermissionError:
        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": False,
            "access_denied": True,
            "message": (
                f"Accesso negato per rimuovere {target['name']} ({target['source']}). "
                "Riavvia come Amministratore."
            ),
            "items": items,
            "stats": _stats_for_items(items),
        }
    except OSError as exc:
        denied = getattr(exc, "winerror", None) == 5
        items = public_startup_items(is_admin=is_admin)
        return {
            "ok": False,
            "access_denied": denied,
            "message": (
                f"Accesso negato per rimuovere {target['name']}. Riavvia come Amministratore."
                if denied
                else f"Errore durante la rimozione di {target['name']}: {exc}"
            ),
            "items": items,
            "stats": _stats_for_items(items),
        }
