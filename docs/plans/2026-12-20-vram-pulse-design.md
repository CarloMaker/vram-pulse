# VRAM Pulse — Design Document

**Data:** 2026-12-20  
**Percorso progetto:** `G:\Lab\vram-pulse\`  
**Target hardware:** Windows 10/11 (WDDM), GPU NVIDIA (verificato su NVIDIA GeForce RTX 5070 Ti, 16.303 MiB, driver 616.64)

## Obiettivo

Realizzare un'app desktop Windows leggera e ad alto impatto visivo (**Cyber-HUD Neon**) per monitorare in tempo reale la VRAM usata/libera, visualizzare lo storico di utilizzo (`1m / 5m / 15m`), ispezionare l'albero dei processi GPU con dettagli completi e terminare un singolo processo o l'intero albero dei processi con conferme di sicurezza.

## Architettura

- **Desktop shell:** Python 3.11 + `pywebview` (Edge WebView2, nessuna copia extra di Chromium, nessun server HTTP aperto sulla rete).
- **Comunicazione UI ↔ Backend:** Bridge in-process `js_api` esposto da `pywebview`.
- **Thread di campionamento:** Daemon thread indipendente ogni `1s` che mantiene aggiornato il ring buffer storico e verifica le soglie alert anche quando la finestra è minimizzata nella system tray.
- **Configurazione persistente:** `%APPDATA%\vram-pulse\config.json` (soglia critica default `90%`, cooldown alert `60s`, intervallo polling `1s`).

### Struttura file

```text
G:\Lab\vram-pulse\
├── main.py
├── requirements.txt
├── launch.vbs
├── launch.bat
├── README.md
├── backend/
│   ├── __init__.py
│   ├── config.py
│   ├── gpu_monitor.py
│   ├── process_tree.py
│   ├── history.py
│   ├── tray.py
│   └── api.py
├── ui/
│   ├── index.html
│   ├── styles.css
│   └── app.js
└── tests/
    ├── test_process_tree.py
    └── test_history.py
```

## Componenti e flusso dati

1. **`backend/gpu_monitor.py`**
   - **`pynvml`** per statistiche globali GPU (`name`, `total_mib`, `used_mib`, `free_mib`, `gpu_util`, `mem_util`, `temp_c`, `fan_pct`, `power_w`, `power_limit_w`, `pstate`, `driver`, `pci_bus_id`, `luid`) con auto-riprova su errore temporaneo.
   - **`win32pdh`** su Windows WDDM (senza spawn esterni):
     - `\GPU Process Memory(*)\Dedicated Usage`
     - `\GPU Process Memory(*)\Shared Usage`
     - `\GPU Engine(*)\Utilization Percentage`
   - Incrocio con `nvmlDeviceGetComputeRunningProcesses` / `GraphicsRunningProcesses` per etichettare chiaramente i carichi **`CUDA`** rispetto a `3D`, `Compute`, `Copy`, `Video`, `WDDM`.

2. **`backend/process_tree.py`**
   - Costruisce la gerarchia parent→child usando `psutil`, risalendo al padre GPU/non-shell più vicino ed evitando doppi conteggi (`self_dedicated_mib` vs `tree_dedicated_mib`).
   - Espone percorso eseguibile, command line, utente, ora avvio, CPU %, RAM RSS, PID/PPID e API/engine.
   - Protezione processi critici di sistema (`System`, `Idle`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `dwm.exe`, `smss.exe`, `winlogon.exe`) e PID della dashboard stessa.
   - Terminazione sicura singola o bottom-up dell'intero albero (`terminate()` + attesa + `kill()` opzionale) con gestione esplicita di `AccessDenied` / `NoSuchProcess` e resoconto esatto.

3. **`backend/history.py`**
   - Ring buffer thread-safe da `900` campioni (`15m` a `1s`), query per finestra (`60s`, `300s`, `900s`) con picco e media.
   - Export snapshot completo in JSON o CSV.

4. **`backend/tray.py`**
   - Icona dinamica generata con `Pillow` (mini-anello colorato ciano → ambra → rosso).
   - Tooltip live (`VRAM X.XX / Y.YY GB · ZZ%`).
   - Notifiche Windows native al superamento della soglia critica configurabile (`80/85/90/95%`) con isteresi `-5%` e cooldown `60s`.
   - Menu contestuale: *Apri Dashboard*, *Esporta Snapshot JSON*, *Soglia Alert*, *Esci*.

5. **`ui/` (Cyber-HUD Neon)**
   - Fedele al Prototipo 1: tema obsidian, vetro scuro, griglia sottile, anello VRAM segmentato per processo, tema che vira al rosso sopra soglia critica.
   - Aggiornamento DOM incrementale (no `innerHTML` reset ogni secondo) per preservare focus ricerca, hover tooltip, stato espansione e scroll.
   - Ricerca live, filtro tipo (`Tutti/CUDA/3D/Compute/Video/Sistema`), ordinamento (`VRAM/Util/Nome/PID`), `Espandi tutto / Comprimi tutto`, `Esporta snapshot`, modale di conferma dettagliata.

## Gestione errori

- Fallback grazioso se `win32pdh` o `pynvml` fallisce temporaneamente (badge di stato degradato + retry automatico).
- Gestione esplicita di processi già chiusi (`NoSuchProcess`) o con privilegi elevati (`AccessDenied`, con messaggio chiaro per riavviare come Amministratore).
- Chiusura pulita di finestra, thread collector, handle PDH e tray icon all'uscita (`Esci`).

## Verifica

- Test unitari (`pytest` / `unittest`) per albero processi, prevenzione doppi conteggi, protezione blacklist, ordinamento kill bottom-up, gestione `AccessDenied`, ring buffer e export JSON/CSV.
- Smoke test reale sulla RTX 5070 Ti per verificare metriche NVML e contatori PDH per processo.
