"""Pro TradingView/Delta-style interactive chart HTML builder for Market Analysis."""

import json


def build_pro_chart_html(
    *,
    mode: str,
    symbol: str,
    display_label: str,
    initial_klines: list,
    initial_tf: str = "15m",
    currency_prefix: str = "$",
    stats: dict | None = None,
) -> str:
    """
    Build a self-contained HTML/JS chart with:
    - Live Ticker Stats Header Strip (Price, 24h Change, Index/Prev Close, 24h High/Low, Vol, OI, Funding/Countdown)
    - Left Vertical Drawing Toolbar (Crosshair, Trendline, H-Line, V-Line, Fib Retracement, Zone Box, Brush, Text,
      Long Position, Short Position, Ruler/Measure, Zoom, Magnet, Stay-in-Drawing, Lock, Hide/Show, Delete)
    - Top Toolbar (Timeframes, Chart Type, Indicators: EMA 9/20/50/200, SMA 20, Bollinger Bands, Volume, Undo/Redo, Screenshot, Fullscreen)
    - Bottom Bar (Live IST Clock UTC+5:30, Log/Auto scale toggles)
    """
    stats = stats or {}
    payload = json.dumps(
        {
            "mode": mode,
            "symbol": symbol,
            "label": display_label,
            "tf": initial_tf,
            "prefix": currency_prefix,
            "klines": initial_klines or [],
            "stats": stats,
        }
    )

    html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  :root {
    --bg: #0b0e14;
    --panel: #11151d;
    --panel-2: #161b26;
    --border: rgba(255, 255, 255, 0.08);
    --text: #e2e8f0;
    --muted: #848e9c;
    --green: #0ecb81;
    --red: #f6465d;
    --accent: #f0b90b;
    --blue: #3b82f6;
  }
  html, body {
    width: 100%;
    height: 100%;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    overflow: hidden;
    user-select: none;
  }
  #app-shell {
    display: flex;
    flex-direction: column;
    width: 100%;
    height: 670px;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
  }
  /* 1. Top Ticker Stats Strip */
  #ticker-strip {
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 8px 14px;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
    overflow-x: auto;
    scrollbar-width: none;
    flex-shrink: 0;
  }
  #ticker-strip::-webkit-scrollbar { display: none; }
  .ts-pair {
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 800;
    font-size: 15px;
    white-space: nowrap;
  }
  .ts-star {
    color: #f0b90b;
    cursor: pointer;
    font-size: 16px;
  }
  .ts-price {
    font-size: 16px;
    font-weight: 800;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    white-space: nowrap;
  }
  .ts-sep {
    width: 1px;
    height: 24px;
    background: var(--border);
    flex-shrink: 0;
  }
  .ts-stat {
    display: flex;
    flex-direction: column;
    gap: 1px;
    white-space: nowrap;
  }
  .ts-lbl {
    font-size: 10px;
    color: var(--muted);
    border-bottom: 1px dotted rgba(132, 142, 156, 0.35);
    width: fit-content;
  }
  .ts-val {
    font-size: 12px;
    font-weight: 600;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--text);
  }
  /* 2. Top Chart Toolbar */
  #top-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 5px 10px;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
    flex-wrap: nowrap;
    overflow-x: auto;
    scrollbar-width: none;
    flex-shrink: 0;
  }
  #top-bar::-webkit-scrollbar { display: none; }
  .tb-group {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }
  .tb-btn {
    background: transparent;
    color: var(--muted);
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 3px 7px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    transition: all 0.12s;
  }
  .tb-btn:hover { background: var(--panel-2); color: var(--text); }
  .tb-btn.act { color: var(--accent); background: rgba(240, 185, 11, 0.12); border-color: rgba(240, 185, 11, 0.3); }
  .tb-sep { width: 1px; height: 16px; background: var(--border); margin: 0 3px; }
  select.tb-sel {
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 3px 6px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    outline: none;
  }
  /* Indicators popover */
  #ind-menu {
    display: none;
    position: fixed;
    top: 86px;
    left: 16px;
    z-index: 60;
    width: 225px;
    background: #171c28;
    border: 1px solid rgba(255,255,255,0.14);
    border-radius: 8px;
    padding: 10px;
    box-shadow: 0 12px 32px rgba(0,0,0,0.55);
  }
  #ind-menu.open { display: block; }
  .ind-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 5px 4px;
    font-size: 12px;
    cursor: pointer;
    border-radius: 4px;
  }
  .ind-item:hover { background: rgba(255,255,255,0.05); }
  /* 3. Workspace: Left Drawing Toolbar + Chart Area */
  #workspace {
    display: flex;
    flex: 1;
    min-height: 0;
    position: relative;
  }
  #left-tools {
    width: 42px;
    background: var(--panel);
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 6px 0;
    gap: 3px;
    overflow-y: auto;
    scrollbar-width: none;
    flex-shrink: 0;
    z-index: 20;
  }
  #left-tools::-webkit-scrollbar { display: none; }
  .dt-btn {
    width: 30px;
    height: 28px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 5px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--muted);
    cursor: pointer;
    font-size: 14px;
    position: relative;
    transition: all 0.12s;
    flex-shrink: 0;
  }
  .dt-btn:hover { background: var(--panel-2); color: var(--text); }
  .dt-btn.act { background: rgba(59, 130, 246, 0.18); color: #60a5fa; border-color: rgba(59, 130, 246, 0.4); }
  .dt-btn.tog-on { color: var(--accent); background: rgba(240, 185, 11, 0.14); }
  .dt-div { width: 24px; height: 1px; background: var(--border); margin: 3px 0; flex-shrink: 0; }
  /* Chart Container */
  #chart-wrap {
    position: relative;
    flex: 1;
    min-width: 0;
    height: 100%;
    background: var(--bg);
    overflow: hidden;
  }
  #lw-chart {
    width: 100%;
    height: 100%;
  }
  #draw-canvas {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    z-index: 10;
    pointer-events: none;
  }
  #draw-canvas.drawing {
    pointer-events: auto;
    cursor: crosshair;
    touch-action: none;
  }
  /* OHLC + EMA Legend overlay */
  #ohlc-bar {
    position: absolute;
    top: 8px;
    left: 10px;
    z-index: 15;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  #ohlc-line {
    font-size: 11px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--muted);
    background: rgba(11, 14, 20, 0.72);
    padding: 2px 6px;
    border-radius: 4px;
    width: fit-content;
  }
  #ind-legend {
    font-size: 11px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    padding-left: 4px;
  }
  /* Floating mini drawing style bar */
  #mini-draw-bar {
    position: absolute;
    top: 10px;
    right: 74px;
    z-index: 18;
    display: flex;
    align-items: center;
    gap: 6px;
    background: rgba(22, 27, 38, 0.92);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 4px 8px;
    box-shadow: 0 4px 14px rgba(0,0,0,0.4);
  }
  .swatch {
    width: 14px;
    height: 14px;
    border-radius: 3px;
    border: 1px solid rgba(255,255,255,0.3);
    cursor: pointer;
  }
  .swatch.sel { outline: 2px solid #fff; }
  /* Text Input popup for Text tool */
  #text-prompt {
    display: none;
    position: absolute;
    z-index: 40;
    background: #171c28;
    border: 1px solid var(--accent);
    border-radius: 6px;
    padding: 6px;
    gap: 6px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.6);
  }
  #text-prompt.open { display: flex; }
  #text-prompt input {
    background: #0b0e14;
    color: #fff;
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
    outline: none;
    width: 160px;
  }
  #text-prompt button {
    background: var(--accent);
    color: #0b0e14;
    border: none;
    border-radius: 4px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
  }
  /* 4. Bottom Status Bar */
  #bottom-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 12px;
    background: var(--panel);
    border-top: 1px solid var(--border);
    font-size: 11px;
    color: var(--muted);
    flex-shrink: 0;
    gap: 8px;
  }
  #status-txt {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .bb-right {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-shrink: 0;
  }
</style>
</head>
<body>
<div id="app-shell">
  <!-- Ticker Stats Header Strip -->
  <div id="ticker-strip">
    <div class="ts-pair">
      <span class="ts-star" id="fav-star" title="Favorite" onclick="toggleFav()">&#9733;</span>
      <span id="ts-symbol">-</span>
    </div>
    <div class="ts-price" id="ts-price">-</div>
    <div class="ts-sep"></div>
    <div class="ts-stat"><span class="ts-lbl">24h Change</span><span class="ts-val" id="ts-chg">-</span></div>
    <div class="ts-stat"><span class="ts-lbl" id="ts-idx-lbl">Index / Prev</span><span class="ts-val" id="ts-idx">-</span></div>
    <div class="ts-stat"><span class="ts-lbl">24h High</span><span class="ts-val" id="ts-high">-</span></div>
    <div class="ts-stat"><span class="ts-lbl">24h Low</span><span class="ts-val" id="ts-low">-</span></div>
    <div class="ts-stat"><span class="ts-lbl">24h Vol</span><span class="ts-val" id="ts-vol">-</span></div>
    <div class="ts-stat"><span class="ts-lbl" id="ts-oi-lbl">OI / Quote Vol</span><span class="ts-val" id="ts-oi">-</span></div>
    <div class="ts-stat"><span class="ts-lbl" id="ts-fund-lbl">Funding (8h) / Countdown</span><span class="ts-val" id="ts-fund">-</span></div>
  </div>

  <!-- Top Chart Toolbar -->
  <div id="top-bar">
    <div class="tb-group" id="tf-group">
      <button class="tb-btn" data-tf="1m" onclick="changeTF('1m',this)">1m</button>
      <button class="tb-btn" data-tf="5m" onclick="changeTF('5m',this)">5m</button>
      <button class="tb-btn act" data-tf="15m" onclick="changeTF('15m',this)">15m</button>
      <button class="tb-btn" data-tf="30m" onclick="changeTF('30m',this)">30m</button>
      <button class="tb-btn" data-tf="1h" onclick="changeTF('1h',this)">1H</button>
      <button class="tb-btn" data-tf="4h" onclick="changeTF('4h',this)">4H</button>
      <button class="tb-btn" data-tf="1d" onclick="changeTF('1d',this)">1D</button>
      <button class="tb-btn" data-tf="1w" onclick="changeTF('1w',this)">1W</button>
      <button class="tb-btn" data-tf="1M" onclick="changeTF('1M',this)">1M</button>
    </div>
    <div class="tb-group">
      <div class="tb-sep"></div>
      <select class="tb-sel" id="chart-type" onchange="setChartType(this.value)" title="Chart Type">
        <option value="candles">Candles</option>
        <option value="hollow">Hollow</option>
        <option value="bars">Bars</option>
        <option value="line">Line</option>
        <option value="area">Area</option>
      </select>
      <button class="tb-btn" id="ind-btn" onclick="toggleIndMenu(this)" title="Indicators">&#x1D453;x Indicators</button>
      <div class="tb-sep"></div>
      <button class="tb-btn" onclick="undoDrawing()" title="Undo Drawing">&#8630;</button>
      <button class="tb-btn" onclick="redoDrawing()" title="Redo Drawing">&#8631;</button>
      <button class="tb-btn" onclick="takeSnapshot()" title="Save Screenshot">&#128247;</button>
      <button class="tb-btn" onclick="toggleFullscreen()" title="Fullscreen">&#x26F6;</button>
    </div>
  </div>

  <!-- Indicators Menu -->
  <div id="ind-menu">
    <div style="font-size:11px;font-weight:700;color:#94a3b8;margin-bottom:6px;">TECHNICAL OVERLAYS</div>
    <label class="ind-item"><span>EMA 9 <span style="color:#f59e0b;">●</span></span><input type="checkbox" id="ind-ema9" checked onchange="recalcIndicators()"></label>
    <label class="ind-item"><span>EMA 20 <span style="color:#3b82f6;">●</span></span><input type="checkbox" id="ind-ema20" checked onchange="recalcIndicators()"></label>
    <label class="ind-item"><span>EMA 50 <span style="color:#a855f7;">●</span></span><input type="checkbox" id="ind-ema50" onchange="recalcIndicators()"></label>
    <label class="ind-item"><span>EMA 200 <span style="color:#eab308;">●</span></span><input type="checkbox" id="ind-ema200" onchange="recalcIndicators()"></label>
    <label class="ind-item"><span>SMA 20 <span style="color:#ec4899;">●</span></span><input type="checkbox" id="ind-sma20" onchange="recalcIndicators()"></label>
    <label class="ind-item"><span>Bollinger Bands (20,2)</span><input type="checkbox" id="ind-bb" onchange="recalcIndicators()"></label>
    <label class="ind-item"><span>Volume Histogram</span><input type="checkbox" id="ind-vol" checked onchange="toggleVolume()"></label>
  </div>

  <!-- Main Workspace -->
  <div id="workspace">
    <!-- Left Vertical Drawing Toolbar -->
    <div id="left-tools">
      <button class="dt-btn act" data-tool="cursor" onclick="setTool('cursor',this)" title="Crosshair / Cursor">&#10010;</button>
      <button class="dt-btn" data-tool="trend" onclick="setTool('trend',this)" title="Trend Line">&#9585;</button>
      <button class="dt-btn" data-tool="hline" onclick="setTool('hline',this)" title="Horizontal Line">&#9472;</button>
      <button class="dt-btn" data-tool="vline" onclick="setTool('vline',this)" title="Vertical Line">&#9474;</button>
      <button class="dt-btn" data-tool="fib" onclick="setTool('fib',this)" title="Fib Retracement">&#9776;</button>
      <button class="dt-btn" data-tool="rect" onclick="setTool('rect',this)" title="Zone / Rectangle Box">&#9645;</button>
      <button class="dt-btn" data-tool="brush" onclick="setTool('brush',this)" title="Brush">&#9998;</button>
      <button class="dt-btn" data-tool="text" onclick="setTool('text',this)" title="Text Annotation">T</button>
      <button class="dt-btn" data-tool="long" onclick="setTool('long',this)" title="Long Position (Risk/Reward)" style="color:#0ecb81;">&#8599;</button>
      <button class="dt-btn" data-tool="short" onclick="setTool('short',this)" title="Short Position (Risk/Reward)" style="color:#f6465d;">&#8600;</button>
      <div class="dt-div"></div>
      <button class="dt-btn" data-tool="ruler" onclick="setTool('ruler',this)" title="Measure / Ruler">&#128207;</button>
      <button class="dt-btn" onclick="zoomChart(0.8)" title="Zoom In">&#128269;+</button>
      <button class="dt-btn" onclick="zoomChart(1.25)" title="Zoom Out">&#128269;-</button>
      <div class="dt-div"></div>
      <button class="dt-btn" id="btn-magnet" onclick="toggleMagnet(this)" title="Magnet Mode (Snap to OHLC)">&#129522;</button>
      <button class="dt-btn" id="btn-stay" onclick="toggleStay(this)" title="Stay in Drawing Mode">&#128204;</button>
      <button class="dt-btn" id="btn-lock" onclick="toggleLock(this)" title="Lock All Drawings">&#128274;</button>
      <button class="dt-btn" id="btn-hide" onclick="toggleHide(this)" title="Hide/Show Drawings">&#128065;</button>
      <button class="dt-btn" onclick="clearDrawings()" title="Remove All Drawings" style="color:#f6465d;">&#128465;</button>
    </div>

    <!-- Chart Canvas + Drawing Overlay -->
    <div id="chart-wrap">
      <div id="lw-chart"></div>
      <canvas id="draw-canvas"></canvas>

      <div id="ohlc-bar">
        <div id="ohlc-line">-</div>
        <div id="ind-legend"></div>
      </div>

      <!-- Floating Mini Drawing Style Bar -->
      <div id="mini-draw-bar">
        <span class="swatch sel" style="background:#a855f7;" onclick="setDrawColor('#a855f7',this)" title="Purple"></span>
        <span class="swatch" style="background:#3b82f6;" onclick="setDrawColor('#3b82f6',this)" title="Blue"></span>
        <span class="swatch" style="background:#0ecb81;" onclick="setDrawColor('#0ecb81',this)" title="Green"></span>
        <span class="swatch" style="background:#f6465d;" onclick="setDrawColor('#f6465d',this)" title="Red"></span>
        <span class="swatch" style="background:#f0b90b;" onclick="setDrawColor('#f0b90b',this)" title="Gold"></span>
        <span style="width:1px;height:14px;background:rgba(255,255,255,0.12);"></span>
        <button class="tb-btn" onclick="deleteLastDrawing()" title="Delete Last Drawing">&#9003;</button>
      </div>

      <!-- Inline Text Prompt -->
      <div id="text-prompt">
        <input type="text" id="text-input" placeholder="Enter chart note..." onkeydown="if(event.key==='Enter')confirmText();" />
        <button onclick="confirmText()">Add</button>
        <button onclick="cancelText()" style="background:#334155;color:#fff;">X</button>
      </div>
    </div>
  </div>

  <!-- Bottom Bar -->
  <div id="bottom-bar">
    <div id="status-txt">&#9679; LIVE REAL-TIME TERMINAL</div>
    <div class="bb-right">
      <span id="ist-clock">--:--:-- UTC+5:30</span>
      <button class="tb-btn" id="btn-pct" onclick="togglePct(this)">%</button>
      <button class="tb-btn" id="btn-log" onclick="toggleLog(this)">log</button>
      <button class="tb-btn act" id="btn-auto" onclick="toggleAuto(this)">auto</button>
    </div>
  </div>
</div>

<script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
<script>
const CFG = __CFG_PAYLOAD__;
const STORAGE_KEY = "rg_drawings_v2_" + CFG.symbol;

let chart, mainSeries, volSeries;
let emaSeries = {};
let bbUpper, bbLower, bbMid;
let allData = [];
let currentTF = CFG.tf || "15m";
let currentChartType = "candles";
let activeWS = null;

// Drawing state
let activeTool = "cursor";
let drawColor = "#a855f7";
let magnetMode = false;
let stayMode = false;
let lockMode = false;
let hideMode = false;
let drawings = [];
let redoStack = [];
let pendingDraw = null;
let pendingTextPt = null;
let rulerPreview = null;

const TOOL_NAMES = {
  cursor: "Crosshair (Pan & Zoom)",
  trend: "Trend Line — Drag or click 2 points",
  hline: "Horizontal Line — Click on chart",
  vline: "Vertical Line — Click on chart",
  fib: "Fib Retracement — Drag or click 2 points",
  rect: "Zone Box — Drag or click 2 corners",
  brush: "Brush — Draw freehand",
  text: "Text — Click on chart to add note",
  long: "Long Position — Drag Entry to Target",
  short: "Short Position — Drag Entry to Target",
  ruler: "Ruler — Drag or click 2 points to measure"
};

function loadDrawings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    drawings = raw ? JSON.parse(raw) : [];
  } catch (e) { drawings = []; }
}
function saveDrawings() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(drawings)); } catch (e) {}
}

function fmtNum(v, dec) {
  if (v == null || isNaN(v)) return "-";
  const n = Number(v);
  if (dec === undefined) dec = n >= 1000 ? 2 : (n >= 1 ? 2 : 4);
  return n.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}
function fmtCompact(v) {
  if (v == null || isNaN(v)) return "-";
  const n = Number(v);
  if (n >= 1e9) return (n / 1e9).toFixed(2) + "B";
  if (n >= 1e6) return (n / 1e6).toFixed(2) + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(2) + "K";
  return n.toFixed(0);
}

// Init ticker strip
function initTickerStrip() {
  document.getElementById("ts-symbol").textContent = CFG.label || CFG.symbol;
  if (CFG.mode !== "crypto") {
    document.getElementById("ts-idx-lbl").textContent = "Prev Close";
    document.getElementById("ts-oi-lbl").textContent = "Market Vol";
    document.getElementById("ts-fund-lbl").textContent = "Session / IST";
    document.getElementById("tf-group").style.display = "none";
  }
  if (CFG.stats && Object.keys(CFG.stats).length) applyStats(CFG.stats);
  if (CFG.mode === "crypto") {
    fetchCryptoTickerStats();
    setInterval(fetchCryptoTickerStats, 15000);
  } else {
    updateNonCryptoStatsFromData();
  }
}

function applyStats(s) {
  const p = CFG.prefix || "";
  if (s.last != null) {
    const prEl = document.getElementById("ts-price");
    const up = (s.chgPct || 0) >= 0;
    prEl.textContent = p + fmtNum(s.last) + (up ? " ↑" : " ↓");
    prEl.style.color = up ? "var(--green)" : "var(--red)";
  }
  if (s.chgPct != null) {
    const cEl = document.getElementById("ts-chg");
    const up = Number(s.chgPct) >= 0;
    cEl.textContent = (up ? "+" : "") + Number(s.chgPct).toFixed(2) + "%";
    cEl.style.color = up ? "var(--green)" : "var(--red)";
  }
  if (s.indexPrice != null) document.getElementById("ts-idx").textContent = fmtNum(s.indexPrice);
  if (s.high != null) document.getElementById("ts-high").textContent = p + fmtNum(s.high);
  if (s.low != null) document.getElementById("ts-low").textContent = p + fmtNum(s.low);
  if (s.vol != null) document.getElementById("ts-vol").textContent = fmtCompact(s.vol);
  if (s.oi != null) document.getElementById("ts-oi").textContent = p + fmtCompact(s.oi);
}

let nextFundingTs = null;
function fetchCryptoTickerStats() {
  fetch("https://data-api.binance.vision/api/v3/ticker/24hr?symbol=" + CFG.symbol)
    .then(r => r.json())
    .then(t => {
      if (!t || !t.lastPrice) return;
      applyStats({
        last: parseFloat(t.lastPrice),
        chgPct: parseFloat(t.priceChangePercent),
        high: parseFloat(t.highPrice),
        low: parseFloat(t.lowPrice),
        vol: parseFloat(t.quoteVolume),
        oi: parseFloat(t.volume) * parseFloat(t.weightedAvgPrice || t.lastPrice),
      });
    }).catch(() => {});

  fetch("https://fapi.binance.com/fapi/v1/premiumIndex?symbol=" + CFG.symbol)
    .then(r => r.json())
    .then(f => {
      if (f && f.markPrice) {
        document.getElementById("ts-idx").textContent = fmtNum(parseFloat(f.indexPrice || f.markPrice));
        window._fundingRateStr = (parseFloat(f.lastFundingRate || 0) * 100).toFixed(4) + "%";
        nextFundingTs = f.nextFundingTime;
      }
    }).catch(() => {});

  fetch("https://fapi.binance.com/fapi/v1/openInterest?symbol=" + CFG.symbol)
    .then(r => r.json())
    .then(o => {
      if (o && o.openInterest && allData.length) {
        const lastP = allData[allData.length - 1].close;
        document.getElementById("ts-oi").textContent = "$" + fmtCompact(parseFloat(o.openInterest) * lastP);
      }
    }).catch(() => {});
}

function updateNonCryptoStatsFromData() {
  if (!allData.length) return;
  const last = allData[allData.length - 1];
  const prev = allData.length > 1 ? allData[allData.length - 2] : last;
  let hi = -Infinity, lo = Infinity, volSum = 0;
  allData.slice(-24).forEach(c => {
    if (c.high > hi) hi = c.high;
    if (c.low < lo) lo = c.low;
    volSum += (c.volume || 0);
  });
  const chgPct = prev.close ? ((last.close - prev.close) / prev.close) * 100 : 0;
  applyStats({ last: last.close, chgPct, indexPrice: prev.close, high: hi, low: lo, vol: last.volume || volSum, oi: volSum });
}

// Clocks
setInterval(() => {
  const now = new Date();
  const ist = now.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false });
  document.getElementById("ist-clock").textContent = ist + " UTC+5:30";
  if (CFG.mode === "crypto") {
    const target = nextFundingTs || (Math.ceil(Date.now() / (8 * 3600000)) * 8 * 3600000);
    const diff = Math.max(0, Math.floor((target - Date.now()) / 1000));
    const h = String(Math.floor(diff / 3600)).padStart(2, "0");
    const m = String(Math.floor((diff % 3600) / 60)).padStart(2, "0");
    const s = String(diff % 60).padStart(2, "0");
    document.getElementById("ts-fund").textContent = (window._fundingRateStr || "0.0100%") + " / " + h + "h:" + m + "m:" + s + "s";
  } else {
    document.getElementById("ts-fund").textContent = ist + " IST";
  }
}, 1000);

function toggleFav() {
  const el = document.getElementById("fav-star");
  el.textContent = el.textContent === "★" ? "☆" : "★";
}

// Chart setup
function createMainSeries(type) {
  if (mainSeries) chart.removeSeries(mainSeries);
  if (type === "candles") {
    mainSeries = chart.addCandlestickSeries({
      upColor: "#0ecb81", downColor: "#f6465d",
      borderUpColor: "#0ecb81", borderDownColor: "#f6465d",
      wickUpColor: "#0ecb81", wickDownColor: "#f6465d"
    });
  } else if (type === "hollow") {
    mainSeries = chart.addCandlestickSeries({
      upColor: "transparent", downColor: "#f6465d",
      borderUpColor: "#0ecb81", borderDownColor: "#f6465d",
      wickUpColor: "#0ecb81", wickDownColor: "#f6465d"
    });
  } else if (type === "bars") {
    mainSeries = chart.addBarSeries({ upColor: "#0ecb81", downColor: "#f6465d" });
  } else if (type === "line") {
    mainSeries = chart.addLineSeries({ color: "#3b82f6", lineWidth: 2 });
  } else if (type === "area") {
    mainSeries = chart.addAreaSeries({
      lineColor: "#3b82f6", topColor: "rgba(59,130,246,0.35)", bottomColor: "rgba(59,130,246,0.02)", lineWidth: 2
    });
  }
  pushSeriesData();
}

function pushSeriesData() {
  if (!allData.length || !mainSeries) return;
  if (currentChartType === "line" || currentChartType === "area") {
    mainSeries.setData(allData.map(x => ({ time: x.time, value: x.close })));
  } else {
    mainSeries.setData(allData.map(x => ({ time: x.time, open: x.open, high: x.high, low: x.low, close: x.close })));
  }
  volSeries.setData(allData.map(x => ({
    time: x.time,
    value: x.volume || 0,
    color: x.close >= x.open ? "rgba(14, 203, 129, 0.32)" : "rgba(246, 70, 93, 0.32)"
  })));
  recalcIndicators();
}

function setChartType(t) {
  currentChartType = t;
  createMainSeries(t);
  renderDrawings();
}

function calcEMA(data, period) {
  const k = 2 / (period + 1);
  let ema = null;
  const out = [];
  for (let i = 0; i < data.length; i++) {
    const c = data[i].close;
    ema = ema === null ? c : (c * k + ema * (1 - k));
    out.push({ time: data[i].time, value: ema });
  }
  return out;
}
function calcSMA(data, period) {
  const out = [];
  let sum = 0;
  for (let i = 0; i < data.length; i++) {
    sum += data[i].close;
    if (i >= period) sum -= data[i - period].close;
    if (i >= period - 1) out.push({ time: data[i].time, value: sum / period });
  }
  return out;
}
function calcBB(data, period, mult) {
  const up = [], mid = [], lo = [];
  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += data[j].close;
    const mean = sum / period;
    let sq = 0;
    for (let j = i - period + 1; j <= i; j++) sq += Math.pow(data[j].close - mean, 2);
    const std = Math.sqrt(sq / period);
    mid.push({ time: data[i].time, value: mean });
    up.push({ time: data[i].time, value: mean + mult * std });
    lo.push({ time: data[i].time, value: mean - mult * std });
  }
  return { up, mid, lo };
}

function clearIndSeries(s) {
  if (s) { try { chart.removeSeries(s); } catch (e) {} }
  return null;
}

function recalcIndicators() {
  const legendParts = [];
  const configs = [
    { id: "ind-ema9", key: "ema9", p: 9, color: "#f59e0b", label: "EMA 9" },
    { id: "ind-ema20", key: "ema20", p: 20, color: "#3b82f6", label: "EMA 20" },
    { id: "ind-ema50", key: "ema50", p: 50, color: "#a855f7", label: "EMA 50" },
    { id: "ind-ema200", key: "ema200", p: 200, color: "#eab308", label: "EMA 200" },
  ];
  configs.forEach(c => {
    const on = document.getElementById(c.id).checked;
    emaSeries[c.key] = clearIndSeries(emaSeries[c.key]);
    if (on && allData.length) {
      const s = chart.addLineSeries({ color: c.color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: true });
      const vals = calcEMA(allData, c.p);
      s.setData(vals);
      emaSeries[c.key] = s;
      legendParts.push(`<span style="color:${c.color};">${c.label}: ${fmtNum(vals[vals.length - 1].value)}</span>`);
    }
  });
  emaSeries.sma20 = clearIndSeries(emaSeries.sma20);
  if (document.getElementById("ind-sma20").checked && allData.length >= 20) {
    const s = chart.addLineSeries({ color: "#ec4899", lineWidth: 1.5, priceLineVisible: false });
    const vals = calcSMA(allData, 20);
    s.setData(vals);
    emaSeries.sma20 = s;
    legendParts.push(`<span style="color:#ec4899;">SMA 20: ${fmtNum(vals[vals.length - 1].value)}</span>`);
  }
  bbUpper = clearIndSeries(bbUpper);
  bbMid = clearIndSeries(bbMid);
  bbLower = clearIndSeries(bbLower);
  if (document.getElementById("ind-bb").checked && allData.length >= 20) {
    const bb = calcBB(allData, 20, 2);
    bbUpper = chart.addLineSeries({ color: "rgba(56,189,248,0.6)", lineWidth: 1, priceLineVisible: false });
    bbMid = chart.addLineSeries({ color: "rgba(255,255,255,0.35)", lineWidth: 1, lineStyle: 2, priceLineVisible: false });
    bbLower = chart.addLineSeries({ color: "rgba(56,189,248,0.6)", lineWidth: 1, priceLineVisible: false });
    bbUpper.setData(bb.up);
    bbMid.setData(bb.mid);
    bbLower.setData(bb.lo);
  }
  document.getElementById("ind-legend").innerHTML = legendParts.join("");
}

function toggleVolume() {
  const on = document.getElementById("ind-vol").checked;
  volSeries.applyOptions({ visible: on });
}
function toggleIndMenu(btn) {
  const menu = document.getElementById("ind-menu");
  const isOpen = menu.classList.toggle("open");
  if (isOpen && btn) {
    const r = btn.getBoundingClientRect();
    const left = Math.max(8, Math.min(r.left, window.innerWidth - 235));
    menu.style.top = (r.bottom + 4) + "px";
    menu.style.left = left + "px";
  }
}

document.addEventListener("click", e => {
  const menu = document.getElementById("ind-menu");
  const btn = document.getElementById("ind-btn");
  if (menu.classList.contains("open") && !menu.contains(e.target) && btn && !btn.contains(e.target)) {
    menu.classList.remove("open");
  }
});

function updateOHLC(c) {
  if (!c || c.open == null) return;
  const dt = c.time ? new Date(c.time * 1000).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false
  }) + " IST" : "";
  const up = c.close >= c.open;
  const col = up ? "#0ecb81" : "#f6465d";
  document.getElementById("ohlc-line").innerHTML =
    `<span style="color:#f0b90b;margin-right:8px;">${dt}</span>` +
    `O <span style="color:${col}">${fmtNum(c.open)}</span> ` +
    `H <span style="color:${col}">${fmtNum(c.high)}</span> ` +
    `L <span style="color:${col}">${fmtNum(c.low)}</span> ` +
    `C <span style="color:${col}">${fmtNum(c.close)}</span>`;
}

// Logical + Time + Price coordinate conversion (works everywhere including empty right space)
function ptToXY(pt) {
  if (!pt || !chart || !mainSeries) return null;
  let x = null;
  if (pt.time != null) x = chart.timeScale().timeToCoordinate(pt.time);
  if (x === null && pt.logical != null) {
    x = chart.timeScale().logicalToCoordinate(pt.logical);
  }
  if (x === null && pt.time != null && allData.length >= 2) {
    const first = allData[0], last = allData[allData.length - 1];
    const step = (last.time - first.time) / Math.max(1, allData.length - 1);
    if (step > 0) {
      const approxLog = (pt.time - first.time) / step;
      x = chart.timeScale().logicalToCoordinate(approxLog);
    }
  }
  const y = mainSeries.priceToCoordinate(pt.price);
  if (x === null || y === null) return null;
  return { x, y };
}

function xyToPt(x, y) {
  if (!chart || !mainSeries) return null;
  const logical = chart.timeScale().coordinateToLogical(x);
  let t = chart.timeScale().coordinateToTime(x);
  let price = mainSeries.coordinateToPrice(y);
  if (price === null) return null;

  if (magnetMode && allData.length) {
    let idx = logical != null ? Math.round(logical) : -1;
    let bestCandle = (idx >= 0 && idx < allData.length) ? allData[idx] : null;
    if (!bestCandle && t != null) {
      let bestDist = Infinity;
      for (let i = 0; i < allData.length; i++) {
        const d = Math.abs(allData[i].time - t);
        if (d < bestDist) { bestDist = d; bestCandle = allData[i]; }
      }
    }
    if (bestCandle) {
      const candidates = [bestCandle.open, bestCandle.high, bestCandle.low, bestCandle.close];
      let bestP = price, bestPD = Infinity;
      candidates.forEach(cp => {
        const cy = mainSeries.priceToCoordinate(cp);
        if (cy !== null && Math.abs(cy - y) < bestPD) { bestPD = Math.abs(cy - y); bestP = cp; }
      });
      if (bestPD < 28) price = bestP;
      t = bestCandle.time;
    }
  }
  return { time: t, logical: logical, price: price };
}

function renderDrawings() {
  const canvas = document.getElementById("draw-canvas");
  const wrap = document.getElementById("chart-wrap");
  if (!canvas || !wrap) return;
  const dpr = window.devicePixelRatio || 1;
  const w = wrap.clientWidth, h = wrap.clientHeight;
  if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (hideMode) return;

  const list = [...drawings];
  if (pendingDraw) list.push(pendingDraw);

  list.forEach(d => {
    ctx.save();
    ctx.strokeStyle = d.color || "#a855f7";
    ctx.fillStyle = d.color || "#a855f7";
    ctx.lineWidth = 1.8;

    if (d.type === "trend" && d.p1 && d.p2) {
      const a = ptToXY(d.p1), b = ptToXY(d.p2);
      if (a && b) {
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        drawHandle(ctx, a); drawHandle(ctx, b);
      }
    } else if (d.type === "hline" && d.p1) {
      const y = mainSeries.priceToCoordinate(d.p1.price);
      if (y !== null) {
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w - 55, y); ctx.stroke();
        ctx.font = "bold 10px monospace";
        ctx.fillText(fmtNum(d.p1.price), 12, y - 4);
      }
    } else if (d.type === "vline" && d.p1) {
      const a = ptToXY(d.p1);
      if (a) {
        ctx.beginPath(); ctx.moveTo(a.x, 0); ctx.lineTo(a.x, h - 25); ctx.stroke();
      }
    } else if (d.type === "rect" && d.p1 && d.p2) {
      const a = ptToXY(d.p1), b = ptToXY(d.p2);
      if (a && b) {
        const x0 = Math.min(a.x, b.x), y0 = Math.min(a.y, b.y);
        const rw = Math.abs(b.x - a.x), rh = Math.abs(b.y - a.y);
        ctx.globalAlpha = 0.18;
        ctx.fillRect(x0, y0, rw, rh);
        ctx.globalAlpha = 0.9;
        ctx.strokeRect(x0, y0, rw, rh);
      }
    } else if (d.type === "fib" && d.p1 && d.p2) {
      const a = ptToXY(d.p1), b = ptToXY(d.p2);
      if (a && b) {
        const levels = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
        const x0 = Math.min(a.x, b.x), x1 = Math.max(a.x, b.x, x0 + 90);
        levels.forEach(lv => {
          const pr = d.p1.price + (d.p2.price - d.p1.price) * lv;
          const y = mainSeries.priceToCoordinate(pr);
          if (y !== null) {
            ctx.globalAlpha = lv === 0.5 || lv === 0.618 ? 0.95 : 0.6;
            ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
            ctx.font = "10px monospace";
            ctx.fillText(lv.toFixed(3) + " (" + fmtNum(pr) + ")", x0 + 4, y - 3);
          }
        });
      }
    } else if ((d.type === "long" || d.type === "short") && d.p1 && d.p2) {
      const a = ptToXY(d.p1), b = ptToXY(d.p2);
      if (a && b) {
        const x0 = Math.min(a.x, b.x);
        const rw = Math.max(Math.abs(b.x - a.x), 90);
        const entryY = a.y;
        const targetY = b.y;
        const slY = entryY + (entryY - targetY) * 0.5;
        ctx.fillStyle = "rgba(14, 203, 129, 0.22)";
        ctx.fillRect(x0, Math.min(entryY, targetY), rw, Math.abs(targetY - entryY));
        ctx.strokeStyle = "#0ecb81";
        ctx.strokeRect(x0, Math.min(entryY, targetY), rw, Math.abs(targetY - entryY));
        ctx.fillStyle = "rgba(246, 70, 93, 0.22)";
        ctx.fillRect(x0, Math.min(entryY, slY), rw, Math.abs(slY - entryY));
        ctx.strokeStyle = "#f6465d";
        ctx.strokeRect(x0, Math.min(entryY, slY), rw, Math.abs(slY - entryY));
        ctx.strokeStyle = "#f8fafc";
        ctx.beginPath(); ctx.moveTo(x0, entryY); ctx.lineTo(x0 + rw, entryY); ctx.stroke();
        const tpPct = ((d.p2.price - d.p1.price) / d.p1.price) * 100;
        ctx.font = "bold 11px monospace";
        ctx.fillStyle = "#f8fafc";
        ctx.fillText((d.type === "long" ? "LONG " : "SHORT ") + "R:R 2.0 (" + tpPct.toFixed(2) + "%)", x0 + 6, entryY - 5);
      }
    } else if (d.type === "brush" && d.pts && d.pts.length > 1) {
      ctx.beginPath();
      d.pts.forEach((pt, idx) => {
        const xy = ptToXY(pt);
        if (xy) {
          if (idx === 0) ctx.moveTo(xy.x, xy.y);
          else ctx.lineTo(xy.x, xy.y);
        }
      });
      ctx.stroke();
    } else if (d.type === "text" && d.p1 && d.text) {
      const a = ptToXY(d.p1);
      if (a) {
        ctx.font = "bold 12px sans-serif";
        ctx.fillStyle = d.color || "#f0b90b";
        ctx.fillText(d.text, a.x, a.y);
      }
    }
    ctx.restore();
  });

  if (rulerPreview && rulerPreview.p1 && rulerPreview.p2) {
    const a = ptToXY(rulerPreview.p1), b = ptToXY(rulerPreview.p2);
    if (a && b) {
      ctx.save();
      ctx.fillStyle = "rgba(59, 130, 246, 0.16)";
      ctx.strokeStyle = "#60a5fa";
      ctx.setLineDash([4, 3]);
      ctx.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
      ctx.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
      const diff = rulerPreview.p2.price - rulerPreview.p1.price;
      const pct = rulerPreview.p1.price ? (diff / rulerPreview.p1.price) * 100 : 0;
      ctx.setLineDash([]);
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(b.x + 8, b.y - 24, 155, 22);
      ctx.fillStyle = diff >= 0 ? "#0ecb81" : "#f6465d";
      ctx.font = "bold 11px monospace";
      ctx.fillText((diff >= 0 ? "+" : "") + fmtNum(diff) + " (" + pct.toFixed(2) + "%)", b.x + 12, b.y - 9);
      ctx.restore();
    }
  }
}

function drawHandle(ctx, pt) {
  ctx.save();
  ctx.fillStyle = "#fff";
  ctx.beginPath(); ctx.arc(pt.x, pt.y, 3.5, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}

// Tool buttons
function setTool(tool, btn) {
  activeTool = tool;
  pendingDraw = null;
  rulerPreview = null;
  document.querySelectorAll("#left-tools .dt-btn[data-tool]").forEach(b => b.classList.remove("act"));
  if (btn) btn.classList.add("act");
  const canvas = document.getElementById("draw-canvas");
  if (tool === "cursor" || lockMode) canvas.classList.remove("drawing");
  else canvas.classList.add("drawing");
  document.getElementById("status-txt").textContent = "● " + (TOOL_NAMES[tool] || tool);
  renderDrawings();
}

function setDrawColor(c, el) {
  drawColor = c;
  document.querySelectorAll(".swatch").forEach(s => s.classList.remove("sel"));
  if (el) el.classList.add("sel");
}
function toggleMagnet(btn) { magnetMode = !magnetMode; btn.classList.toggle("tog-on", magnetMode); }
function toggleStay(btn) { stayMode = !stayMode; btn.classList.toggle("tog-on", stayMode); }
function toggleLock(btn) {
  lockMode = !lockMode;
  btn.classList.toggle("tog-on", lockMode);
  const canvas = document.getElementById("draw-canvas");
  if (lockMode || activeTool === "cursor") canvas.classList.remove("drawing");
  else canvas.classList.add("drawing");
}
function toggleHide(btn) { hideMode = !hideMode; btn.classList.toggle("tog-on", hideMode); renderDrawings(); }
function undoDrawing() {
  if (!drawings.length) return;
  redoStack.push(drawings.pop());
  saveDrawings();
  renderDrawings();
}
function redoDrawing() {
  if (!redoStack.length) return;
  drawings.push(redoStack.pop());
  saveDrawings();
  renderDrawings();
}
function deleteLastDrawing() { undoDrawing(); }
function clearDrawings() {
  drawings = [];
  redoStack = [];
  saveDrawings();
  renderDrawings();
}

function confirmText() {
  const val = document.getElementById("text-input").value.trim();
  if (val && pendingTextPt) {
    drawings.push({ type: "text", p1: pendingTextPt, text: val, color: drawColor });
    saveDrawings();
    renderDrawings();
  }
  cancelText();
}
function cancelText() {
  document.getElementById("text-prompt").classList.remove("open");
  document.getElementById("text-input").value = "";
  pendingTextPt = null;
  if (!stayMode) setTool("cursor", document.querySelector('#left-tools .dt-btn[data-tool="cursor"]'));
}

// Pointer Events: supports BOTH desktop drag, desktop click-click, AND mobile touch
function bindCanvasEvents() {
  const canvas = document.getElementById("draw-canvas");
  let isBrushing = false;
  let downXY = null;
  let startedThisPress = false;

  canvas.addEventListener("pointerdown", e => {
    if (activeTool === "cursor" || lockMode) return;
    if (e.button && e.button !== 0) return;
    e.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const pt = xyToPt(x, y);
    if (!pt) return;
    downXY = { x, y };

    if (activeTool === "hline" || activeTool === "vline") {
      drawings.push({ type: activeTool, p1: pt, color: drawColor });
      redoStack = [];
      saveDrawings();
      renderDrawings();
      if (!stayMode) setTool("cursor", document.querySelector('#left-tools .dt-btn[data-tool="cursor"]'));
      return;
    }
    if (activeTool === "text") {
      pendingTextPt = pt;
      const tp = document.getElementById("text-prompt");
      tp.style.left = Math.max(8, Math.min(x, rect.width - 245)) + "px";
      tp.style.top = Math.max(8, Math.min(y, rect.height - 55)) + "px";
      tp.classList.add("open");
      document.getElementById("text-input").focus();
      return;
    }
    if (activeTool === "brush") {
      isBrushing = true;
      pendingDraw = { type: "brush", pts: [pt], color: drawColor };
      renderDrawings();
      return;
    }
    if (activeTool === "ruler") {
      if (!rulerPreview) {
        rulerPreview = { p1: pt, p2: pt };
        startedThisPress = true;
      } else {
        rulerPreview = null;
        startedThisPress = false;
        if (!stayMode) setTool("cursor", document.querySelector('#left-tools .dt-btn[data-tool="cursor"]'));
      }
      renderDrawings();
      return;
    }

    if (!pendingDraw) {
      pendingDraw = { type: activeTool, p1: pt, p2: pt, color: drawColor };
      startedThisPress = true;
    } else {
      pendingDraw.p2 = pt;
      drawings.push(pendingDraw);
      pendingDraw = null;
      startedThisPress = false;
      redoStack = [];
      saveDrawings();
      if (!stayMode) setTool("cursor", document.querySelector('#left-tools .dt-btn[data-tool="cursor"]'));
    }
    renderDrawings();
  });

  canvas.addEventListener("pointermove", e => {
    if (!isBrushing && !pendingDraw && !rulerPreview) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const pt = xyToPt(x, y);
    if (!pt) return;
    if (isBrushing && pendingDraw && pendingDraw.type === "brush") {
      pendingDraw.pts.push(pt);
      renderDrawings();
    } else if (pendingDraw) {
      pendingDraw.p2 = pt;
      renderDrawings();
    } else if (rulerPreview) {
      rulerPreview.p2 = pt;
      renderDrawings();
    }
  });

  window.addEventListener("pointerup", e => {
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const dist = downXY ? Math.hypot(x - downXY.x, y - downXY.y) : 0;

    if (isBrushing && pendingDraw) {
      isBrushing = false;
      drawings.push(pendingDraw);
      pendingDraw = null;
      redoStack = [];
      saveDrawings();
      renderDrawings();
      if (!stayMode) setTool("cursor", document.querySelector('#left-tools .dt-btn[data-tool="cursor"]'));
    } else if (startedThisPress && pendingDraw && dist > 8) {
      // User dragged to draw -> commit immediately on release
      drawings.push(pendingDraw);
      pendingDraw = null;
      startedThisPress = false;
      redoStack = [];
      saveDrawings();
      renderDrawings();
      if (!stayMode) setTool("cursor", document.querySelector('#left-tools .dt-btn[data-tool="cursor"]'));
    } else if (startedThisPress && rulerPreview && dist > 8) {
      startedThisPress = false;
    }
    downXY = null;
  });
}

// Zoom / Scale / Snapshot / Fullscreen
function zoomChart(factor) {
  const vr = chart.timeScale().getVisibleLogicalRange();
  if (!vr) return;
  const center = (vr.from + vr.to) / 2;
  const half = ((vr.to - vr.from) / 2) * factor;
  chart.timeScale().setVisibleLogicalRange({ from: center - half, to: center + half });
}
function toggleLog(btn) {
  const isLog = btn.classList.toggle("act");
  chart.priceScale("right").applyOptions({ mode: isLog ? 1 : 0 });
  renderDrawings();
}
function togglePct(btn) {
  const isPct = btn.classList.toggle("act");
  chart.priceScale("right").applyOptions({ mode: isPct ? 2 : 0 });
  renderDrawings();
}
function toggleAuto(btn) {
  const on = btn.classList.toggle("act");
  chart.priceScale("right").applyOptions({ autoScale: on });
  renderDrawings();
}
function takeSnapshot() {
  try {
    const base = chart.takeScreenshot();
    const out = document.createElement("canvas");
    out.width = base.width;
    out.height = base.height;
    const ctx = out.getContext("2d");
    ctx.drawImage(base, 0, 0);
    const drawC = document.getElementById("draw-canvas");
    if (drawC && !hideMode) {
      ctx.drawImage(drawC, 0, 0, out.width, out.height);
    }
    const a = document.createElement("a");
    a.href = out.toDataURL("image/png");
    a.download = (CFG.symbol || "chart") + ".png";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  } catch (e) {}
}
function toggleFullscreen() {
  try {
    const el = document.getElementById("app-shell");
    if (!document.fullscreenElement) el.requestFullscreen().catch(() => {});
    else document.exitFullscreen().catch(() => {});
  } catch (e) {}
}

// Crypto live timeframe + WebSocket
const TFL = { "1m": 200, "5m": 200, "15m": 200, "30m": 200, "1h": 200, "4h": 200, "1d": 365, "1w": 156, "1M": 120 };
function changeTF(tf, btn) {
  if (CFG.mode !== "crypto") return;
  currentTF = tf;
  document.querySelectorAll("#tf-group .tb-btn").forEach(b => b.classList.remove("act"));
  if (btn) btn.classList.add("act");
  document.getElementById("status-txt").textContent = "Loading " + tf + "...";
  fetch("https://data-api.binance.vision/api/v3/klines?symbol=" + CFG.symbol + "&interval=" + tf + "&limit=" + (TFL[tf] || 200))
    .then(r => r.json())
    .then(raw => {
      if (!Array.isArray(raw)) return;
      allData = raw.map(c => ({
        time: Math.floor(c[0] / 1000),
        open: parseFloat(c[1]), high: parseFloat(c[2]), low: parseFloat(c[3]), close: parseFloat(c[4]), volume: parseFloat(c[5])
      }));
      pushSeriesData();
      chart.timeScale().fitContent();
      updateOHLC(allData[allData.length - 1]);
      connectWS(tf);
      document.getElementById("status-txt").textContent = "● LIVE REAL-TIME · " + tf + " · " + CFG.label;
      renderDrawings();
    }).catch(() => {});
}

function connectWS(tf) {
  if (CFG.mode !== "crypto") return;
  if (activeWS) { try { activeWS.close(); } catch (e) {} activeWS = null; }
  try {
    activeWS = new WebSocket("wss://stream.binance.com:9443/ws/" + CFG.symbol.toLowerCase() + "@kline_" + tf);
    activeWS.onmessage = evt => {
      try {
        const msg = JSON.parse(evt.data);
        if (!msg || !msg.k) return;
        const k = msg.k;
        const cd = {
          time: Math.floor(k.t / 1000),
          open: parseFloat(k.o), high: parseFloat(k.h), low: parseFloat(k.l), close: parseFloat(k.c), volume: parseFloat(k.v)
        };
        if (allData.length && allData[allData.length - 1].time === cd.time) allData[allData.length - 1] = cd;
        else allData.push(cd);
        if (currentChartType === "line" || currentChartType === "area") mainSeries.update({ time: cd.time, value: cd.close });
        else mainSeries.update(cd);
        volSeries.update({ time: cd.time, value: cd.volume, color: cd.close >= cd.open ? "rgba(14,203,129,0.32)" : "rgba(246,70,93,0.32)" });
        updateOHLC(cd);
        renderDrawings();
      } catch (e) {}
    };
  } catch (e) {}
}

function init() {
  loadDrawings();
  const wrap = document.getElementById("chart-wrap");
  chart = LightweightCharts.createChart(document.getElementById("lw-chart"), {
    width: wrap.clientWidth,
    height: wrap.clientHeight,
    layout: { background: { type: "solid", color: "#0b0e14" }, textColor: "#848e9c", fontSize: 11 },
    grid: { vertLines: { color: "rgba(255,255,255,0.035)" }, horzLines: { color: "rgba(255,255,255,0.035)" } },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
    localization: {
      timeFormatter: t => new Date(t * 1000).toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata", day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false
      })
    },
    rightPriceScale: { borderColor: "rgba(255,255,255,0.08)" },
    timeScale: { borderColor: "rgba(255,255,255,0.08)", timeVisible: true, secondsVisible: false },
    watermark: { visible: false }
  });

  volSeries = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "", scaleMargins: { top: 0.84, bottom: 0 } });
  allData = (CFG.klines || []).map(x => ({
    time: x.time, open: Number(x.open), high: Number(x.high), low: Number(x.low), close: Number(x.close), volume: Number(x.volume || 0)
  }));

  createMainSeries("candles");
  chart.timeScale().fitContent();
  if (allData.length) updateOHLC(allData[allData.length - 1]);

  initTickerStrip();
  bindCanvasEvents();

  chart.subscribeCrosshairMove(p => {
    if (p.time && mainSeries) {
      const c = p.seriesData.get(mainSeries);
      if (c && c.open != null) updateOHLC({ ...c, time: p.time });
    }
    renderDrawings();
  });
  chart.timeScale().subscribeVisibleTimeRangeChange(() => renderDrawings());
  chart.timeScale().subscribeVisibleLogicalRangeChange(() => renderDrawings());
  new ResizeObserver(() => {
    chart.resize(wrap.clientWidth, wrap.clientHeight);
    renderDrawings();
  }).observe(wrap);

  if (CFG.mode === "crypto") {
    connectWS(currentTF);
    document.getElementById("status-txt").textContent = "● LIVE REAL-TIME · 15m · " + CFG.label;
  } else {
    document.getElementById("status-txt").textContent = "● LIVE MARKET DATA · " + CFG.tf + " · " + CFG.label;
  }
  setTimeout(renderDrawings, 120);
}

init();
</script>
</body>
</html>"""
    return html.replace("__CFG_PAYLOAD__", payload)
