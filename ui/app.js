(() => {
  'use strict';

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const PAD_L = 40, PAD_R = 14, PAD_T = 14, PAD_B = 22;

  let gpuChartW = 760, gpuChartH = 168;
  let sysChartW = 760, sysChartH = 168;

  const $ = (id) => document.getElementById(id);

  const ui = {
    appShell: $('appShell'),
    adminBadge: $('adminBadge'),
    statusBadge: $('statusBadge'),
    tabBadgeGpu: $('tabBadgeGpu'),
    tabBadgeSys: $('tabBadgeSys'),
    tabBadgeStartup: $('tabBadgeStartup'),
    bellBtn: $('bellBtn'),
    thresholdSelect: $('thresholdSelect'),
    trayWrap: $('trayWrap'),
    trayBtn: $('trayBtn'),
    trayMenu: $('trayMenu'),
    trayCpuTempHint: $('trayCpuTempHint'),
    refreshBtn: $('refreshBtn'),
    exportWrap: $('exportWrap'),
    exportBtn: $('exportBtn'),
    exportMenu: $('exportMenu'),
    tabGpu: $('tabGpu'),
    tabSys: $('tabSys'),
    tabStartup: $('tabStartup'),
    // GPU tab
    pressureLabel: $('pressureLabel'),
    donutSegments: $('donutSegments'),
    gaugeOuterRing: $('gaugeOuterRing'),
    vramPct: $('vramPct'),
    vramRatio: $('vramRatio'),
    vramFreePill: $('vramFreePill'),
    statGpuUtil: $('statGpuUtil'),
    statTemp: $('statTemp'),
    statPower: $('statPower'),
    statPowerLim: $('statPowerLim'),
    statFan: $('statFan'),
    statPstate: $('statPstate'),
    statClocks: $('statClocks'),
    statDriver: $('statDriver'),
    legendCount: $('legendCount'),
    legendList: $('legendList'),
    gpuNameTitle: $('gpuNameTitle'),
    chartMeta: $('chartMeta'),
    chartPeak: $('chartPeak'),
    chartAvg: $('chartAvg'),
    chartSamples: $('chartSamples'),
    chartWrap: $('chartWrap'),
    chartSvg: $('chartSvg'),
    chartGrid: $('chartGrid'),
    thresh75Line: $('thresh75Line'),
    threshCritLine: $('threshCritLine'),
    threshCritLabel: $('threshCritLabel'),
    gradStopTop: $('gradStopTop'),
    gradStopBot: $('gradStopBot'),
    chartArea: $('chartArea'),
    chartLine: $('chartLine'),
    chartPeakDot: $('chartPeakDot'),
    chartLastHalo: $('chartLastHalo'),
    chartLastDot: $('chartLastDot'),
    chartHoverLine: $('chartHoverLine'),
    chartHoverDot: $('chartHoverDot'),
    chartTooltip: $('chartTooltip'),
    procCountTag: $('procCountTag'),
    expandAllBtn: $('expandAllBtn'),
    collapseAllBtn: $('collapseAllBtn'),
    searchInput: $('searchInput'),
    clearSearchBtn: $('clearSearchBtn'),
    filterChips: $('filterChips'),
    sortSelect: $('sortSelect'),
    procList: $('procList'),
    detailStrip: $('detailStrip'),
    // CPU/RAM tab
    sysCpuCoresTag: $('sysCpuCoresTag'),
    cpuArc: $('cpuArc'),
    ramArc: $('ramArc'),
    cpuPctVal: $('cpuPctVal'),
    cpuClockCenter: $('cpuClockCenter'),
    ramPctVal: $('ramPctVal'),
    ramSpeedCenter: $('ramSpeedCenter'),
    statCpuClock: $('statCpuClock'),
    statCpuBase: $('statCpuBase'),
    statRamUsed: $('statRamUsed'),
    statRamFree: $('statRamFree'),
    statRamClock: $('statRamClock'),
    statRamDimms: $('statRamDimms'),
    statSwap: $('statSwap'),
    statUptime: $('statUptime'),
    sysProcTotalTag: $('sysProcTotalTag'),
    coresGrid: $('coresGrid'),
    sysCpuName: $('sysCpuName'),
    sysCpuPeak: $('sysCpuPeak'),
    sysRamAvg: $('sysRamAvg'),
    sysChartSamples: $('sysChartSamples'),
    sysChartWrap: $('sysChartWrap'),
    sysChartSvg: $('sysChartSvg'),
    sysChartGrid: $('sysChartGrid'),
    cpuChartArea: $('cpuChartArea'),
    cpuChartLine: $('cpuChartLine'),
    ramChartArea: $('ramChartArea'),
    ramChartLine: $('ramChartLine'),
    cpuLastDot: $('cpuLastDot'),
    ramLastDot: $('ramLastDot'),
    sysHoverLine: $('sysHoverLine'),
    sysHoverCpuDot: $('sysHoverCpuDot'),
    sysHoverRamDot: $('sysHoverRamDot'),
    sysChartTooltip: $('sysChartTooltip'),
    sysProcCountTag: $('sysProcCountTag'),
    sysExpandAllBtn: $('sysExpandAllBtn'),
    sysCollapseAllBtn: $('sysCollapseAllBtn'),
    sysSearchInput: $('sysSearchInput'),
    sysClearSearchBtn: $('sysClearSearchBtn'),
    sysFilterChips: $('sysFilterChips'),
    sysSortSelect: $('sysSortSelect'),
    sysProcList: $('sysProcList'),
    sysDetailStrip: $('sysDetailStrip'),
    // Startup tab
    stTotal: $('stTotal'),
    stEnabled: $('stEnabled'),
    stDisabled: $('stDisabled'),
    stRegistry: $('stRegistry'),
    stFolder: $('stFolder'),
    stSearchInput: $('stSearchInput'),
    stClearSearchBtn: $('stClearSearchBtn'),
    stFilterChips: $('stFilterChips'),
    stSortSelect: $('stSortSelect'),
    stList: $('stList'),
    stDetailStrip: $('stDetailStrip'),
    stAddBtn: $('stAddBtn'),
    stAddSelfBtn: $('stAddSelfBtn'),
    addStartupModal: $('addStartupModal'),
    addStCloseBtn: $('addStCloseBtn'),
    addStCancelBtn: $('addStCancelBtn'),
    addStConfirmBtn: $('addStConfirmBtn'),
    addStBrowseBtn: $('addStBrowseBtn'),
    addStSelfFillBtn: $('addStSelfFillBtn'),
    addStName: $('addStName'),
    addStPath: $('addStPath'),
    addStArgs: $('addStArgs'),
    addStScope: $('addStScope'),
    addStPreview: $('addStPreview'),
    // Modal & toast
    confirmModal: $('confirmModal'),
    modalTitle: $('modalTitle'),
    modalDesc: $('modalDesc'),
    modalList: $('modalList'),
    modalWarn: $('modalWarn'),
    forceKillCheck: $('forceKillCheck'),
    modalCloseBtn: $('modalCloseBtn'),
    modalCancelBtn: $('modalCancelBtn'),
    modalConfirmBtn: $('modalConfirmBtn'),
    toast: $('toast'),
  };

  const state = {
    activeTab: 'gpu',
    windowVisible: true,
    pollInFlight: false,
    // GPU
    gpuWindowSec: 60,
    gpuSearch: '',
    gpuApiFilter: 'ALL',
    gpuSortBy: 'vram',
    gpuExpanded: new Set(),
    gpuAutoExpanded: false,
    gpuSelectedPid: null,
    gpuData: null,
    gpuSeq: -1,
    gpuChartPts: [],
    gpuRowEls: new Map(),
    gpuNodeMap: new Map(),
    gpuDetailCache: new Map(),
    gpuSearchTimer: null,
    lastLegendSig: '',
    lastGpuProcSig: '',
    lastGpuDetailSig: '',
    // System
    sysWindowSec: 60,
    sysSearch: '',
    sysFilter: 'ALL',
    sysSortBy: 'ram',
    sysExpanded: new Set(),
    sysSelectedPid: null,
    sysData: null,
    sysSeq: -1,
    sysChartPts: [],
    sysRowEls: new Map(),
    sysNodeMap: new Map(),
    sysDetailCache: new Map(),
    sysSearchTimer: null,
    lastSysProcSig: '',
    lastSysDetailSig: '',
    // Startup
    stData: null,
    stSearch: '',
    stFilter: 'ALL',
    stSortBy: 'status',
    stSelectedId: null,
    // Shared
    config: null,
    pendingKill: null,
    pollTimer: null,
    toastTimer: null,
  };

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function svgEl(tag, attrs = {}) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    return node;
  }

  function fmtGb(mib) { return (Number(mib || 0) / 1024).toFixed(2) + ' GB'; }
  function fmtGb1(mib) { return (Number(mib || 0) / 1024).toFixed(1) + ' GB'; }
  function fmtShortMem(mib) {
    const v = Number(mib || 0);
    return v >= 1024 ? (v / 1024).toFixed(2) + 'G' : Math.round(v) + 'M';
  }
  function fmtMib(mib) { return Math.round(Number(mib || 0)).toLocaleString('it-IT') + ' MiB'; }
  function fmtGhz(mhz) {
    const v = Number(mhz || 0);
    return v > 0 ? (v / 1000).toFixed(2) + ' GHz' : '-- GHz';
  }
  function fmtUptime(sec) {
    const s = Math.max(0, Math.floor(Number(sec || 0)));
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    return d > 0 ? `up ${d}g ${h}h ${m}m` : `up ${h}h ${m}m`;
  }

  function apiClass(api) {
    const k = String(api || 'WDDM').toLowerCase();
    if (k === 'cuda') return 't-cuda';
    if (k === 'compute') return 't-compute';
    if (k === '3d') return 't-3d';
    if (k === 'video') return 't-video';
    if (k === 'copy') return 't-copy';
    return 't-wddm';
  }

  function showToast(msg, kind = 'info') {
    ui.toast.textContent = msg;
    ui.toast.className = `toast show ${kind}`;
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => { ui.toast.className = 'toast'; }, 4000);
  }

  function syncTrayControls(cfg, cpuTempC) {
    if (cfg) {
      state.config = cfg;
      const tm = cfg.tray_metrics || {};
      ui.trayMenu.querySelectorAll('input[data-tray-metric]').forEach((chk) => {
        const key = chk.dataset.trayMetric;
        chk.checked = Boolean(tm[key]);
      });
      const unit = cfg.vram_tray_unit === 'gb' ? 'gb' : 'pct';
      ui.trayMenu.querySelectorAll('.unit-pill').forEach((btn) => {
        btn.classList.toggle('active', btn.dataset.vramUnit === unit);
      });
    }
    if (cpuTempC !== undefined) {
      ui.trayCpuTempHint.textContent = cpuTempC != null ? `${Math.round(cpuTempC)}°C` : 'N/D';
    }
  }

  function updateQuickBadges(quick, isAdmin) {
    if (quick) {
      if (quick.gpu_pct !== undefined) ui.tabBadgeGpu.textContent = `${Math.round(quick.gpu_pct)}%`;
      if (quick.cpu_pct !== undefined && quick.ram_pct !== undefined) {
        ui.tabBadgeSys.textContent = `${Math.round(quick.cpu_pct)}% · ${Math.round(quick.ram_pct)}%`;
      }
      if (quick.cpu_temp_c !== undefined) {
        syncTrayControls(null, quick.cpu_temp_c);
      }
    }
    if (isAdmin !== undefined) {
      ui.adminBadge.hidden = false;
      ui.adminBadge.textContent = isAdmin ? 'Admin' : 'Standard';
      ui.adminBadge.className = `chip-badge ${isAdmin ? 'ok' : 'muted'}`;
    }
  }

  function buildGrid(groupEl, w, h, prefix, winSec) {
    groupEl.innerHTML = '';
    const iw = w - PAD_L - PAD_R;
    const ih = h - PAD_T - PAD_B;
    for (const pct of [0, 25, 50, 75, 100]) {
      const y = PAD_T + (1 - pct / 100) * ih;
      groupEl.appendChild(svgEl('line', {
        x1: PAD_L, y1: y, x2: w - PAD_R, y2: y,
        stroke: 'rgba(255,255,255,0.06)', 'stroke-dasharray': '3 4',
      }));
      const t = svgEl('text', {
        x: PAD_L - 8, y: y + 3.5, 'text-anchor': 'end', fill: '#64748b',
        'font-size': '10', 'font-family': 'Cascadia Code, Consolas, monospace',
      });
      t.textContent = `${pct}%`;
      groupEl.appendChild(t);
    }
    const leftTxt = winSec === 60 ? '-60s' : (winSec === 300 ? '-5m' : '-15m');
    const midTxt = winSec === 60 ? '-30s' : (winSec === 300 ? '-2.5m' : '-7.5m');
    [
      { id: `${prefix}L`, x: PAD_L, anchor: 'start', txt: leftTxt },
      { id: `${prefix}M`, x: PAD_L + iw / 2, anchor: 'middle', txt: midTxt },
      { id: `${prefix}R`, x: w - PAD_R, anchor: 'end', txt: 'ora' },
    ].forEach((lbl) => {
      const t = svgEl('text', {
        id: lbl.id, x: lbl.x, y: h - 4, 'text-anchor': lbl.anchor, fill: '#64748b',
        'font-size': '10', 'font-family': 'Cascadia Code, Consolas, monospace',
      });
      t.textContent = lbl.txt;
      groupEl.appendChild(t);
    });
  }

  function syncGpuChartSize() {
    const w = Math.max(320, Math.round(ui.chartWrap.clientWidth || 760));
    const h = Math.max(130, Math.round(ui.chartWrap.clientHeight || 168));
    if (w !== gpuChartW || h !== gpuChartH || !ui.chartGrid.children.length) {
      gpuChartW = w;
      gpuChartH = h;
      ui.chartSvg.setAttribute('viewBox', `0 0 ${gpuChartW} ${gpuChartH}`);
      buildGrid(ui.chartGrid, gpuChartW, gpuChartH, 'gAx', state.gpuWindowSec);
    }
  }

  function syncSysChartSize() {
    const w = Math.max(320, Math.round(ui.sysChartWrap.clientWidth || 760));
    const h = Math.max(130, Math.round(ui.sysChartWrap.clientHeight || 168));
    if (w !== sysChartW || h !== sysChartH || !ui.sysChartGrid.children.length) {
      sysChartW = w;
      sysChartH = h;
      ui.sysChartSvg.setAttribute('viewBox', `0 0 ${sysChartW} ${sysChartH}`);
      buildGrid(ui.sysChartGrid, sysChartW, sysChartH, 'sAx', state.sysWindowSec);
    }
  }

  function updateAxisLabelText(prefix, winSec) {
    const l = $(`${prefix}L`), m = $(`${prefix}M`);
    if (l) l.textContent = winSec === 60 ? '-60s' : (winSec === 300 ? '-5m' : '-15m');
    if (m) m.textContent = winSec === 60 ? '-30s' : (winSec === 300 ? '-2.5m' : '-7.5m');
  }

  /* ══════════════════════════════════════════════
     TAB 1: GPU / VRAM
  ══════════════════════════════════════════════ */
  function renderGauge(gpu, procs) {
    const totalMib = Math.max(1, Number(gpu.total_mib || 0));
    const usedMib = Number(gpu.used_mib || 0);
    const freeMib = Number(gpu.free_mib || 0);
    const pct = Number(gpu.pct || 0);

    ui.vramPct.textContent = gpu.total_mib ? `${Math.round(pct)}%` : '--%';
    ui.vramRatio.textContent = gpu.total_mib ? `${fmtGb(usedMib)} / ${fmtGb(totalMib)}` : '-- / -- GB';
    ui.vramFreePill.textContent = gpu.total_mib ? `LIBERA ${fmtGb(freeMib)}` : 'LIBERA -- GB';

    const circ = 2 * Math.PI * 98;
    const top = procs.slice(0, 7);
    const accounted = top.reduce((s, p) => s + Number(p.tree_dedicated_mib || 0), 0);
    const unattributed = Math.max(0, usedMib - accounted);

    const segments = top
      .filter(p => Number(p.tree_dedicated_mib || 0) >= 1)
      .map(p => ({ color: p.color, mib: Number(p.tree_dedicated_mib || 0) }));
    if (unattributed >= 20) segments.push({ color: '#334155', mib: unattributed });

    while (ui.donutSegments.children.length > segments.length) ui.donutSegments.removeChild(ui.donutSegments.lastChild);
    while (ui.donutSegments.children.length < segments.length) {
      ui.donutSegments.appendChild(svgEl('circle', {
        cx: 125, cy: 125, r: 98, fill: 'none', 'stroke-width': 18, 'stroke-linecap': 'butt',
      }));
    }

    let offset = 0;
    segments.forEach((seg, idx) => {
      const frac = Math.min(1, seg.mib / totalMib);
      const len = Math.max(0, frac * circ - 2.2);
      const node = ui.donutSegments.children[idx];
      node.setAttribute('stroke', seg.color);
      node.setAttribute('stroke-dasharray', `${len} ${circ}`);
      node.setAttribute('stroke-dashoffset', String(-offset));
      offset += frac * circ;
    });
  }

  function renderLegend(procs) {
    const top = procs.slice(0, 5);
    const sig = top.map(p => `${p.pid}:${p.tree_dedicated_mib}:${p.pid === state.gpuSelectedPid ? 1 : 0}`).join('|');
    ui.legendCount.textContent = String(procs.length);
    if (sig === state.lastLegendSig) return;
    state.lastLegendSig = sig;
    ui.legendList.innerHTML = '';
    if (!top.length) {
      ui.legendList.appendChild(el('div', 'muted-txt mono', 'Nessun processo GPU'));
      return;
    }
    for (const p of top) {
      const btn = el('button', `legend-row${p.pid === state.gpuSelectedPid ? ' active' : ''}`);
      const left = el('span', 'legend-left');
      const sq = el('span', 'dot-sq');
      sq.style.background = p.color;
      left.appendChild(sq);
      left.appendChild(el('span', 'legend-name', p.name));
      btn.appendChild(left);
      btn.appendChild(el('span', 'mono', fmtShortMem(p.tree_dedicated_mib)));
      btn.addEventListener('click', () => {
        selectGpuPid(p.pid);
      });
      ui.legendList.appendChild(btn);
    }
  }

  function renderGpuChart(history, thresholdPct, accent) {
    syncGpuChartSize();
    updateAxisLabelText('gAx', state.gpuWindowSec);
    const iw = gpuChartW - PAD_L - PAD_R;
    const ih = gpuChartH - PAD_T - PAD_B;
    const y75 = PAD_T + (1 - 75 / 100) * ih;
    const yCrit = PAD_T + (1 - thresholdPct / 100) * ih;

    ui.thresh75Line.setAttribute('x1', PAD_L); ui.thresh75Line.setAttribute('x2', gpuChartW - PAD_R);
    ui.thresh75Line.setAttribute('y1', y75); ui.thresh75Line.setAttribute('y2', y75);
    ui.threshCritLine.setAttribute('x1', PAD_L); ui.threshCritLine.setAttribute('x2', gpuChartW - PAD_R);
    ui.threshCritLine.setAttribute('y1', yCrit); ui.threshCritLine.setAttribute('y2', yCrit);
    ui.threshCritLabel.setAttribute('x', gpuChartW - PAD_R - 4);
    ui.threshCritLabel.setAttribute('y', Math.max(PAD_T + 9, yCrit - 4));
    ui.threshCritLabel.textContent = `Soglia ${thresholdPct}%`;

    ui.gradStopTop.setAttribute('stop-color', accent);
    ui.gradStopBot.setAttribute('stop-color', accent);
    ui.chartLine.setAttribute('stroke', accent);
    ui.chartLastDot.setAttribute('fill', accent);
    ui.chartLastHalo.setAttribute('fill', accent);
    ui.chartHoverDot.setAttribute('stroke', accent);

    const pts = (history && history.points) || [];
    ui.chartPeak.textContent = pts.length ? `${Number(history.peak_pct || 0).toFixed(1)}%` : '--%';
    ui.chartAvg.textContent = pts.length ? `${Number(history.avg_pct || 0).toFixed(1)}%` : '--%';
    ui.chartSamples.textContent = `${history ? history.sample_count || 0 : 0} pt`;

    if (!pts.length) {
      ui.chartArea.setAttribute('d', ''); ui.chartLine.setAttribute('d', '');
      ui.chartLastDot.setAttribute('opacity', '0'); ui.chartLastHalo.setAttribute('opacity', '0');
      ui.chartPeakDot.setAttribute('opacity', '0');
      state.gpuChartPts = [];
      return;
    }

    const mapped = pts.map((s, i) => ({
      x: pts.length === 1 ? PAD_L + iw : PAD_L + (i / (pts.length - 1)) * iw,
      y: PAD_T + (1 - Math.max(0, Math.min(100, Number(s.pct || 0))) / 100) * ih,
      sample: s,
    }));
    state.gpuChartPts = mapped;

    const lineD = mapped.map((m, i) => `${i === 0 ? 'M' : 'L'}${m.x.toFixed(1)},${m.y.toFixed(1)}`).join(' ');
    const baseY = (PAD_T + ih).toFixed(1);
    ui.chartLine.setAttribute('d', lineD);
    ui.chartArea.setAttribute('d', `${lineD} L${mapped[mapped.length - 1].x.toFixed(1)},${baseY} L${mapped[0].x.toFixed(1)},${baseY} Z`);

    const last = mapped[mapped.length - 1];
    ui.chartLastDot.setAttribute('cx', last.x); ui.chartLastDot.setAttribute('cy', last.y); ui.chartLastDot.setAttribute('opacity', '1');
    ui.chartLastHalo.setAttribute('cx', last.x); ui.chartLastHalo.setAttribute('cy', last.y); ui.chartLastHalo.setAttribute('opacity', '0.22');

    let peakM = mapped[0];
    for (const m of mapped) if (m.sample.pct > peakM.sample.pct) peakM = m;
    ui.chartPeakDot.setAttribute('cx', peakM.x); ui.chartPeakDot.setAttribute('cy', peakM.y);
    ui.chartPeakDot.setAttribute('opacity', mapped.length > 2 ? '0.9' : '0');
  }

  function filterTree(nodes, pred) {
    const out = [];
    for (const n of nodes) {
      const kids = filterTree(n.children || [], pred);
      if (pred(n) || kids.length > 0) {
        out.push({ node: n, children: kids, forceOpen: kids.length > 0 && state._isFiltering });
      }
    }
    return out;
  }

  function findNodeByPid(nodes, pid) {
    for (const n of nodes) {
      if (n.pid === pid) return n;
      const f = findNodeByPid(n.children || [], pid);
      if (f) return f;
    }
    return null;
  }

  function createGpuRowEl(pid) {
    const row = el('div', 'proc-row');
    row.dataset.pid = String(pid);

    const nameCell = el('div', 'proc-name-cell');
    const chevBtn = el('button', 'chev-btn', '▸');
    chevBtn.dataset.act = 'toggle';
    const chevSpacer = el('span', 'chev-spacer');
    const sq = el('span', 'dot-sq');
    const nameTxt = el('span', 'proc-name-txt');
    const nameMain = document.createTextNode('');
    const subCnt = el('span', 'proc-sub-cnt');
    const shield = el('span', 'shield-tag', ' [protetto]');
    nameTxt.appendChild(nameMain);
    nameTxt.appendChild(subCnt);
    nameTxt.appendChild(shield);
    nameCell.appendChild(chevBtn);
    nameCell.appendChild(chevSpacer);
    nameCell.appendChild(sq);
    nameCell.appendChild(nameTxt);
    row.appendChild(nameCell);

    const pidEl = el('div', 'mono muted-txt', String(pid));
    row.appendChild(pidEl);

    const apiCell = el('div');
    const apiBadge = el('span', 'type-badge');
    apiCell.appendChild(apiBadge);
    row.appendChild(apiCell);

    const barCell = el('div', 'bar-cell');
    const barBg = el('div', 'mini-bar-bg');
    const barFill = el('div', 'mini-bar-fill');
    barBg.appendChild(barFill);
    barCell.appendChild(barBg);
    const vramVal = el('span', 'mono vram-val');
    barCell.appendChild(vramVal);
    row.appendChild(barCell);

    const shrEl = el('div', 'mono muted-txt');
    row.appendChild(shrEl);

    const utilEl = el('div', 'mono');
    row.appendChild(utilEl);

    const acts = el('div', 'act-group');
    const closeBtn = el('button', 'act-btn', 'Chiudi');
    closeBtn.dataset.act = 'kill';
    const treeBtn = el('button', 'act-btn tree', 'Albero');
    treeBtn.dataset.act = 'tree';
    acts.appendChild(closeBtn);
    acts.appendChild(treeBtn);
    row.appendChild(acts);

    return {
      row, chevBtn, chevSpacer, sq, nameTxt, nameMain, subCnt, shield,
      apiBadge, barFill, vramVal, shrEl, utilEl, closeBtn, treeBtn,
    };
  }

  function updateGpuRowEl(ref, node, depth, hasKids, isOpen, totalMib) {
    const cls = `proc-row${depth > 0 ? ' child' : ''}${node.pid === state.gpuSelectedPid ? ' selected' : ''}`;
    if (ref.row.className !== cls) ref.row.className = cls;
    if (depth > 0) {
      ref.row.style.paddingLeft = `${10 + depth * 22}px`;
      ref.row.style.setProperty('--guide-left', `${depth * 22 - 4}px`);
    } else if (ref.row.style.paddingLeft) {
      ref.row.style.paddingLeft = '';
    }

    ref.chevBtn.hidden = !hasKids;
    ref.chevSpacer.hidden = hasKids;
    if (hasKids) {
      const ch = isOpen ? '▾' : '▸';
      if (ref.chevBtn.textContent !== ch) ref.chevBtn.textContent = ch;
    }

    if (ref.sq.style.background !== node.color) ref.sq.style.background = node.color;
    if (ref.nameMain.nodeValue !== node.name) ref.nameMain.nodeValue = node.name;
    const subStr = node.descendant_count > 0 ? ` (${node.descendant_count} figli)` : '';
    if (ref.subCnt.textContent !== subStr) ref.subCnt.textContent = subStr;
    ref.shield.hidden = !node.protected;
    const tip = `${node.name} (PID ${node.pid})`;
    if (ref.nameTxt.title !== tip) ref.nameTxt.title = tip;

    const aCls = `type-badge ${apiClass(node.api_type)}`;
    if (ref.apiBadge.className !== aCls) ref.apiBadge.className = aCls;
    if (ref.apiBadge.textContent !== node.api_type) ref.apiBadge.textContent = node.api_type;

    const pctW = `${Math.max(node.tree_dedicated_mib > 0 ? 2 : 0, Math.min(100, (node.tree_dedicated_mib / totalMib) * 100)).toFixed(1)}%`;
    if (ref.barFill.style.width !== pctW) ref.barFill.style.width = pctW;
    if (ref.barFill.style.background !== node.color) ref.barFill.style.background = node.color;

    const vStr = fmtShortMem(node.tree_dedicated_mib);
    if (ref.vramVal.textContent !== vStr) ref.vramVal.textContent = vStr;
    const sStr = fmtShortMem(node.tree_shared_mib);
    if (ref.shrEl.textContent !== sStr) ref.shrEl.textContent = sStr;
    const uv = Number(node.tree_gpu_util || 0);
    const uStr = uv >= 0.5 ? `${Math.round(uv)}%` : '—';
    if (ref.utilEl.textContent !== uStr) ref.utilEl.textContent = uStr;

    ref.closeBtn.disabled = Boolean(node.protected);
    ref.treeBtn.hidden = !(node.descendant_count > 0);
    ref.treeBtn.disabled = Boolean(node.protected);
  }

  function requestProcessDetail(pid, source) {
    if (!window.pywebview?.api || pid == null) return;
    window.pywebview.api.get_process_detail(pid, source).then((detail) => {
      if (!detail || !detail.ok) return;
      if (source === 'gpu') {
        state.gpuDetailCache.set(pid, detail);
        if (state.gpuSelectedPid === pid && state.gpuData) {
          state.lastGpuDetailSig = '';
          renderGpuDetail(state.gpuData.processes || []);
        }
      } else {
        state.sysDetailCache.set(pid, detail);
        if (state.sysSelectedPid === pid && state.sysData) {
          state.lastSysDetailSig = '';
          renderSysDetail(state.sysData.processes || []);
        }
      }
    }).catch(() => {});
  }

  function selectGpuPid(pid) {
    state.gpuSelectedPid = pid;
    if (!state.gpuData) return;
    const procs = state.gpuData.processes || [];
    const node = findNodeByPid(procs, pid);
    if (node && node.exe === undefined && !state.gpuDetailCache.has(pid)) {
      requestProcessDetail(pid, 'gpu');
    }
    state.lastGpuProcSig = '';
    state.lastGpuDetailSig = '';
    renderLegend(procs);
    renderGpuProcTree(state.gpuData.gpu, procs);
    renderGpuDetail(procs);
  }

  function renderGpuProcTree(gpu, procs) {
    const totalMib = Math.max(1, Number(gpu.total_mib || 0));
    const q = state.gpuSearch.trim().toLowerCase();
    const api = state.gpuApiFilter;
    state._isFiltering = q.length > 0 || api !== 'ALL';

    const pred = (n) => {
      return api === 'ALL' || String(n.api_type || '').toLowerCase() === api.toLowerCase();
    };

    const sorter = (a, b) => {
      const na = a.node, nb = b.node;
      if (state.gpuSortBy === 'name') return na.name.localeCompare(nb.name);
      if (state.gpuSortBy === 'pid') return na.pid - nb.pid;
      if (state.gpuSortBy === 'util') return (nb.tree_gpu_util - na.tree_gpu_util) || (nb.tree_dedicated_mib - na.tree_dedicated_mib);
      return (nb.tree_dedicated_mib - na.tree_dedicated_mib) || (nb.tree_gpu_util - na.tree_gpu_util);
    };

    const rows = [];
    function walk(entries, depth) {
      for (const e of [...entries].sort(sorter)) {
        const open = e.forceOpen || state.gpuExpanded.has(e.node.pid);
        rows.push({ node: e.node, depth, hasKids: e.children.length > 0, isOpen: open });
        if (e.children.length > 0 && open) walk(e.children, depth + 1);
      }
    }
    walk(filterTree(procs, pred), 0);

    const sig = rows.map(r => `${r.node.pid}:${r.depth}:${r.isOpen ? 1 : 0}:${Math.round(r.node.tree_dedicated_mib)}:${Math.round(r.node.tree_shared_mib)}:${Math.round(r.node.tree_gpu_util)}:${r.node.api_type}:${r.node.pid === state.gpuSelectedPid ? 1 : 0}`).join('|') +
      `::${q}::${api}::${state.gpuSortBy}`;
    if (sig === state.lastGpuProcSig) return;
    state.lastGpuProcSig = sig;

    state.gpuNodeMap.clear();
    if (!rows.length) {
      state.gpuRowEls.clear();
      ui.procList.innerHTML = '';
      ui.procList.appendChild(el('div', 'empty-state', procs.length ? 'Nessun processo corrisponde ai filtri.' : 'Nessun processo attivo rilevato sulla GPU.'));
      return;
    }

    // Remove empty-state placeholder if present
    if (ui.procList.firstElementChild && ui.procList.firstElementChild.classList.contains('empty-state')) {
      ui.procList.innerHTML = '';
    }

    const activePids = new Set();
    for (let i = 0; i < rows.length; i++) {
      const { node, depth, hasKids, isOpen } = rows[i];
      activePids.add(node.pid);
      state.gpuNodeMap.set(node.pid, node);
      let ref = state.gpuRowEls.get(node.pid);
      if (!ref) {
        ref = createGpuRowEl(node.pid);
        state.gpuRowEls.set(node.pid, ref);
      }
      updateGpuRowEl(ref, node, depth, hasKids, isOpen, totalMib);
      const curAtIndex = ui.procList.children[i];
      if (curAtIndex !== ref.row) {
        ui.procList.insertBefore(ref.row, curAtIndex || null);
      }
    }

    for (const [pid, ref] of state.gpuRowEls.entries()) {
      if (!activePids.has(pid)) {
        if (ref.row.parentNode === ui.procList) ui.procList.removeChild(ref.row);
        state.gpuRowEls.delete(pid);
      }
    }
  }

  function renderGpuDetail(procs) {
    const node = state.gpuSelectedPid != null ? findNodeByPid(procs, state.gpuSelectedPid) : (procs[0] || null);
    if (node) state.gpuSelectedPid = node.pid;
    const extra = node ? (node.exe !== undefined ? node : state.gpuDetailCache.get(node.pid)) : null;
    if (node && node.exe !== undefined) {
      state.gpuDetailCache.set(node.pid, {
        exe: node.exe, cmdline: node.cmdline, user: node.user, started: node.started,
        ram_mib: node.ram_mib, engines: node.engines,
      });
    }
    const exeVal = extra?.exe || '';
    const cmdVal = extra?.cmdline || '';
    const userVal = extra?.user || 'N/D';
    const startedVal = extra?.started || 'N/D';
    const ramVal = extra?.ram_mib || 0;
    const enginesVal = extra?.engines || {};

    const sig = node ? `${node.pid}:${node.self_dedicated_mib}:${node.tree_dedicated_mib}:${Math.round(ramVal)}:${node.descendant_count}:${exeVal.length}` : 'none';
    if (sig === state.lastGpuDetailSig) return;
    state.lastGpuDetailSig = sig;
    ui.detailStrip.innerHTML = '';
    if (!node) {
      const m = el('div', 'detail-main');
      m.appendChild(el('div', 'detail-k', 'Dettaglio processo'));
      m.appendChild(el('div', 'detail-path muted-txt', 'Nessun processo GPU attivo'));
      ui.detailStrip.appendChild(m);
      return;
    }
    const main = el('div', 'detail-main');
    main.appendChild(el('div', 'detail-k', `Selezionato · ${node.name} (PID ${node.pid} · PPID ${node.ppid})`));
    const pEl = el('div', 'detail-path', exeVal || 'Percorso non accessibile'); pEl.title = exeVal; main.appendChild(pEl);
    const cEl = el('div', 'detail-cmd', cmdVal); cEl.title = cmdVal; main.appendChild(cEl);
    ui.detailStrip.appendChild(main);

    const c2 = el('div');
    c2.appendChild(el('div', 'detail-k', 'Utente / Avvio / RAM'));
    c2.appendChild(el('div', 'detail-v', `${userVal} · ${startedVal} · ${Math.round(ramVal)} MB`));
    ui.detailStrip.appendChild(c2);

    const c3 = el('div');
    const eng = Object.entries(enginesVal).map(([k, v]) => `${k} ${Math.round(v)}%`).join(' · ');
    c3.appendChild(el('div', 'detail-k', eng ? `Motori (${eng})` : 'VRAM Propria / Albero'));
    const mv = el('div', 'detail-v', node.descendant_count > 0 ? `${fmtMib(node.self_dedicated_mib)} / ${fmtMib(node.tree_dedicated_mib)}` : fmtMib(node.self_dedicated_mib));
    mv.style.color = node.color; c3.appendChild(mv); ui.detailStrip.appendChild(c3);

    const ab = el('div', 'act-group');
    const btn = el('button', node.descendant_count > 0 ? 'act-btn tree' : 'act-btn', node.descendant_count > 0 ? `Termina Albero (${node.descendant_count + 1})` : 'Termina PID');
    btn.disabled = Boolean(node.protected);
    btn.addEventListener('click', () => openKillModal(node, node.descendant_count > 0, 'gpu'));
    ab.appendChild(btn); ui.detailStrip.appendChild(ab);
  }

  function renderGpuTab(data) {
    if (!data) return;
    state.gpuData = data;
    const gpu = data.gpu || {};
    const cfg = data.config || {};
    const procs = data.processes || [];
    const th = Number(cfg.alert_threshold_pct || 90);
    const pct = Number(gpu.pct || 0);

    const isCrit = pct >= th;
    const isWarn = !isCrit && pct >= Math.max(65, th - 15);
    ui.appShell.classList.toggle('critical', isCrit);
    ui.appShell.classList.toggle('warning', isWarn);

    ui.pressureLabel.textContent = isCrit ? 'CRITICO' : (isWarn ? 'ELEVATO' : 'NOMINALE');
    ui.pressureLabel.className = `pressure-tag ${isCrit ? 'crit' : (isWarn ? 'warn' : 'ok')}`;

    const accent = isCrit ? '#ff3d71' : (isWarn ? '#ffb800' : '#00f0ff');
    ui.gaugeOuterRing.setAttribute('stroke', isCrit ? 'rgba(255,61,113,0.34)' : (isWarn ? 'rgba(255,184,0,0.3)' : 'rgba(0,240,255,0.22)'));

    updateQuickBadges(data.quick, data.is_admin);
    syncTrayControls(cfg, data.quick?.cpu_temp_c);
    const pdhOk = gpu.pdh_status === 'ok';
    const nvmlOk = gpu.nvml_status === 'ok';
    ui.statusBadge.textContent = nvmlOk && pdhOk ? 'NVML + PDH OK' : (!nvmlOk ? 'NVML degradato' : 'PDH degradato');
    ui.statusBadge.className = `chip-badge ${nvmlOk && pdhOk ? 'ok' : 'warn'}`;

    if (document.activeElement !== ui.thresholdSelect) ui.thresholdSelect.value = String(th);
    const alertsOn = cfg.alerts_enabled !== false;
    ui.bellBtn.classList.toggle('muted', !alertsOn);

    ui.gpuNameTitle.textContent = gpu.name || 'Andamento Utilizzo VRAM';
    ui.statGpuUtil.textContent = `${gpu.gpu_util ?? '--'}%`;
    ui.statTemp.textContent = `${gpu.temp_c ?? '--'}°C`;
    ui.statTemp.style.color = (gpu.temp_c || 0) >= 82 ? '#ff3d71' : ((gpu.temp_c || 0) >= 72 ? '#ffb800' : '#38bdf8');
    ui.statPower.textContent = `${Math.round(gpu.power_w || 0)} W`;
    ui.statPowerLim.textContent = gpu.power_limit_w ? `cap ${Math.round(gpu.power_limit_w)} W` : 'cap N/D';
    ui.statFan.textContent = gpu.fan_pct != null ? `${gpu.fan_pct}%` : 'N/D';
    ui.statPstate.textContent = gpu.pstate || 'N/D';
    ui.statClocks.textContent = `Core ${gpu.clock_graphics_mhz || '--'} MHz · Mem ${gpu.clock_mem_mhz || '--'} MHz`;
    ui.statDriver.textContent = `DRV ${gpu.driver || '--'}`;

    const stats = data.stats || {};
    ui.procCountTag.textContent = `${stats.root_count || procs.length} radici · ${stats.total_proc_count || 0} totali`;
    ui.chartMeta.textContent = `Campionamento 1s · Driver ${gpu.driver || 'N/D'} · ${pdhOk ? 'NVML + Windows WDDM PDH' : 'Solo NVML'}`;

    if (!state.gpuAutoExpanded && procs.length) {
      state.gpuAutoExpanded = true;
      for (const p of procs) { if ((p.children || []).length > 0) { state.gpuExpanded.add(p.pid); break; } }
    }

    renderGauge(gpu, procs);
    renderLegend(procs);
    renderGpuChart(data.history, th, accent);
    renderGpuProcTree(gpu, procs);
    renderGpuDetail(procs);
  }

  /* ══════════════════════════════════════════════
     TAB 2: CPU & RAM
  ══════════════════════════════════════════════ */
  function renderCores(perCore) {
    const list = Array.isArray(perCore) ? perCore : [];
    while (ui.coresGrid.children.length > list.length) ui.coresGrid.removeChild(ui.coresGrid.lastChild);
    while (ui.coresGrid.children.length < list.length) {
      const i = ui.coresGrid.children.length;
      const cell = el('div', 'core-cell');
      cell.appendChild(el('div', 'core-fill'));
      cell.appendChild(el('span', 'core-idx', String(i)));
      ui.coresGrid.appendChild(cell);
    }
    list.forEach((val, idx) => {
      const pct = Math.max(0, Math.min(100, Number(val || 0)));
      const cell = ui.coresGrid.children[idx];
      cell.title = `Thread ${idx}: ${pct.toFixed(0)}%`;
      const fill = cell.firstChild;
      fill.style.height = `${Math.max(pct > 1 ? 6 : 0, pct)}%`;
      fill.style.background = pct >= 85 ? '#ff3d71' : (pct >= 55 ? '#ffb800' : '#00f0ff');
    });
  }

  function renderSysChart(history) {
    syncSysChartSize();
    updateAxisLabelText('sAx', state.sysWindowSec);
    const iw = sysChartW - PAD_L - PAD_R;
    const ih = sysChartH - PAD_T - PAD_B;
    const pts = (history && history.points) || [];

    ui.sysCpuPeak.textContent = pts.length ? `${Number(history.cpu_peak || 0).toFixed(1)}%` : '--%';
    ui.sysRamAvg.textContent = pts.length ? `${Number(history.ram_avg || 0).toFixed(1)}%` : '--%';
    ui.sysChartSamples.textContent = `${history ? history.sample_count || 0 : 0} pt`;

    if (!pts.length) {
      ui.cpuChartArea.setAttribute('d', ''); ui.cpuChartLine.setAttribute('d', '');
      ui.ramChartArea.setAttribute('d', ''); ui.ramChartLine.setAttribute('d', '');
      ui.cpuLastDot.setAttribute('opacity', '0'); ui.ramLastDot.setAttribute('opacity', '0');
      state.sysChartPts = [];
      return;
    }

    const mapped = pts.map((s, i) => ({
      x: pts.length === 1 ? PAD_L + iw : PAD_L + (i / (pts.length - 1)) * iw,
      yCpu: PAD_T + (1 - Math.max(0, Math.min(100, Number(s.cpu_pct || 0))) / 100) * ih,
      yRam: PAD_T + (1 - Math.max(0, Math.min(100, Number(s.ram_pct || 0))) / 100) * ih,
      sample: s,
    }));
    state.sysChartPts = mapped;
    const baseY = (PAD_T + ih).toFixed(1);

    const cpuLine = mapped.map((m, i) => `${i === 0 ? 'M' : 'L'}${m.x.toFixed(1)},${m.yCpu.toFixed(1)}`).join(' ');
    const ramLine = mapped.map((m, i) => `${i === 0 ? 'M' : 'L'}${m.x.toFixed(1)},${m.yRam.toFixed(1)}`).join(' ');

    ui.cpuChartLine.setAttribute('d', cpuLine);
    ui.cpuChartArea.setAttribute('d', `${cpuLine} L${mapped[mapped.length - 1].x.toFixed(1)},${baseY} L${mapped[0].x.toFixed(1)},${baseY} Z`);
    ui.ramChartLine.setAttribute('d', ramLine);
    ui.ramChartArea.setAttribute('d', `${ramLine} L${mapped[mapped.length - 1].x.toFixed(1)},${baseY} L${mapped[0].x.toFixed(1)},${baseY} Z`);

    const last = mapped[mapped.length - 1];
    ui.cpuLastDot.setAttribute('cx', last.x); ui.cpuLastDot.setAttribute('cy', last.yCpu); ui.cpuLastDot.setAttribute('opacity', '1');
    ui.ramLastDot.setAttribute('cx', last.x); ui.ramLastDot.setAttribute('cy', last.yRam); ui.ramLastDot.setAttribute('opacity', '1');
  }

  function createSysRowEl(pid) {
    const row = el('div', 'sys-proc-row');
    row.dataset.pid = String(pid);

    const nc = el('div', 'proc-name-cell');
    const chevBtn = el('button', 'chev-btn', '▸');
    chevBtn.dataset.act = 'toggle';
    const chevSpacer = el('span', 'chev-spacer');
    const sq = el('span', 'dot-sq');
    const nameTxt = el('span', 'proc-name-txt');
    const nameMain = document.createTextNode('');
    const subCnt = el('span', 'proc-sub-cnt');
    const shield = el('span', 'shield-tag', ' [protetto]');
    nameTxt.appendChild(nameMain);
    nameTxt.appendChild(subCnt);
    nameTxt.appendChild(shield);
    nc.appendChild(chevBtn);
    nc.appendChild(chevSpacer);
    nc.appendChild(sq);
    nc.appendChild(nameTxt);
    row.appendChild(nc);

    const pidEl = el('div', 'mono muted-txt', String(pid));
    row.appendChild(pidEl);
    const thrEl = el('div', 'mono muted-txt');
    row.appendChild(thrEl);

    const bc = el('div', 'bar-cell');
    const bg = el('div', 'mini-bar-bg');
    const barFill = el('div', 'mini-bar-fill');
    bg.appendChild(barFill);
    bc.appendChild(bg);
    const ramVal = el('span', 'mono vram-val');
    bc.appendChild(ramVal);
    row.appendChild(bc);

    const cpuEl = el('div', 'mono');
    row.appendChild(cpuEl);

    const userEl = el('div', 'mono muted-txt ellipsis');
    row.appendChild(userEl);

    const acts = el('div', 'act-group');
    const closeBtn = el('button', 'act-btn', 'Chiudi');
    closeBtn.dataset.act = 'kill';
    const treeBtn = el('button', 'act-btn tree', 'Albero');
    treeBtn.dataset.act = 'tree';
    acts.appendChild(closeBtn);
    acts.appendChild(treeBtn);
    row.appendChild(acts);

    return {
      row, chevBtn, chevSpacer, sq, nameTxt, nameMain, subCnt, shield,
      thrEl, barFill, ramVal, cpuEl, userEl, closeBtn, treeBtn,
    };
  }

  function updateSysRowEl(ref, node, depth, hasKids, isOpen, totalRamMib) {
    const cls = `sys-proc-row${depth > 0 ? ' child' : ''}${node.pid === state.sysSelectedPid ? ' selected' : ''}`;
    if (ref.row.className !== cls) ref.row.className = cls;
    if (depth > 0) {
      ref.row.style.paddingLeft = `${10 + depth * 22}px`;
      ref.row.style.setProperty('--guide-left', `${depth * 22 - 4}px`);
    } else if (ref.row.style.paddingLeft) {
      ref.row.style.paddingLeft = '';
    }

    ref.chevBtn.hidden = !hasKids;
    ref.chevSpacer.hidden = hasKids;
    if (hasKids) {
      const ch = isOpen ? '▾' : '▸';
      if (ref.chevBtn.textContent !== ch) ref.chevBtn.textContent = ch;
    }

    if (ref.sq.style.background !== node.color) ref.sq.style.background = node.color;
    if (ref.nameMain.nodeValue !== node.name) ref.nameMain.nodeValue = node.name;
    const subStr = node.descendant_count > 0 ? ` (${node.descendant_count} figli)` : '';
    if (ref.subCnt.textContent !== subStr) ref.subCnt.textContent = subStr;
    ref.shield.hidden = !node.protected;
    const tip = `${node.name} (PID ${node.pid})`;
    if (ref.nameTxt.title !== tip) ref.nameTxt.title = tip;

    const thrStr = String(node.threads || '—');
    if (ref.thrEl.textContent !== thrStr) ref.thrEl.textContent = thrStr;

    const pctW = `${Math.max(node.tree_ram_mib > 0 ? 2 : 0, Math.min(100, (node.tree_ram_mib / totalRamMib) * 100)).toFixed(1)}%`;
    if (ref.barFill.style.width !== pctW) ref.barFill.style.width = pctW;
    const barCol = node.protected ? '#64748b' : '#a855f7';
    if (ref.barFill.style.background !== barCol) ref.barFill.style.background = barCol;

    const ramStr = fmtShortMem(node.tree_ram_mib);
    if (ref.ramVal.textContent !== ramStr) ref.ramVal.textContent = ramStr;

    const cpuStr = node.tree_cpu_pct >= 0.1 ? `${node.tree_cpu_pct.toFixed(1)}%` : '0.0%';
    if (ref.cpuEl.textContent !== cpuStr) ref.cpuEl.textContent = cpuStr;
    const cpuCol = node.tree_cpu_pct >= 20 ? '#ff85a5' : (node.tree_cpu_pct >= 5 ? '#67e8f9' : '');
    if (ref.cpuEl.style.color !== cpuCol) ref.cpuEl.style.color = cpuCol;

    const uStr = node.user || 'N/D';
    if (ref.userEl.textContent !== uStr) {
      ref.userEl.textContent = uStr;
      ref.userEl.title = uStr;
    }

    ref.closeBtn.disabled = Boolean(node.protected);
    ref.treeBtn.hidden = !(node.descendant_count > 0);
    ref.treeBtn.disabled = Boolean(node.protected);
  }

  function selectSysPid(pid) {
    state.sysSelectedPid = pid;
    if (!state.sysData) return;
    const procs = state.sysData.processes || [];
    const node = findNodeByPid(procs, pid);
    if (node && node.exe === undefined && !state.sysDetailCache.has(pid)) {
      requestProcessDetail(pid, 'sys');
    }
    state.lastSysProcSig = '';
    state.lastSysDetailSig = '';
    renderSysProcTree(state.sysData.system, procs);
    renderSysDetail(procs);
  }

  function renderSysProcTree(sys, procs) {
    const totalRamMib = Math.max(1, Number(sys.ram_total_mib || 0));
    const q = state.sysSearch.trim().toLowerCase();
    const flt = state.sysFilter;
    const isFiltering = q.length > 0 || flt !== 'ALL';

    const sorter = (a, b) => {
      if (state.sysSortBy === 'name') return a.name.localeCompare(b.name);
      if (state.sysSortBy === 'pid') return a.pid - b.pid;
      if (state.sysSortBy === 'cpu') return (b.tree_cpu_pct - a.tree_cpu_pct) || (b.tree_ram_mib - a.tree_ram_mib);
      return (b.tree_ram_mib - a.tree_ram_mib) || (b.tree_cpu_pct - a.tree_cpu_pct);
    };

    // Trees arrive pre-filtered and pre-sorted from Python; walk respecting expand state.
    const rows = [];
    function walk(entries, depth) {
      const ordered = depth === 0 ? entries : [...entries].sort(sorter);
      for (const n of ordered) {
        const kids = n.children || [];
        const hasKids = kids.length > 0;
        const open = (isFiltering && hasKids) || state.sysExpanded.has(n.pid);
        rows.push({ node: n, depth, hasKids, isOpen: open });
        if (hasKids && open) walk(kids, depth + 1);
      }
    }
    walk(procs, 0);

    const displayRows = (!q && rows.length > 160) ? rows.slice(0, 160) : rows;
    const sig = displayRows.map(r => `${r.node.pid}:${r.depth}:${r.isOpen ? 1 : 0}:${Math.round(r.node.tree_ram_mib)}:${r.node.tree_cpu_pct}:${r.node.pid === state.sysSelectedPid ? 1 : 0}`).join('|') +
      `::${q}::${flt}::${state.sysSortBy}`;
    if (sig === state.lastSysProcSig) return;
    state.lastSysProcSig = sig;

    state.sysNodeMap.clear();
    if (!displayRows.length) {
      state.sysRowEls.clear();
      ui.sysProcList.innerHTML = '';
      ui.sysProcList.appendChild(el('div', 'empty-state', isFiltering ? 'Nessun processo corrisponde ai filtri.' : 'Raccolta processi in corso...'));
      return;
    }

    if (ui.sysProcList.firstElementChild && ui.sysProcList.firstElementChild.classList.contains('empty-state')) {
      ui.sysProcList.innerHTML = '';
    }

    const activePids = new Set();
    for (let i = 0; i < displayRows.length; i++) {
      const { node, depth, hasKids, isOpen } = displayRows[i];
      activePids.add(node.pid);
      state.sysNodeMap.set(node.pid, node);
      let ref = state.sysRowEls.get(node.pid);
      if (!ref) {
        ref = createSysRowEl(node.pid);
        state.sysRowEls.set(node.pid, ref);
      }
      updateSysRowEl(ref, node, depth, hasKids, isOpen, totalRamMib);
      const curAtIndex = ui.sysProcList.children[i];
      if (curAtIndex !== ref.row) {
        ui.sysProcList.insertBefore(ref.row, curAtIndex || null);
      }
    }

    for (const [pid, ref] of state.sysRowEls.entries()) {
      if (!activePids.has(pid)) {
        if (ref.row.parentNode === ui.sysProcList) ui.sysProcList.removeChild(ref.row);
        state.sysRowEls.delete(pid);
      }
    }
  }

  function renderSysDetail(procs) {
    const node = state.sysSelectedPid != null ? findNodeByPid(procs, state.sysSelectedPid) : (procs[0] || null);
    if (node) state.sysSelectedPid = node.pid;
    const extra = node ? (node.exe !== undefined ? node : state.sysDetailCache.get(node.pid)) : null;
    if (node && node.exe !== undefined) {
      state.sysDetailCache.set(node.pid, {
        exe: node.exe, cmdline: node.cmdline, user: node.user, started: node.started,
      });
    }
    const exeVal = extra?.exe || '';
    const cmdVal = extra?.cmdline || '';
    const startedVal = extra?.started || 'N/D';
    const userVal = extra?.user || node?.user || 'N/D';

    const sig = node ? `${node.pid}:${Math.round(node.tree_ram_mib)}:${node.tree_cpu_pct}:${node.descendant_count}:${exeVal.length}` : 'none';
    if (sig === state.lastSysDetailSig) return;
    state.lastSysDetailSig = sig;
    ui.sysDetailStrip.innerHTML = '';
    if (!node) {
      const m = el('div', 'detail-main');
      m.appendChild(el('div', 'detail-k', 'Dettaglio processo'));
      m.appendChild(el('div', 'detail-path muted-txt', 'Nessun processo selezionato'));
      ui.sysDetailStrip.appendChild(m);
      return;
    }

    const main = el('div', 'detail-main');
    main.appendChild(el('div', 'detail-k', `Selezionato · ${node.name} (PID ${node.pid} · PPID ${node.ppid})`));
    const pEl = el('div', 'detail-path', exeVal || 'Percorso non accessibile'); pEl.title = exeVal; main.appendChild(pEl);
    const cEl = el('div', 'detail-cmd', cmdVal); cEl.title = cmdVal; main.appendChild(cEl);
    ui.sysDetailStrip.appendChild(main);

    const c2 = el('div');
    c2.appendChild(el('div', 'detail-k', 'Utente / Avvio / Thread'));
    c2.appendChild(el('div', 'detail-v', `${userVal} · ${startedVal} · ${node.threads || 0} thr`));
    ui.sysDetailStrip.appendChild(c2);

    const c3 = el('div');
    c3.appendChild(el('div', 'detail-k', 'RAM / CPU (Propria / Albero)'));
    const mv = el('div', 'detail-v', node.descendant_count > 0
      ? `${fmtShortMem(node.self_ram_mib)}/${fmtShortMem(node.tree_ram_mib)} · ${node.tree_cpu_pct.toFixed(1)}%`
      : `${fmtMib(node.self_ram_mib)} · ${node.self_cpu_pct.toFixed(1)}%`);
    mv.style.color = '#d8b4fe'; c3.appendChild(mv); ui.sysDetailStrip.appendChild(c3);

    const ab = el('div', 'act-group');
    const btn = el('button', node.descendant_count > 0 ? 'act-btn tree' : 'act-btn', node.descendant_count > 0 ? `Termina Albero (${node.descendant_count + 1})` : 'Termina PID');
    btn.disabled = Boolean(node.protected);
    btn.addEventListener('click', () => openKillModal(node, node.descendant_count > 0, 'sys'));
    ab.appendChild(btn); ui.sysDetailStrip.appendChild(ab);
  }

  function renderSysTab(data) {
    if (!data) return;
    state.sysData = data;
    const s = data.system || {};
    const procs = data.processes || [];
    updateQuickBadges(data.quick, data.is_admin);
    if (data.config) syncTrayControls(data.config, s.cpu_temp_c);

    const circ = 2 * Math.PI * 54;
    const cpuPct = Math.max(0, Math.min(100, Number(s.cpu_pct || 0)));
    const ramPct = Math.max(0, Math.min(100, Number(s.ram_pct || 0)));
    ui.cpuArc.setAttribute('stroke-dasharray', `${(cpuPct / 100) * circ} ${circ}`);
    ui.cpuArc.setAttribute('stroke', cpuPct >= 85 ? '#ff3d71' : (cpuPct >= 65 ? '#ffb800' : '#00f0ff'));
    ui.ramArc.setAttribute('stroke-dasharray', `${(ramPct / 100) * circ} ${circ}`);
    ui.ramArc.setAttribute('stroke', ramPct >= 90 ? '#ff3d71' : (ramPct >= 75 ? '#ffb800' : '#a855f7'));

    ui.cpuPctVal.textContent = `${Math.round(cpuPct)}%`;
    ui.cpuClockCenter.textContent = fmtGhz(s.cpu_clock_mhz);
    ui.ramPctVal.textContent = `${Math.round(ramPct)}%`;
    ui.ramSpeedCenter.textContent = s.ram_speed_mhz ? `${s.ram_speed_mhz} MT/s` : 'RAM';

    ui.sysCpuCoresTag.textContent = `${s.cpu_cores || '--'}C / ${s.cpu_threads || '--'}T`;
    ui.sysCpuName.textContent = s.cpu_name || 'CPU & RAM in Tempo Reale';
    ui.statCpuClock.textContent = fmtGhz(s.cpu_clock_mhz);
    const tempTxt = s.cpu_temp_c != null ? ` · ${Math.round(s.cpu_temp_c)}°C` : '';
    ui.statCpuBase.textContent = s.cpu_base_mhz ? `base ${fmtGhz(s.cpu_base_mhz)}${tempTxt}` : `base --${tempTxt}`;
    ui.statRamUsed.textContent = s.ram_total_mib ? fmtGb1(s.ram_used_mib) : '-- GB';
    ui.statRamFree.textContent = s.ram_total_mib ? `libera ${fmtGb1(s.ram_avail_mib)} / ${fmtGb1(s.ram_total_mib)}` : 'libera --';
    ui.statRamClock.textContent = s.ram_speed_mhz ? `${s.ram_speed_mhz} MT/s` : 'N/D';
    ui.statRamDimms.textContent = s.ram_dimm_summary || '--';
    ui.statSwap.textContent = s.swap_total_mib ? `${fmtGb1(s.swap_used_mib)} / ${fmtGb1(s.swap_total_mib)}` : 'N/D';
    ui.statUptime.textContent = fmtUptime(s.uptime_sec);
    ui.sysProcTotalTag.textContent = `${s.process_count || 0} proc`;

    const stats = data.stats || {};
    ui.sysProcCountTag.textContent = `${stats.root_count || procs.length} radici · ${stats.total_proc_count || 0} totali`;

    renderCores(s.cpu_per_core);
    renderSysChart(data.history);
    renderSysProcTree(s, procs);
    renderSysDetail(procs);
  }

  /* ══════════════════════════════════════════════
     TAB 3: STARTUP PROGRAMS
  ══════════════════════════════════════════════ */
  function sourceBadgeClass(src) {
    if (src === 'HKCU') return 't-hkcu';
    if (src === 'HKLM' || src === 'HKLM32') return 't-hklm';
    return 't-folder';
  }

  function renderStartupDetail(items) {
    const item = items.find(i => i.id === state.stSelectedId) || items[0] || null;
    if (item) state.stSelectedId = item.id;
    ui.stDetailStrip.innerHTML = '';
    if (!item) {
      const m = el('div', 'detail-main');
      m.appendChild(el('div', 'detail-k', 'Dettaglio avvio'));
      m.appendChild(el('div', 'detail-path muted-txt', 'Nessuna voce selezionata'));
      ui.stDetailStrip.appendChild(m);
      return;
    }

    const main = el('div', 'detail-main');
    main.appendChild(el('div', 'detail-k', `${item.name} · ${item.source}`));
    const p = el('div', 'detail-path', item.location); p.title = item.location; main.appendChild(p);
    const c = el('div', 'detail-cmd', item.command); c.title = item.command; main.appendChild(c);
    ui.stDetailStrip.appendChild(main);

    const c2 = el('div');
    c2.appendChild(el('div', 'detail-k', 'Stato'));
    c2.appendChild(el('div', 'detail-v', item.enabled ? 'Attivo' : (item.disabled_at ? `Disatt. (${item.disabled_at})` : 'Disabilitato')));
    ui.stDetailStrip.appendChild(c2);

    const c3 = el('div');
    c3.appendChild(el('div', 'detail-k', 'Privilegi'));
    c3.appendChild(el('div', 'detail-v', item.requires_admin ? 'Richiede Admin' : 'Utente'));
    ui.stDetailStrip.appendChild(c3);

    const ab = el('div', 'act-group');
    const btn = el('button', item.enabled ? 'act-btn tree' : 'act-btn safe', item.enabled ? 'Disattiva' : 'Attiva');
    btn.addEventListener('click', () => handleToggleStartup(item));
    ab.appendChild(btn);
    const delBtn = el('button', 'act-btn', 'Rimuovi');
    delBtn.addEventListener('click', () => openRemoveStartupModal(item));
    ab.appendChild(delBtn);
    ui.stDetailStrip.appendChild(ab);
  }

  function renderStartupTab(data) {
    if (!data) return;
    state.stData = data;
    const items = data.items || [];
    const st = data.stats || {};
    ui.stTotal.textContent = String(st.total ?? items.length);
    ui.stEnabled.textContent = String(st.enabled ?? 0);
    ui.stDisabled.textContent = String(st.disabled ?? 0);
    ui.stRegistry.textContent = String(st.registry ?? 0);
    ui.stFolder.textContent = String(st.folder ?? 0);
    ui.tabBadgeStartup.textContent = `${st.enabled ?? 0}/${st.total ?? items.length}`;
    updateQuickBadges(null, data.is_admin);
    if (data.config) syncTrayControls(data.config);

    const q = state.stSearch.trim().toLowerCase();
    const flt = state.stFilter;
    let filtered = items.filter((item) => {
      const fOk =
        flt === 'ALL' ||
        (flt === 'ENABLED' && item.enabled) ||
        (flt === 'DISABLED' && !item.enabled) ||
        (flt === 'REGISTRY' && item.source_kind === 'registry') ||
        (flt === 'FOLDER' && item.source_kind === 'folder');
      const tOk = !q ||
        item.name.toLowerCase().includes(q) ||
        item.command.toLowerCase().includes(q) ||
        item.source.toLowerCase().includes(q) ||
        item.location.toLowerCase().includes(q);
      return fOk && tOk;
    });

    filtered.sort((a, b) => {
      if (state.stSortBy === 'name') return a.name.localeCompare(b.name);
      if (state.stSortBy === 'source') return a.source.localeCompare(b.source) || a.name.localeCompare(b.name);
      return (a.enabled === b.enabled ? 0 : (a.enabled ? -1 : 1)) || a.name.localeCompare(b.name);
    });

    ui.stList.innerHTML = '';
    if (!filtered.length) {
      ui.stList.appendChild(el('div', 'empty-state', 'Nessun programma di avvio corrisponde ai filtri.'));
      renderStartupDetail([]);
      return;
    }

    for (const item of filtered) {
      const row = el('div', `st-row${item.enabled ? '' : ' disabled'}${item.id === state.stSelectedId ? ' selected' : ''}`);
      const nameCell = el('div', 'proc-name-cell');
      const sq = el('span', 'dot-sq'); sq.style.background = item.enabled ? '#00ff9c' : '#64748b'; nameCell.appendChild(sq);
      const txt = el('span', 'proc-name-txt', item.name);
      txt.title = item.name;
      if (item.file_exists === false) txt.appendChild(el('span', 'warn-tag', 'file mancante'));
      if (item.requires_admin) txt.appendChild(el('span', 'warn-tag', 'Admin'));
      nameCell.appendChild(txt);
      row.appendChild(nameCell);

      const sCell = el('div'); sCell.appendChild(el('span', `type-badge ${sourceBadgeClass(item.source)}`, item.source)); row.appendChild(sCell);

      const cmdCell = el('div', 'mono muted-txt ellipsis', item.command);
      cmdCell.title = item.command;
      row.appendChild(cmdCell);

      row.appendChild(el('div', `st-status-pill ${item.enabled ? 'on' : 'off'}`, item.enabled ? 'Attivo' : 'Disabilitato'));

      const swWrap = el('div', 'act-group');
      const sw = el('button', `switch${item.enabled ? ' on' : ''}`);
      sw.title = item.enabled ? `Disattiva ${item.name} all'avvio` : `Attiva ${item.name} all'avvio`;
      sw.setAttribute('aria-label', sw.title);
      sw.addEventListener('click', (ev) => {
        ev.stopPropagation();
        handleToggleStartup(item);
      });
      swWrap.appendChild(sw);
      const rmBtn = el('button', 'icon-trash', '✕');
      rmBtn.title = `Rimuovi ${item.name} dall'avvio automatico`;
      rmBtn.setAttribute('aria-label', rmBtn.title);
      rmBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        openRemoveStartupModal(item);
      });
      swWrap.appendChild(rmBtn);
      row.appendChild(swWrap);

      row.addEventListener('click', () => {
        state.stSelectedId = item.id;
        renderStartupTab(state.stData);
      });
      ui.stList.appendChild(row);
    }

    renderStartupDetail(filtered);
  }

  async function handleToggleStartup(item) {
    if (!window.pywebview?.api) return;
    const nextEnabled = !item.enabled;
    try {
      const res = await window.pywebview.api.toggle_startup_item(item.id, nextEnabled);
      showToast(res.message || 'Aggiornato', res.ok ? 'success' : 'error');
      if (res.items) {
        renderStartupTab({ items: res.items, stats: res.stats, config: state.config, is_admin: state.stData?.is_admin });
      }
    } catch (err) {
      showToast(`Errore: ${err}`, 'error');
    }
  }

  function updateAddStartupPreview() {
    const rawPath = ui.addStPath.value.trim().replace(/^"|"$/g, '');
    const args = ui.addStArgs.value.trim();
    if (!rawPath) {
      ui.addStPreview.textContent = 'Anteprima comando: —';
      return;
    }
    const isVbs = rawPath.toLowerCase().endsWith('.vbs');
    const cmd = `${isVbs ? 'wscript.exe ' : ''}"${rawPath}"${args ? ' ' + args : ''}`;
    ui.addStPreview.textContent = `Anteprima: ${cmd}`;
  }

  async function openAddStartupModal(prefillSelf = false) {
    ui.addStName.value = '';
    ui.addStPath.value = '';
    ui.addStArgs.value = '';
    ui.addStScope.value = 'user';
    if (prefillSelf && window.pywebview?.api) {
      try {
        const info = await window.pywebview.api.get_self_launch_info();
        ui.addStName.value = info.name || 'VRAM Pulse';
        ui.addStPath.value = info.path || '';
        ui.addStArgs.value = info.args || '';
      } catch (err) {
        console.error(err);
      }
    }
    updateAddStartupPreview();
    ui.addStartupModal.hidden = false;
    ui.addStName.focus();
  }

  function closeAddStartupModal() {
    ui.addStartupModal.hidden = true;
  }

  async function submitAddStartup() {
    if (!window.pywebview?.api) return;
    const name = ui.addStName.value.trim();
    const path = ui.addStPath.value.trim();
    const args = ui.addStArgs.value.trim();
    const scope = ui.addStScope.value;
    ui.addStConfirmBtn.disabled = true;
    try {
      const res = await window.pywebview.api.add_startup_item(name, path, args, scope);
      showToast(res.message || 'Operazione completata', res.ok ? 'success' : 'error');
      if (res.items) {
        if (res.created_id) state.stSelectedId = res.created_id;
        renderStartupTab({ items: res.items, stats: res.stats, config: state.config, is_admin: state.stData?.is_admin });
      }
      if (res.ok) closeAddStartupModal();
    } catch (err) {
      showToast(`Errore: ${err}`, 'error');
    } finally {
      ui.addStConfirmBtn.disabled = false;
    }
  }

  function openRemoveStartupModal(item) {
    if (!item) return;
    state.pendingKill = { mode: 'remove_startup', item };
    ui.modalTitle.textContent = `Rimuovere ${item.name} dall'avvio?`;
    ui.modalDesc.textContent = item.source_kind === 'folder'
      ? `Il file nella cartella di avvio (${item.source}) verrà eliminato definitivamente.`
      : `La voce verrà eliminata dal registro (${item.location}). Se preferisci solo sospenderla temporaneamente, usa l'interruttore Attivo/Disabilitato.`;
    ui.modalList.innerHTML = '';
    ui.modalList.appendChild(el('div', '', `● ${item.name} — ${item.command}`));
    ui.modalWarn.hidden = !item.requires_admin;
    if (item.requires_admin) {
      ui.modalWarn.textContent = 'Questa voce è di sistema: potrebbe richiedere privilegi Amministratore.';
    }
    ui.forceKillCheck.parentElement.style.display = 'none';
    ui.modalConfirmBtn.textContent = 'Rimuovi';
    ui.confirmModal.hidden = false;
  }

  /* ══════════════════════════════════════════════
     SHARED KILL MODAL & POLLING
  ══════════════════════════════════════════════ */
  function flattenSubtree(node, depth = 0) {
    const out = [{ node, depth }];
    for (const c of (node.children || [])) out.push(...flattenSubtree(c, depth + 1));
    return out;
  }

  function openKillModal(node, isTree, source) {
    if (!node || node.protected) return;
    state.pendingKill = { node, isTree, source };
    const entries = isTree ? flattenSubtree(node, 0) : [{ node, depth: 0 }];
    const isGpu = source === 'gpu';
    const estMib = isGpu
      ? (isTree ? node.tree_dedicated_mib : node.self_dedicated_mib)
      : (isTree ? node.tree_ram_mib : node.self_ram_mib);
    const metric = isGpu ? 'VRAM' : 'RAM';

    ui.modalTitle.textContent = isTree
      ? `Terminare l'albero di ${node.name}?`
      : `Terminare ${node.name} (PID ${node.pid})?`;
    ui.modalDesc.textContent = isTree
      ? `Verranno terminati bottom-up (prima i figli, poi il padre) ${entries.length} processi, liberando circa ${fmtGb(estMib)} di ${metric}.`
      : `Verrà terminato solo il processo PID ${node.pid} (${metric} stimata: ${fmtMib(estMib)}).`;

    ui.modalList.innerHTML = '';
    for (const e of entries) {
      const mib = isGpu ? e.node.self_dedicated_mib : e.node.self_ram_mib;
      const prefix = e.depth === 0 ? '● ' : `${'  '.repeat(e.depth)}└ `;
      ui.modalList.appendChild(el('div', '', `${prefix}${e.node.name} (PID ${e.node.pid}) — ${fmtMib(mib)}${e.node.protected ? ' [PROTETTO]' : ''}`));
    }

    if (isTree && node.tree_has_protected) {
      ui.modalWarn.hidden = false;
      ui.modalWarn.textContent = 'Attenzione: uno o più processi figli sono protetti dal sistema e verranno saltati.';
    } else {
      ui.modalWarn.hidden = true;
    }

    ui.forceKillCheck.parentElement.style.display = '';
    ui.modalConfirmBtn.textContent = 'Termina';
    ui.forceKillCheck.checked = false;
    ui.confirmModal.hidden = false;
  }

  function closeKillModal() {
    ui.confirmModal.hidden = true;
    ui.forceKillCheck.parentElement.style.display = '';
    ui.modalConfirmBtn.textContent = 'Termina';
    state.pendingKill = null;
  }

  async function executeKill() {
    const req = state.pendingKill;
    if (!req || !window.pywebview?.api) return;
    ui.modalConfirmBtn.disabled = true;
    try {
      if (req.mode === 'remove_startup') {
        const res = await window.pywebview.api.remove_startup_item(req.item.id);
        closeKillModal();
        showToast(res.message || 'Operazione completata', res.ok ? 'success' : 'error');
        if (res.items) {
          renderStartupTab({ items: res.items, stats: res.stats, config: state.config, is_admin: state.stData?.is_admin });
        }
        return;
      }
      const force = ui.forceKillCheck.checked;
      const isGpu = req.source === 'gpu';
      const estMib = isGpu
        ? (req.isTree ? req.node.tree_dedicated_mib : req.node.self_dedicated_mib)
        : (req.isTree ? req.node.tree_ram_mib : req.node.self_ram_mib);
      const res = req.isTree
        ? await window.pywebview.api.terminate_process_tree(req.node.pid, force, estMib)
        : await window.pywebview.api.terminate_pid(req.node.pid, force, estMib);
      closeKillModal();
      showToast(res.message || 'Operazione completata', res.ok ? 'success' : 'error');
      await pollActiveTab(true);
    } catch (err) {
      showToast(`Errore: ${err}`, 'error');
    } finally {
      ui.modalConfirmBtn.disabled = false;
    }
  }

  function isPollingActive() {
    return state.windowVisible && !document.hidden && (state.activeTab === 'gpu' || state.activeTab === 'sys');
  }

  function stopPolling() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function scheduleNextPoll() {
    stopPolling();
    if (!isPollingActive()) return;
    const delayMs = state.activeTab === 'sys' ? 2000 : 1000;
    state.pollTimer = setTimeout(async () => {
      state.pollTimer = null;
      await pollActiveTab();
      scheduleNextPoll();
    }, delayMs);
  }

  async function fetchGpu(force = false) {
    if (!window.pywebview?.api) return;
    const seqArg = force ? -1 : state.gpuSeq;
    const data = await window.pywebview.api.get_state(
      state.gpuWindowSec, state.gpuSelectedPid, seqArg, state.gpuSearch
    );
    if (!data || data.unchanged) return;
    if (data.seq !== undefined) state.gpuSeq = data.seq;
    renderGpuTab(data);
  }

  async function fetchSys(force = false) {
    if (!window.pywebview?.api) return;
    const seqArg = force ? -1 : state.sysSeq;
    const data = await window.pywebview.api.get_system_state(
      state.sysWindowSec,
      state.sysSearch,
      state.sysFilter,
      state.sysSortBy,
      state.sysSelectedPid,
      seqArg
    );
    if (!data || data.unchanged) return;
    if (data.seq !== undefined) state.sysSeq = data.seq;
    renderSysTab(data);
  }

  async function fetchStartup() {
    if (!window.pywebview?.api) return;
    const data = await window.pywebview.api.get_startup_items();
    renderStartupTab(data);
  }

  async function pollActiveTab(force = false) {
    if (!window.pywebview?.api || state.pollInFlight) return;
    if (!force && !isPollingActive()) return;
    state.pollInFlight = true;
    try {
      if (state.activeTab === 'gpu') await fetchGpu(force);
      else if (state.activeTab === 'sys') await fetchSys(force);
    } catch (err) {
      console.error('poll failed', err);
    } finally {
      state.pollInFlight = false;
    }
  }

  window.__vramPulseSetVisible = (visible) => {
    const next = Boolean(visible);
    const changed = next !== state.windowVisible;
    state.windowVisible = next;
    if (!next) {
      stopPolling();
    } else if (changed || !state.pollTimer) {
      state.gpuSeq = -1;
      state.sysSeq = -1;
      pollActiveTab(true).then(() => scheduleNextPoll());
    }
  };

  async function switchTab(tab) {
    if (!['gpu', 'sys', 'startup'].includes(tab)) return;
    state.activeTab = tab;
    stopPolling();
    document.querySelectorAll('.hud-tab').forEach((b) => {
      const on = b.dataset.tab === tab;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    ui.tabGpu.classList.toggle('active', tab === 'gpu');
    ui.tabSys.classList.toggle('active', tab === 'sys');
    ui.tabStartup.classList.toggle('active', tab === 'startup');
    ui.exportWrap.style.display = tab === 'gpu' ? '' : 'none';

    if (tab !== 'gpu') {
      ui.appShell.classList.remove('critical', 'warning');
    }

    if (window.pywebview?.api) {
      await window.pywebview.api.set_active_tab(tab);
      if (tab === 'gpu') {
        state.gpuSeq = -1;
        await fetchGpu(true);
      } else if (tab === 'sys') {
        state.sysSeq = -1;
        await fetchSys(true);
      } else {
        await fetchStartup();
      }
      scheduleNextPoll();
    }
  }

  function collectExpandable(nodes, out) {
    for (const n of nodes) {
      if ((n.children || []).length > 0) {
        out.add(n.pid);
        collectExpandable(n.children, out);
      }
    }
  }

  function bindEvents() {
    // Delegated clicks for GPU and System process trees (avoids per-row closure churn)
    ui.procList.addEventListener('click', (ev) => {
      const row = ev.target.closest('.proc-row');
      if (!row) return;
      const pid = Number(row.dataset.pid);
      const node = state.gpuNodeMap.get(pid);
      if (!node) return;
      const actBtn = ev.target.closest('[data-act]');
      if (actBtn) {
        ev.stopPropagation();
        const act = actBtn.dataset.act;
        if (act === 'toggle') {
          if (state.gpuExpanded.has(pid)) state.gpuExpanded.delete(pid);
          else state.gpuExpanded.add(pid);
          state.lastGpuProcSig = '';
          if (state.gpuData) renderGpuProcTree(state.gpuData.gpu, state.gpuData.processes);
        } else if (act === 'kill' && !actBtn.disabled) {
          openKillModal(node, false, 'gpu');
        } else if (act === 'tree' && !actBtn.disabled) {
          openKillModal(node, true, 'gpu');
        }
        return;
      }
      selectGpuPid(pid);
    });

    ui.sysProcList.addEventListener('click', (ev) => {
      const row = ev.target.closest('.sys-proc-row');
      if (!row) return;
      const pid = Number(row.dataset.pid);
      const node = state.sysNodeMap.get(pid);
      if (!node) return;
      const actBtn = ev.target.closest('[data-act]');
      if (actBtn) {
        ev.stopPropagation();
        const act = actBtn.dataset.act;
        if (act === 'toggle') {
          if (state.sysExpanded.has(pid)) state.sysExpanded.delete(pid);
          else state.sysExpanded.add(pid);
          state.lastSysProcSig = '';
          if (state.sysData) renderSysProcTree(state.sysData.system, state.sysData.processes);
        } else if (act === 'kill' && !actBtn.disabled) {
          openKillModal(node, false, 'sys');
        } else if (act === 'tree' && !actBtn.disabled) {
          openKillModal(node, true, 'sys');
        }
        return;
      }
      selectSysPid(pid);
    });

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        stopPolling();
      } else if (state.windowVisible) {
        state.gpuSeq = -1;
        state.sysSeq = -1;
        pollActiveTab(true).then(() => scheduleNextPoll());
      }
    });

    // Tabs
    document.querySelectorAll('.hud-tab').forEach((btn) => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    // Chart time windows
    document.querySelectorAll('.pill-group').forEach((grp) => {
      const kind = grp.dataset.group;
      grp.querySelectorAll('.pill-opt').forEach((btn) => {
        btn.addEventListener('click', () => {
          grp.querySelectorAll('.pill-opt').forEach((b) => b.classList.remove('active'));
          btn.classList.add('active');
          const win = Number(btn.dataset.win || 60);
          if (kind === 'gpu') { state.gpuWindowSec = win; fetchGpu(true); }
          else { state.sysWindowSec = win; fetchSys(true); }
        });
      });
    });

    // GPU filters (search runs server-side so cmdline/exe search works with slim IPC)
    ui.searchInput.addEventListener('input', () => {
      state.gpuSearch = ui.searchInput.value;
      ui.clearSearchBtn.hidden = !state.gpuSearch;
      clearTimeout(state.gpuSearchTimer);
      state.gpuSearchTimer = setTimeout(() => {
        state.lastGpuProcSig = '';
        fetchGpu(true);
      }, 150);
    });
    ui.clearSearchBtn.addEventListener('click', () => {
      ui.searchInput.value = ''; state.gpuSearch = ''; ui.clearSearchBtn.hidden = true; state.lastGpuProcSig = '';
      fetchGpu(true);
      ui.searchInput.focus();
    });
    ui.filterChips.addEventListener('click', (e) => {
      const b = e.target.closest('.filter-chip'); if (!b) return;
      ui.filterChips.querySelectorAll('.filter-chip').forEach(x => x.classList.remove('active'));
      b.classList.add('active'); state.gpuApiFilter = b.dataset.api || 'ALL'; state.lastGpuProcSig = '';
      if (state.gpuData) renderGpuProcTree(state.gpuData.gpu, state.gpuData.processes);
    });
    ui.sortSelect.addEventListener('change', () => {
      state.gpuSortBy = ui.sortSelect.value; state.lastGpuProcSig = '';
      if (state.gpuData) renderGpuProcTree(state.gpuData.gpu, state.gpuData.processes);
    });
    ui.expandAllBtn.addEventListener('click', () => {
      if (state.gpuData) collectExpandable(state.gpuData.processes || [], state.gpuExpanded);
      state.lastGpuProcSig = ''; if (state.gpuData) renderGpuProcTree(state.gpuData.gpu, state.gpuData.processes);
    });
    ui.collapseAllBtn.addEventListener('click', () => {
      state.gpuExpanded.clear(); state.lastGpuProcSig = '';
      if (state.gpuData) renderGpuProcTree(state.gpuData.gpu, state.gpuData.processes);
    });

    // Sys filters (filtered/sorted server-side so cmdline search works with slim IPC)
    ui.sysSearchInput.addEventListener('input', () => {
      state.sysSearch = ui.sysSearchInput.value;
      ui.sysClearSearchBtn.hidden = !state.sysSearch;
      clearTimeout(state.sysSearchTimer);
      state.sysSearchTimer = setTimeout(() => {
        state.lastSysProcSig = '';
        fetchSys(true);
      }, 150);
    });
    ui.sysClearSearchBtn.addEventListener('click', () => {
      ui.sysSearchInput.value = ''; state.sysSearch = ''; ui.sysClearSearchBtn.hidden = true; state.lastSysProcSig = '';
      fetchSys(true);
      ui.sysSearchInput.focus();
    });
    ui.sysFilterChips.addEventListener('click', (e) => {
      const b = e.target.closest('.filter-chip'); if (!b) return;
      ui.sysFilterChips.querySelectorAll('.filter-chip').forEach(x => x.classList.remove('active'));
      b.classList.add('active'); state.sysFilter = b.dataset.filter || 'ALL'; state.lastSysProcSig = '';
      fetchSys(true);
    });
    ui.sysSortSelect.addEventListener('change', () => {
      state.sysSortBy = ui.sysSortSelect.value; state.lastSysProcSig = '';
      fetchSys(true);
    });
    ui.sysExpandAllBtn.addEventListener('click', () => {
      if (state.sysData) collectExpandable(state.sysData.processes || [], state.sysExpanded);
      state.lastSysProcSig = ''; if (state.sysData) renderSysProcTree(state.sysData.system, state.sysData.processes);
    });
    ui.sysCollapseAllBtn.addEventListener('click', () => {
      state.sysExpanded.clear(); state.lastSysProcSig = '';
      if (state.sysData) renderSysProcTree(state.sysData.system, state.sysData.processes);
    });

    // Startup filters
    ui.stSearchInput.addEventListener('input', () => {
      state.stSearch = ui.stSearchInput.value;
      ui.stClearSearchBtn.hidden = !state.stSearch;
      if (state.stData) renderStartupTab(state.stData);
    });
    ui.stClearSearchBtn.addEventListener('click', () => {
      ui.stSearchInput.value = ''; state.stSearch = ''; ui.stClearSearchBtn.hidden = true;
      if (state.stData) renderStartupTab(state.stData);
      ui.stSearchInput.focus();
    });
    ui.stFilterChips.addEventListener('click', (e) => {
      const b = e.target.closest('.filter-chip'); if (!b) return;
      ui.stFilterChips.querySelectorAll('.filter-chip').forEach(x => x.classList.remove('active'));
      b.classList.add('active'); state.stFilter = b.dataset.filter || 'ALL';
      if (state.stData) renderStartupTab(state.stData);
    });
    ui.stSortSelect.addEventListener('change', () => {
      state.stSortBy = ui.stSortSelect.value;
      if (state.stData) renderStartupTab(state.stData);
    });
    ui.stAddBtn.addEventListener('click', () => openAddStartupModal(false));
    ui.stAddSelfBtn.addEventListener('click', () => openAddStartupModal(true));
    ui.addStCloseBtn.addEventListener('click', closeAddStartupModal);
    ui.addStCancelBtn.addEventListener('click', closeAddStartupModal);
    ui.addStConfirmBtn.addEventListener('click', submitAddStartup);
    ui.addStartupModal.addEventListener('click', (e) => { if (e.target === ui.addStartupModal) closeAddStartupModal(); });
    ui.addStPath.addEventListener('input', updateAddStartupPreview);
    ui.addStArgs.addEventListener('input', updateAddStartupPreview);
    ui.addStBrowseBtn.addEventListener('click', async () => {
      if (!window.pywebview?.api) return;
      const res = await window.pywebview.api.pick_startup_file();
      if (res?.ok && res.path) {
        ui.addStPath.value = res.path;
        if (!ui.addStName.value.trim() && res.suggested_name) {
          ui.addStName.value = res.suggested_name;
        }
        updateAddStartupPreview();
      }
    });
    ui.addStSelfFillBtn.addEventListener('click', async () => {
      if (!window.pywebview?.api) return;
      const info = await window.pywebview.api.get_self_launch_info();
      ui.addStName.value = info.name || 'VRAM Pulse';
      ui.addStPath.value = info.path || '';
      ui.addStArgs.value = info.args || '';
      updateAddStartupPreview();
    });

    // Alert controls
    ui.thresholdSelect.addEventListener('change', async () => {
      const val = Number(ui.thresholdSelect.value || 90);
      if (window.pywebview?.api) {
        await window.pywebview.api.set_config({ alert_threshold_pct: val });
        showToast(`Soglia alert VRAM impostata a ${val}%`, 'info');
        if (state.activeTab === 'gpu') fetchGpu(true);
      }
    });
    ui.bellBtn.addEventListener('click', async () => {
      const on = state.gpuData?.config?.alerts_enabled !== false;
      if (window.pywebview?.api) {
        await window.pywebview.api.set_config({ alerts_enabled: !on });
        showToast(!on ? 'Notifiche soglia attivate' : 'Notifiche soglia silenziate', 'info');
        if (state.activeTab === 'gpu') fetchGpu(true);
      }
    });

    // Refresh
    ui.refreshBtn.addEventListener('click', async () => {
      if (!window.pywebview?.api) return;
      if (state.activeTab === 'gpu') {
        const d = await window.pywebview.api.refresh_now(state.gpuWindowSec, state.gpuSelectedPid);
        if (d?.seq !== undefined) state.gpuSeq = d.seq;
        renderGpuTab(d);
      } else if (state.activeTab === 'sys') {
        const d = await window.pywebview.api.refresh_system_now(
          state.sysWindowSec, state.sysSearch, state.sysFilter, state.sysSortBy, state.sysSelectedPid
        );
        if (d?.seq !== undefined) state.sysSeq = d.seq;
        renderSysTab(d);
      } else {
        await fetchStartup();
        showToast('Elenco programmi di avvio aggiornato', 'info');
      }
    });

    // Tray metrics dropdown
    ui.trayBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      ui.exportMenu.hidden = true;
      ui.trayMenu.hidden = !ui.trayMenu.hidden;
    });
    ui.trayMenu.querySelectorAll('input[data-tray-metric]').forEach((chk) => {
      chk.addEventListener('change', async () => {
        if (!window.pywebview?.api) return;
        const key = chk.dataset.trayMetric;
        const updated = await window.pywebview.api.set_config({ tray_metrics: { [key]: chk.checked } });
        syncTrayControls(updated);
      });
    });
    ui.trayMenu.querySelectorAll('.unit-pill').forEach((btn) => {
      btn.addEventListener('click', async () => {
        if (!window.pywebview?.api) return;
        const updated = await window.pywebview.api.set_config({ vram_tray_unit: btn.dataset.vramUnit });
        syncTrayControls(updated);
      });
    });

    // Export
    ui.exportBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      ui.trayMenu.hidden = true;
      ui.exportMenu.hidden = !ui.exportMenu.hidden;
    });
    ui.exportMenu.addEventListener('click', async (e) => {
      const b = e.target.closest('button[data-fmt]'); if (!b) return;
      ui.exportMenu.hidden = true;
      if (!window.pywebview?.api) return;
      const res = await window.pywebview.api.export_snapshot(b.dataset.fmt, state.gpuWindowSec);
      if (!res.cancelled) showToast(res.message || 'Esportazione completata', res.ok ? 'success' : 'error');
    });
    document.addEventListener('click', (e) => {
      if (!ui.exportMenu.hidden && !e.target.closest('.export-wrap')) ui.exportMenu.hidden = true;
      if (!ui.trayMenu.hidden && !e.target.closest('#trayWrap')) ui.trayMenu.hidden = true;
    });

    // GPU chart hover
    ui.chartWrap.addEventListener('mousemove', (e) => {
      const pts = state.gpuChartPts; if (!pts.length) return;
      const rect = ui.chartSvg.getBoundingClientRect();
      const relX = ((e.clientX - rect.left) / rect.width) * gpuChartW;
      let best = pts[0], dist = Infinity;
      for (const m of pts) { const d = Math.abs(m.x - relX); if (d < dist) { dist = d; best = m; } }
      ui.chartHoverLine.setAttribute('x1', best.x); ui.chartHoverLine.setAttribute('x2', best.x);
      ui.chartHoverLine.setAttribute('y1', PAD_T); ui.chartHoverLine.setAttribute('y2', gpuChartH - PAD_B);
      ui.chartHoverLine.setAttribute('opacity', '1');
      ui.chartHoverDot.setAttribute('cx', best.x); ui.chartHoverDot.setAttribute('cy', best.y); ui.chartHoverDot.setAttribute('opacity', '1');
      const s = best.sample;
      ui.chartTooltip.hidden = false;
      ui.chartTooltip.innerHTML =
        `<div><strong>${s.pct}%</strong> · ${fmtGb(s.used_mib)}</div>` +
        `<div class="muted-txt">${new Date(s.ts * 1000).toLocaleTimeString('it-IT')} · GPU ${s.gpu_util}% · ${s.temp_c}°C · ${Math.round(s.power_w)}W</div>`;
      const lx = (best.x / gpuChartW) * rect.width;
      const tw = ui.chartTooltip.offsetWidth || 170;
      ui.chartTooltip.style.left = `${Math.max(8, Math.min(rect.width - tw - 8, lx > rect.width * 0.65 ? lx - tw - 12 : lx + 12))}px`;
    });
    ui.chartWrap.addEventListener('mouseleave', () => {
      ui.chartHoverLine.setAttribute('opacity', '0'); ui.chartHoverDot.setAttribute('opacity', '0'); ui.chartTooltip.hidden = true;
    });

    // CPU/RAM chart hover
    ui.sysChartWrap.addEventListener('mousemove', (e) => {
      const pts = state.sysChartPts; if (!pts.length) return;
      const rect = ui.sysChartSvg.getBoundingClientRect();
      const relX = ((e.clientX - rect.left) / rect.width) * sysChartW;
      let best = pts[0], dist = Infinity;
      for (const m of pts) { const d = Math.abs(m.x - relX); if (d < dist) { dist = d; best = m; } }
      ui.sysHoverLine.setAttribute('x1', best.x); ui.sysHoverLine.setAttribute('x2', best.x);
      ui.sysHoverLine.setAttribute('y1', PAD_T); ui.sysHoverLine.setAttribute('y2', sysChartH - PAD_B);
      ui.sysHoverLine.setAttribute('opacity', '1');
      ui.sysHoverCpuDot.setAttribute('cx', best.x); ui.sysHoverCpuDot.setAttribute('cy', best.yCpu); ui.sysHoverCpuDot.setAttribute('opacity', '1');
      ui.sysHoverRamDot.setAttribute('cx', best.x); ui.sysHoverRamDot.setAttribute('cy', best.yRam); ui.sysHoverRamDot.setAttribute('opacity', '1');
      const s = best.sample;
      ui.sysChartTooltip.hidden = false;
      ui.sysChartTooltip.innerHTML =
        `<div style="color:#67e8f9">CPU <strong>${s.cpu_pct}%</strong> · ${fmtGhz(s.cpu_clock_mhz)}</div>` +
        `<div style="color:#d8b4fe">RAM <strong>${s.ram_pct}%</strong> · ${fmtGb1(s.ram_used_mib)}</div>` +
        `<div class="muted-txt">${new Date(s.ts * 1000).toLocaleTimeString('it-IT')}</div>`;
      const lx = (best.x / sysChartW) * rect.width;
      const tw = ui.sysChartTooltip.offsetWidth || 180;
      ui.sysChartTooltip.style.left = `${Math.max(8, Math.min(rect.width - tw - 8, lx > rect.width * 0.65 ? lx - tw - 12 : lx + 12))}px`;
    });
    ui.sysChartWrap.addEventListener('mouseleave', () => {
      ui.sysHoverLine.setAttribute('opacity', '0'); ui.sysHoverCpuDot.setAttribute('opacity', '0'); ui.sysHoverRamDot.setAttribute('opacity', '0'); ui.sysChartTooltip.hidden = true;
    });

    // Modal & shortcuts
    ui.modalCloseBtn.addEventListener('click', closeKillModal);
    ui.modalCancelBtn.addEventListener('click', closeKillModal);
    ui.modalConfirmBtn.addEventListener('click', executeKill);
    ui.confirmModal.addEventListener('click', (e) => { if (e.target === ui.confirmModal) closeKillModal(); });

    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        if (!ui.confirmModal.hidden) closeKillModal();
        if (!ui.addStartupModal.hidden) closeAddStartupModal();
        if (!ui.exportMenu.hidden) ui.exportMenu.hidden = true;
        if (!ui.trayMenu.hidden) ui.trayMenu.hidden = true;
      }
      if (e.altKey && e.key === '1') switchTab('gpu');
      if (e.altKey && e.key === '2') switchTab('sys');
      if (e.altKey && e.key === '3') switchTab('startup');
    });
  }

  function startBridge() {
    syncGpuChartSize();
    if (typeof ResizeObserver !== 'undefined') {
      new ResizeObserver(() => {
        if (state.activeTab === 'gpu' && state.gpuData) {
          const th = Number(state.gpuData.config?.alert_threshold_pct || 90);
          const pct = Number(state.gpuData.gpu?.pct || 0);
          renderGpuChart(state.gpuData.history, th, pct >= th ? '#ff3d71' : (pct >= Math.max(65, th - 15) ? '#ffb800' : '#00f0ff'));
        }
      }).observe(ui.chartWrap);
      new ResizeObserver(() => {
        if (state.activeTab === 'sys' && state.sysData) renderSysChart(state.sysData.history);
      }).observe(ui.sysChartWrap);
    }
    bindEvents();

    const begin = async () => {
      try {
        if (typeof window.pywebview.api.is_window_visible === 'function') {
          state.windowVisible = Boolean(await window.pywebview.api.is_window_visible());
        }
      } catch (_) {}
      // Pre-load startup count badge quietly once
      window.pywebview.api.get_startup_items().then((d) => {
        if (d?.stats) ui.tabBadgeStartup.textContent = `${d.stats.enabled}/${d.stats.total}`;
      }).catch(() => {});
      if (isPollingActive()) {
        await pollActiveTab(true);
        scheduleNextPoll();
      }
    };

    if (window.pywebview?.api) begin();
    else {
      window.addEventListener('pywebviewready', begin, { once: true });
      setTimeout(() => {
        if (!window.pywebview?.api) {
          ui.statusBadge.textContent = 'Bridge offline';
          ui.statusBadge.className = 'chip-badge warn';
          ui.procList.innerHTML = '';
          ui.procList.appendChild(el('div', 'empty-state', 'Apri VRAM Pulse tramite launch.vbs o python main.py.'));
        }
      }, 1600);
    }
  }

  startBridge();
})();
