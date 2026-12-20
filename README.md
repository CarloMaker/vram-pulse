# VRAM Pulse

Dashboard desktop Windows ad alto impatto visivo (**Cyber-HUD Neon**) organizzata in **3 tab**:

1. **GPU / VRAM** (`Alt+1`): VRAM usata/libera, anello segmentato per processo, metriche NVML (util, temp, ventola, watt, clock, P-state, driver), grafico `1m/5m/15m`, albero processi WDDM/PDH con dettaglio e chiusura singola/albero, filtri API, export JSON/CSV.
2. **CPU & RAM** (`Alt+2`): utilizzo CPU e **clock boost live** via Windows PDH (`% Processor Performance × base`), matrice carico per thread, RAM usata/libera, **velocità/clock RAM e layout DIMM** (`Win32_PhysicalMemory`), grafico doppia serie `1m/5m/15m`, albero completo processi con RAM (RSS), CPU %, thread e chiusura sicura singola/albero.
3. **Avvio** (`Alt+3`): elenco completo dei programmi di avvio da Registro (`HKCU`, `HKLM`, `HKLM32`) e cartelle Avvio (Utente / Sistema), con toggle attiva/disattiva basato sulle chiavi ufficiali **`StartupApproved`** (100% reversibile e sincronizzato con Gestione attività di Windows), **aggiunta di nuovi programmi** (con sfoglia nativo, argomenti opzionali e preset 1-click *Avvia VRAM Pulse*) e **rimozione con conferma**.

## Avvio e Build

- **Eseguibile Windows (Release):** scarica `VRAM-Pulse.exe` dalla pagina **Releases** e avvialo con doppio click (richiede Windows 10/11 con Microsoft Edge WebView2 Runtime, già preinstallato su Windows 11).
- **Da sorgente senza console:** doppio click su `launch.vbs`
- **Da sorgente con console:** `launch.bat` oppure `python main.py`
- **Ricompila `.exe`:**

```bash
pip install -r requirements.txt pyinstaller
build.bat
```

## System tray e notifiche

Chiudendo la finestra (`×`), l'app resta nella system tray con icona dinamica e notifica Windows al superamento della soglia (`80/85/90/95%`, default `90%`) con isteresi `-5%` e cooldown `60s`.

Dal menu **`Metriche nella Tray`** (sia nella tray che dal pulsante **`Tray`** in alto nell'app) puoi attivare/disattivare singolarmente le icone numeriche per:
- **VRAM occupata** (con scelta badge `%` oppure `GB`)
- **Temp CPU (°C)** (letta live da `OpenHardwareMonitor` / `LibreHardwareMonitor` WMI se attivo)
- **CPU Usage (%)**
- **MEM Usage (%)**

## Test

```bash
python -m unittest discover -s tests -v
```
