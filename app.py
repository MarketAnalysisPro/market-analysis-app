import os
import sys
import json
import time
import threading
from datetime import datetime, date, timezone
from decimal import Decimal
import streamlit as st
import pandas as pd
import requests
import psutil
import plotly.express as px
import plotly.graph_objects as go
import streamlit.components.v1 as components
# Database & Authentication Imports
import auth
import database
from database import (
    get_activity_logs,
    get_activity_log_count,
    get_activity_log_actions,
    log_activity,
    get_security_logs,
    get_security_log_count,
    get_security_log_event_types,
    log_security_event,
    get_app_configurations,
    save_app_configurations,
    get_configuration_history,
    get_data_access_summary,
    get_data_access_records,
    get_data_access_status_values,
    save_api_monitoring_result,
    get_api_monitoring_logs,
    get_api_monitoring_summary,
    get_database_monitor_snapshot,
    save_database_monitor_result,
    get_database_monitor_logs,
    get_database_monitor_summary,
    get_database_backup_overview,
    create_database_backup,
    get_database_backup_history,
    get_database_backup_file,
)
from auth import (
    authenticate_user,
    register_user,
    verify_admin_access,
    get_admin_dashboard_summary,
    get_all_users,
    activate_user,
    deactivate_user,
    delete_user_account,
)
from data import get_market_data, get_24h_stats, get_m15_klines, get_multi_market_klines
from indicators import calculate_average, calculate_indicators
from prediction import get_signal, get_demo_prediction
import free_platform
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
PAGE_ICON = LOGO_PATH if os.path.exists(LOGO_PATH) else "📈"
# =========================================================
# ANTI-CLONE: DISABLE RIGHT-CLICK + DEVTOOLS SHORTCUTS
# =========================================================
components.html("""
<script>
(function() {
  // Disable right-click context menu
  document.addEventListener('contextmenu', function(e) { e.preventDefault(); return false; });
  // Disable F12, Ctrl+Shift+I, Ctrl+Shift+J, Ctrl+U, Ctrl+S
  document.addEventListener('keydown', function(e) {
    if (e.keyCode === 123) { e.preventDefault(); return false; }
    if (e.ctrlKey && e.shiftKey && (e.keyCode === 73 || e.keyCode === 74)) { e.preventDefault(); return false; }
    if (e.ctrlKey && (e.keyCode === 85 || e.keyCode === 83)) { e.preventDefault(); return false; }
  });
  // Detect DevTools open (interval check)
  var _devt = false;
  setInterval(function() {
    var t = new Date();
    debugger;
    if (new Date() - t > 100 && !_devt) {
      _devt = true;
    }
  }, 3000);
})();
</script>
""", height=0, scrolling=False)

# =========================================================
# CENTRAL ACTIVITY TRACKING WRAPPER
# =========================================================
def _install_activity_tracking():
    def wrap(function_name, event_builder):
        original = getattr(auth, function_name, None)
        if not callable(original) or getattr(original, "_activity_wrapped", False):
            return
        def tracked(*args, **kwargs):
            result = original(*args, **kwargs)
            try:
                event = event_builder(args, kwargs, result)
                if event:
                    username, action, details = event
                    log_activity(username, action, details)
            except Exception as log_error:
                print(f"[ActivityTracking] Error in {function_name}: {log_error}")
            return result
        tracked._activity_wrapped = True
        setattr(auth, function_name, tracked)
    wrap("authenticate_user", lambda a, k, r: (
        (r.get("username") or (str(a[0]).strip() if a else "Unknown")),
        ("ADMIN_LOGIN_SUCCESS" if r.get("logged_in") and r.get("role") == "admin"
         else "USER_LOGIN_SUCCESS" if r.get("logged_in")
         else "LOGIN_FAILED"),
        "Authentication successful" if r.get("logged_in") else "Invalid credentials or inactive account"
    ))
    wrap("register_user", lambda a, k, r: (
        str(a[0]).strip() if a else "Unknown",
        "USER_REGISTERED",
        "Account registration completed" if r else "Registration was not completed"
    ) if r else None)
    wrap("activate_user", lambda a, k, r: (str(a[0]), "ACCOUNT_ACTIVATED", "Account activated") if r else None)
    wrap("deactivate_user", lambda a, k, r: (str(a[0]), "ACCOUNT_DEACTIVATED", "Account deactivated") if r else None)

_install_activity_tracking()

@st.cache_resource(show_spinner=False)
def _sync_admin_once(admin_user: str, admin_pass: str, admin_email: str, admin_mobile: str):
    """Sync admin account to SQLite once per unique Secrets configuration."""
    password_hash = auth.hash_password(admin_pass)
    try:
        database.initialize_database()
        with database.get_connection() as connection:
            existing = connection.execute(
                "SELECT username FROM users WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))",
                (admin_user,),
            ).fetchone()
            if existing:
                try:
                    connection.execute(
                        """
                        UPDATE users
                        SET email = ?, mobile = ?, password = ?, role = 'admin', active = 1, subscription = 1,
                            subscription_plan = 'Admin Unlimited'
                        WHERE username = ?
                        """,
                        (admin_email, admin_mobile, password_hash, existing["username"]),
                    )
                except Exception:
                    connection.execute(
                        """
                        UPDATE users
                        SET password = ?, role = 'admin', active = 1, subscription = 1,
                            subscription_plan = 'Admin Unlimited'
                        WHERE username = ?
                        """,
                        (password_hash, existing["username"]),
                    )
            else:
                try:
                    connection.execute(
                        """
                        INSERT INTO users (
                            username, email, mobile, password, role,
                            subscription, active, subscription_plan
                        )
                        VALUES (?, ?, ?, ?, 'admin', 1, 1, 'Admin Unlimited')
                        """,
                        (admin_user, admin_email, admin_mobile, password_hash),
                    )
                except Exception:
                    # Fallback if default email/mobile collides with an existing row
                    fallback_email = f"{admin_user.lower()}_{secrets.token_hex(3)}@admin.local" if "secrets" in dir() else f"{admin_user.lower()}@admin.local"
                    fallback_mobile = f"9{str(abs(hash(admin_user)))[:9].ljust(9, '0')}"
                    connection.execute(
                        """
                        INSERT OR REPLACE INTO users (
                            username, email, mobile, password, role,
                            subscription, active, subscription_plan
                        )
                        VALUES (?, ?, ?, ?, 'admin', 1, 1, 'Admin Unlimited')
                        """,
                        (admin_user, fallback_email, fallback_mobile, password_hash),
                    )
            connection.commit()
        auth.load_users_from_database()
    except Exception as bootstrap_err:
        print(f"[AdminBootstrap] Failed to provision admin: {bootstrap_err}")


def _bootstrap_admin_from_secrets():
    """Provision or sync the admin account from Streamlit Secrets or environment variables."""
    def _read_setting(key, default=""):
        try:
            if key in st.secrets:
                return str(st.secrets[key]).strip()
        except Exception:
            pass
        return str(os.getenv(key, default)).strip()

    admin_user = _read_setting("ADMIN_USERNAME")
    admin_pass = _read_setting("ADMIN_PASSWORD")
    if not admin_user or not admin_pass:
        return

    admin_email = _read_setting("ADMIN_EMAIL", f"{admin_user}@admin.local").lower()
    admin_mobile = _read_setting("ADMIN_MOBILE", "9999999999")
    _sync_admin_once(admin_user, admin_pass, admin_email, admin_mobile)

_bootstrap_admin_from_secrets()
# =========================================================
# STREAMLIT PAGE CONFIGURATION & FINTECH DESIGN SYSTEM
# =========================================================
# =========================================================
# ANTI-CLONE: SESSION INTEGRITY TOKEN
# =========================================================
import secrets as _secrets
if "app_integrity_token" not in st.session_state:
    st.session_state["app_integrity_token"] = _secrets.token_hex(32)
# Validate token exists (simple check — if missing someone is bypassing login flow)
if not st.session_state.get("app_integrity_token"):
    st.error("Session integrity error. Please reload the page.")
    st.stop()

st.set_page_config(
    page_title="Market Analysis | Powered by RG",
    page_icon=PAGE_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');
html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="manage-app-button"], [class*="viewerBadge"], [class*="profileContainer"], a[href*="share.streamlit.io"], .stDeployButton {
    display: none !important;
    visibility: hidden !important;
}
/* Zero-flicker smooth updates */
[data-stale="true"] {
    opacity: 1 !important;
    transition: none !important;
}
/* Anti-scrape / anti-clone protections */
body {
    -webkit-user-select: none !important;
    -moz-user-select: none !important;
    -ms-user-select: none !important;
    user-select: none !important;
}
input, textarea, [contenteditable] {
    -webkit-user-select: text !important;
    user-select: text !important;
}
.stApp {
    background-color: #080C14 !important;
    color: #E2E8F0 !important;
}
.block-container {
    max-width: 1440px !important;
    padding-top: 1.5rem !important;
    padding-bottom: 3.5rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0D1322 0%, #080C14 100%) !important;
    border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
}
[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.08) !important;
    margin: 1rem 0 !important;
}
h1, h2, h3, h4, h5, h6 {
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    color: #F8FAFC !important;
    font-weight: 700 !important;
    letter-spacing: -0.02em !important;
}
h1 {
    font-size: 2.1rem !important;
    margin-bottom: 0.25rem !important;
}
.fintech-card {
    background: #0F172A;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    padding: 1.25rem 1.5rem;
    box-shadow: 0 4px 20px -2px rgba(0, 0, 0, 0.45);
    margin-bottom: 1rem;
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}
.fintech-card:hover {
    border-color: rgba(59, 130, 246, 0.35);
    box-shadow: 0 8px 30px -4px rgba(37, 99, 235, 0.15);
}
.fintech-hero-card {
    background: radial-gradient(circle at top right, rgba(37, 99, 246, 0.15), transparent 40%),
                linear-gradient(135deg, #0F172A 0%, #0A101D 100%);
    border: 1px solid rgba(59, 130, 246, 0.25);
    border-radius: 16px;
    padding: 1.5rem 1.75rem;
    margin-bottom: 1.5rem;
    box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.5);
}
/* Kuku TV / Story TV Style Ultra-Sleek VIP Card */
.kukutv-vip-card {
    background: radial-gradient(circle at top right, rgba(245, 158, 11, 0.22), transparent 50%),
                linear-gradient(135deg, #151C2C 0%, #0C101A 100%);
    border: 2px solid #F59E0B;
    border-radius: 20px;
    padding: 2.25rem 2.5rem;
    box-shadow: 0 12px 40px -5px rgba(245, 158, 11, 0.25);
    margin: 0 auto;
    max-width: 640px;
    position: relative;
    overflow: hidden;
}
.kukutv-badge {
    background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%);
    color: #000000;
    font-weight: 800;
    font-size: 0.8rem;
    padding: 5px 16px;
    border-radius: 9999px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    display: inline-block;
}
.kukutv-price {
    font-size: 3.8rem;
    font-weight: 800;
    color: #F8FAFC;
    font-family: 'JetBrains Mono', monospace;
    line-height: 1;
}
.kukutv-strike {
    color: #64748B;
    text-decoration: line-through;
    font-size: 1.6rem;
    font-weight: 500;
    margin-right: 12px;
}
[data-testid="stMetric"] {
    background: #0F172A !important;
    border: 1px solid rgba(255, 255, 255, 0.07) !important;
    padding: 1rem 1.25rem !important;
    border-radius: 14px !important;
    box-shadow: 0 4px 15px -3px rgba(0, 0, 0, 0.35) !important;
}
[data-testid="stMetricLabel"] {
    color: #94A3B8 !important;
    font-size: 0.85rem !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.05em !important;
}
[data-testid="stMetricValue"] {
    color: #F8FAFC !important;
    font-size: 1.75rem !important;
    font-weight: 700 !important;
    font-family: 'JetBrains Mono', monospace !important;
}
.badge-bullish {
    display: inline-flex;
    align-items: center;
    background: rgba(16, 185, 129, 0.15);
    color: #10B981;
    border: 1px solid rgba(16, 185, 129, 0.35);
    padding: 0.25rem 0.75rem;
    border-radius: 9999px;
    font-weight: 700;
    font-size: 0.82rem;
}
.badge-bearish {
    display: inline-flex;
    align-items: center;
    background: rgba(239, 68, 68, 0.15);
    color: #EF4444;
    border: 1px solid rgba(239, 68, 68, 0.35);
    padding: 0.25rem 0.75rem;
    border-radius: 9999px;
    font-weight: 700;
    font-size: 0.82rem;
}
.badge-neutral {
    display: inline-flex;
    align-items: center;
    background: rgba(245, 158, 11, 0.15);
    color: #F59E0B;
    border: 1px solid rgba(245, 158, 11, 0.35);
    padding: 0.25rem 0.75rem;
    border-radius: 9999px;
    font-weight: 700;
    font-size: 0.82rem;
}
.live-dot {
    width: 8px;
    height: 8px;
    background-color: #10B981;
    border-radius: 50%;
    display: inline-block;
    margin-right: 6px;
    box-shadow: 0 0 10px #10B981;
    animation: pulse 1.8s infinite;
}
@keyframes pulse {
    0% { transform: scale(0.95); opacity: 0.8; }
    50% { transform: scale(1.2); opacity: 1; }
    100% { transform: scale(0.95); opacity: 0.8; }
}
.stButton > button {
    border-radius: 12px !important;
    font-weight: 700 !important;
    padding: 0.7rem 1.5rem !important;
    transition: all 0.2s ease !important;
}
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%) !important;
    border: 1px solid #F59E0B !important;
    color: #000000 !important;
    font-weight: 800 !important;
    box-shadow: 0 4px 15px rgba(245, 158, 11, 0.4) !important;
}
.stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg, #FBBF24 0%, #F59E0B 100%) !important;
    box-shadow: 0 6px 25px rgba(245, 158, 11, 0.6) !important;
    transform: translateY(-2px);
}
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stSelectbox > div > div {
    background-color: #0F172A !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    color: #F8FAFC !important;
    border-radius: 10px !important;
}
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background-color: #0F172A;
    padding: 6px;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.06);
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    color: #94A3B8;
    font-weight: 600;
    padding: 8px 18px;
}
.stTabs [aria-selected="true"] {
    background-color: #1E293B !important;
    color: #FFFFFF !important;
}
[data-testid="stDataFrame"], [data-testid="stTable"] {
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 12px !important;
    background-color: #0F172A !important;
}
hr {
    border: none !important;
    height: 1px !important;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.1), transparent) !important;
    margin: 1.5rem 0 !important;
}
</style>
""", unsafe_allow_html=True)
# =========================================================
# BINANCE PUBLIC MARKET DATA STREAM & WORKER
# =========================================================
BINANCE_DATA_URL = "https://data-api.binance.vision"

@st.cache_data(ttl=15, show_spinner=False)
def get_binance_klines(symbol, interval="1m", limit=1000):
    """Fetch public Binance Spot OHLCV candles for the chart (read-only)."""
    allowed_intervals = {"1m", "5m", "15m", "1h", "4h", "1d", "1w", "1M"}
    if interval not in allowed_intervals:
        raise ValueError("Unsupported chart timeframe.")
    response = requests.get(
        f"{BINANCE_DATA_URL}/api/v3/klines",
        params={"symbol": symbol, "interval": interval, "limit": min(int(limit), 1000)},
        timeout=12,
    )
    response.raise_for_status()
    raw_rows = response.json()
    return [{
        "time": int(row[0] // 1000),
        "open": float(row[1]),
        "high": float(row[2]),
        "low": float(row[3]),
        "close": float(row[4]),
        "volume": float(row[5]),
    } for row in raw_rows]

API_HEALTH_TARGETS = [
    {"service": "Binance Market Data - Ping", "url": f"{BINANCE_DATA_URL}/api/v3/ping"},
    {"service": "Binance Market Data - Server Time", "url": f"{BINANCE_DATA_URL}/api/v3/time"},
]
@st.cache_data(ttl=600)
def get_all_usdt_symbols():
    try:
        response = requests.get(f"{BINANCE_DATA_URL}/api/v3/exchangeInfo", timeout=10)
        response.raise_for_status()
        data = response.json()
        symbols = []
        for item in data.get("symbols", []):
            if (
                item.get("status") == "TRADING"
                and item.get("quoteAsset") == "USDT"
                and item.get("isSpotTradingAllowed", True)
            ):
                symbols.append(item["symbol"])
        return sorted(symbols)
    except Exception:
        return ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "ADAUSDT", "XRPUSDT"]
class LiveMarketStore:
    def __init__(self):
        self.lock = threading.Lock()
        self.market_data = {}
        self.stats = {}
        self.all_tickers = []
        self.selected_symbol = "BTCUSDT"
        self.running = True
        self.last_ticker_update = 0.0
        self.last_symbol_update = 0.0
        self.thread = threading.Thread(
            target=self._worker,
            daemon=True,
            name="MarketDataWorker",
        )
        self.thread.start()
    def set_symbol(self, symbol):
        with self.lock:
            changed = self.selected_symbol != symbol
            self.selected_symbol = symbol
        if changed:
            self.last_symbol_update = 0.0
    def _fetch_symbol(self, symbol):
        try:
            m_data = get_market_data(symbol)
            m_stats = get_24h_stats(symbol)
            if m_data and m_stats:
                with self.lock:
                    self.market_data[symbol] = m_data
                    self.stats[symbol] = m_stats
        except Exception:
            pass
    def _fetch_all_tickers(self):
        try:
            response = requests.get(f"{BINANCE_DATA_URL}/api/v3/ticker/24hr", timeout=15)
            response.raise_for_status()
            data = response.json()
            rows = []
            for item in data:
                symbol_name = item.get("symbol", "")
                if symbol_name.endswith("USDT"):
                    rows.append({
                        "Symbol": symbol_name,
                        "Price": float(item.get("lastPrice", 0)),
                        "24h Change": float(item.get("priceChangePercent", 0)),
                        "24h High": float(item.get("highPrice", 0)),
                        "24h Low": float(item.get("lowPrice", 0)),
                        "Volume": float(item.get("volume", 0)),
                        "Quote Volume": float(item.get("quoteVolume", 0)),
                    })
            if rows:
                with self.lock:
                    self.all_tickers = rows
                    self.last_ticker_update = time.time()
        except Exception:
            pass
    def _worker(self):
        while self.running:
            try:
                with self.lock:
                    selected = self.selected_symbol
                symbols_to_update = {selected, "BTCUSDT", "ETHUSDT", "BNBUSDT"}
                for sym in symbols_to_update:
                    self._fetch_symbol(sym)
                if time.time() - self.last_ticker_update >= 120:
                    self._fetch_all_tickers()
                with self.lock:
                    self.last_symbol_update = time.time()
            except Exception:
                pass
            time.sleep(20)
    def seed_symbol(self, symbol, m_data, m_stats):
        with self.lock:
            if m_data:
                self.market_data[symbol] = m_data
            if m_stats:
                self.stats[symbol] = m_stats
    def get_market_data(self, symbol):
        with self.lock:
            return self.market_data.get(symbol, [])
    def get_stats(self, symbol):
        with self.lock:
            return self.stats.get(symbol, {})
    def get_all_tickers(self):
        with self.lock:
            return list(self.all_tickers)
@st.cache_resource(show_spinner=False)
def get_live_market_store():
    return LiveMarketStore()
live_store = get_live_market_store()
def get_live_market_data(symbol):
    return live_store.get_market_data(symbol)
def get_live_24h_stats(symbol):
    return live_store.get_stats(symbol)
def get_all_usdt_market_tickers():
    return live_store.get_all_tickers()
if hasattr(st, "fragment"):
    fragment_decorator = st.fragment(run_every="20s")
elif hasattr(st, "experimental_fragment"):
    fragment_decorator = st.experimental_fragment(run_every="20s")
else:
    def fragment_decorator(func):
        return func

@st.cache_data(ttl=30, show_spinner=False)
def cached_multi_market_klines(ticker: str, interval: str = "15m", range_str: str = "5d"):
    return get_multi_market_klines(ticker, interval=interval, range_str=range_str)
# =========================================================
# SAFE URL QUERY PARAMETER HELPER
# =========================================================
def get_query_param(key):
    try:
        if hasattr(st, "query_params"):
            val = st.query_params.get(key)
            if isinstance(val, list):
                return val[0] if val else None
            return val
        elif hasattr(st, "experimental_get_query_params"):
            params = st.experimental_get_query_params()
            val = params.get(key)
            return val[0] if val else None
    except Exception:
        return None
    return None
def clear_query_params():
    try:
        if hasattr(st, "query_params"):
            st.query_params.clear()
        elif hasattr(st, "experimental_set_query_params"):
            st.experimental_set_query_params()
    except Exception:
        pass
# =========================================================
# SESSION STATE INITIALIZATION
# =========================================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "username" not in st.session_state:
    st.session_state.username = ""
if "role" not in st.session_state:
    st.session_state.role = ""
if "selected_market" not in st.session_state:
    st.session_state.selected_market = "BTCUSDT"
# =========================================================
# AUTHENTICATION PORTAL (LOGIN & REGISTRATION)
# =========================================================
if not st.session_state.logged_in:
    col_logo, col_stat = st.columns([2.5, 1])
    with col_logo:
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, width=145)
        st.markdown("""
        <div style="margin-bottom: 0.5rem;">
            <h1 style="margin: 0; font-size: 2rem;">Market Analysis</h1><div style="color:#F59E0B;font-size:0.85rem;font-weight:700;margin-top:2px;">Powered by RG</div>
            <p style="color: #94A3B8; font-size: 0.95rem;">Educational Technical Charting &amp; Market Data Analytics Software</p>
        </div>
        """, unsafe_allow_html=True)
    with col_stat:
        st.markdown("""
        <div style="text-align: right; padding-top: 10px;">
            <span class="badge-bullish">● LIVE MARKET DATA</span>
            <div style="color: #64748B; font-size: 0.8rem; margin-top: 4px;">PBKDF2-SHA256 Encrypted</div>
        </div>
        """, unsafe_allow_html=True)
    st.markdown("<hr style='margin: 1.25rem 0;'>", unsafe_allow_html=True)
    auth_container_col1, auth_container_col2, auth_container_col3 = st.columns([1, 1.8, 1])
    with auth_container_col2:
        st.markdown("""
        <div class="fintech-card" style="padding: 1.75rem 2rem;">
            <h3 style="margin-top: 0; margin-bottom: 0.5rem; text-align: center;">Sign in or create an account</h3>
            <p style="color: #94A3B8; text-align: center; font-size: 0.88rem; margin-bottom: 1.5rem;">
                Use your username and password to open the live market terminal, calculators, journal, and account settings.
            </p>
        </div>
        """, unsafe_allow_html=True)
        login_tab, signup_tab = st.tabs(["🔐 Sign In", "✨ Create New Account"])
        with login_tab:
            st.markdown("<br>", unsafe_allow_html=True)
            with st.form("login_form", clear_on_submit=False):
                login_user = st.text_input("Username or Email", placeholder="Enter your username or email", key="login_username")
                login_pass = st.text_input("Password", type="password", placeholder="••••••••", key="login_password")
                submit_login = st.form_submit_button("Sign In to Terminal", type="primary", use_container_width=True)
            if submit_login:
                _lock_until = st.session_state.get("login_locked_until", 0)
                if time.time() < _lock_until:
                    _wait_s = int(_lock_until - time.time()) + 1
                    st.error(f"Too many failed login attempts. Please wait {_wait_s} seconds before retrying.")
                else:
                    user_clean = login_user.strip()
                    auth.load_users_from_database()
                    auth_res = authenticate_user(user_clean, login_pass)
                    if auth_res.get("logged_in"):
                        st.session_state["login_fail_count"] = 0
                        st.session_state["login_locked_until"] = 0
                        st.session_state.logged_in = True
                        st.session_state.username = auth_res["username"]
                        st.session_state.role = auth_res["role"]
                        st.success("Authentication successful! Loading terminal...")
                        st.rerun()
                    else:
                        _fails = int(st.session_state.get("login_fail_count", 0)) + 1
                        st.session_state["login_fail_count"] = _fails
                        if _fails >= 5:
                            st.session_state["login_locked_until"] = time.time() + 60
                            st.session_state["login_fail_count"] = 0
                            log_security_event(user_clean or None, "LOGIN_RATE_LIMITED", "Locked 60s after 5 failed login attempts.")
                            st.error("Too many failed attempts. Login temporarily locked for 60 seconds for security.")
                        else:
                            st.error(f"Invalid username or password. ({5 - _fails} attempts remaining before temporary lock)")
        with signup_tab:
            st.markdown("<br>", unsafe_allow_html=True)
            _pending_signup = st.session_state.get("pending_signup")
            if not _pending_signup:
                with st.form("signup_form", clear_on_submit=False):
                    new_username = st.text_input("Choose Username", placeholder="e.g. trader_pro", key="signup_username")
                    new_email = st.text_input("Email Address", placeholder="name@example.com", key="signup_email")
                    _c_col1, _c_col2 = st.columns([1, 1.4])
                    with _c_col1:
                        new_country = st.selectbox(
                            "Country",
                            [
                                "India (+91)",
                                "United States (+1)",
                                "United Kingdom (+44)",
                                "UAE (+971)",
                                "Saudi Arabia (+966)",
                                "Canada (+1)",
                                "Australia (+61)",
                                "Germany (+49)",
                                "France (+33)",
                                "Singapore (+65)",
                                "Japan (+81)",
                                "Brazil (+55)",
                                "Indonesia (+62)",
                                "Malaysia (+60)",
                                "Thailand (+66)",
                                "Philippines (+63)",
                                "Nigeria (+234)",
                                "South Africa (+27)",
                                "Pakistan (+92)",
                                "Bangladesh (+880)",
                                "Nepal (+977)",
                                "Sri Lanka (+94)",
                                "Turkey (+90)",
                                "South Korea (+82)",
                                "Other / International",
                            ],
                            key="signup_country",
                        )
                    with _c_col2:
                        new_mobile = st.text_input("Mobile Number (with Country Code)", placeholder="e.g. +14155552671 or +919876543210", key="signup_mobile")
                    c_p1, c_p2 = st.columns(2)
                    with c_p1:
                        new_password = st.text_input("Create Password", type="password", placeholder="Min 8 characters", key="signup_password")
                    with c_p2:
                        confirm_password = st.text_input("Confirm Password", type="password", placeholder="Repeat password", key="signup_confirm_password")
                    submit_signup = st.form_submit_button("📧 Send Verification OTP", type="primary", use_container_width=True)
                if submit_signup:
                    if not all([new_username.strip(), new_email.strip(), new_mobile.strip(), new_password, confirm_password]):
                        st.error("Please fill in all required fields.")
                    elif len(new_password) < 8:
                        st.error("Password must be at least 8 characters long.")
                    elif new_password != confirm_password:
                        st.error("Passwords do not match. Please re-enter carefully.")
                    else:
                        _reg_err = auth.get_registration_error(
                            new_username.strip(),
                            new_email.strip(),
                            new_mobile.strip(),
                            new_password,
                        )
                        if _reg_err:
                            st.error(_reg_err)
                        else:
                            _otp_code = f"{_secrets.randbelow(900000) + 100000}"
                            _sent_ok, _sent_msg = auth.send_signup_otp_email(new_email.strip().lower(), _otp_code, new_username.strip())
                            if _sent_ok:
                                st.session_state["pending_signup"] = {
                                    "username": new_username.strip(),
                                    "email": new_email.strip().lower(),
                                    "mobile": new_mobile.strip(),
                                    "country": new_country.split(" (")[0].strip(),
                                    "password": new_password,
                                    "otp": _otp_code,
                                    "expires_at": time.time() + 300,
                                    "attempts": 0,
                                }
                                st.success(_sent_msg)
                                st.rerun()
                            else:
                                st.error(_sent_msg)
            else:
                st.info(f"📩 Enter the 6-digit OTP sent to **{_pending_signup['email']}** (valid for 5 minutes).")
                with st.form("otp_verify_form", clear_on_submit=False):
                    entered_otp = st.text_input("6-Digit Verification OTP", placeholder="123456", max_chars=6, key="signup_otp_input")
                    verify_otp_btn = st.form_submit_button("✅ Verify OTP & Create Account", type="primary", use_container_width=True)
                _oc1, _oc2 = st.columns(2)
                with _oc1:
                    if st.button("🔄 Resend OTP", use_container_width=True, key="resend_otp_btn"):
                        _new_otp = f"{_secrets.randbelow(900000) + 100000}"
                        _rs_ok, _rs_msg = auth.send_signup_otp_email(_pending_signup["email"], _new_otp, _pending_signup["username"])
                        if _rs_ok:
                            _pending_signup["otp"] = _new_otp
                            _pending_signup["expires_at"] = time.time() + 300
                            _pending_signup["attempts"] = 0
                            st.session_state["pending_signup"] = _pending_signup
                            st.success(_rs_msg)
                        else:
                            st.error(_rs_msg)
                with _oc2:
                    if st.button("← Edit Details", use_container_width=True, key="cancel_otp_btn"):
                        st.session_state.pop("pending_signup", None)
                        st.rerun()
                if verify_otp_btn:
                    if time.time() > _pending_signup["expires_at"]:
                        st.error("OTP has expired. Please click 'Resend OTP' to get a new code.")
                    elif entered_otp.strip() != _pending_signup["otp"]:
                        _pending_signup["attempts"] += 1
                        if _pending_signup["attempts"] >= 5:
                            st.session_state.pop("pending_signup", None)
                            st.error("Too many wrong OTP attempts. Please start signup again.")
                        else:
                            st.session_state["pending_signup"] = _pending_signup
                            st.error(f"Incorrect OTP. ({5 - _pending_signup['attempts']} attempts remaining)")
                    else:
                        registered = register_user(
                            _pending_signup["username"],
                            _pending_signup["email"],
                            _pending_signup["mobile"],
                            _pending_signup["password"],
                            country=_pending_signup.get("country", "Unknown"),
                        )
                        st.session_state.pop("pending_signup", None)
                        if registered:
                            st.success("🎉 Email verified & account created successfully! Please switch to 'Sign In' tab to log in.")
                        else:
                            st.error("Registration failed. Username, email, or mobile might already be registered.")
    st.markdown("<br><hr>", unsafe_allow_html=True)
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        st.markdown("<div style='font-size: 0.85rem; color: #94A3B8;'><b style='color: #F8FAFC;'>⚡ Real-time Data:</b> Live institutional market feed.</div>", unsafe_allow_html=True)
    with f_col2:
        st.markdown("<div style='font-size: 0.85rem; color: #94A3B8;'><b style='color: #F8FAFC;'>🆓 100% Free Access:</b> All charts, calculators &amp; learning tools are completely free.</div>", unsafe_allow_html=True)
    with f_col3:
        st.markdown("<div style='font-size: 0.85rem; color: #94A3B8;'><b style='color: #F8FAFC;'>📊 Technical Indicators:</b> SMA, EMA, RSI &amp; MACD learning tools.</div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    p_tab1, p_tab2, p_tab3, p_tab4 = st.tabs(["🔒 Privacy Policy", "📜 Terms & Conditions", "💸 Refund Policy", "📞 Contact Us"])
    with p_tab1:
        st.caption("**Privacy Policy:** Market Analysis (operated by **Rajput Gauravsingh**) collects only your username, email, and mobile number for account authentication and subscription management. We do not sell or share personal data with third parties. All passwords are encrypted using PBKDF2-HMAC-SHA256.")
    with p_tab2:
        st.caption("**Terms & Conditions:** Market Analysis is an educational data visualization and technical charting software operated by **Rajput Gauravsingh**. It does not offer financial advice, brokerage, or real-money trading services. By using this platform, you agree to use the analytics strictly for educational purposes.")
    with p_tab3:
        st.caption("**Refund & Cancellation Policy:** Subscription passes (e.g., 1 Week / 2 Weeks / 1 Month / 1 Year VIP Educational Pass) grant immediate digital access to charting tools. Cancellations stop future renewals. For duplicate charges or technical billing issues, contact **Rajput Gauravsingh** within 7 days for a full refund.")
    with p_tab4:
        st.caption("**Contact Us:** Legal Name / Proprietor: **Rajput Gauravsingh** | Email: gauravrajput40167@gmail.com | Response time: 24–48 business hours.")
    st.markdown("<div style='text-align:center;color:#64748B;font-size:0.78rem;margin-top:0.75rem;'><b>Disclaimer:</b> For educational and analytical purposes only. Not financial or investment advice.<br>© 2026 Market Analysis · Legal Name: <b style='color:#94A3B8;'>Rajput Gauravsingh</b> · Support: gauravrajput40167@gmail.com</div>", unsafe_allow_html=True)
    st.stop()
# =========================================================
# SIDEBAR - ACCOUNT, TELEMETRY & SUBSCRIPTION MONITOR
# =========================================================
current_user = st.session_state.username
current_role = st.session_state.role
if os.path.exists(LOGO_PATH):
    st.sidebar.image(LOGO_PATH, width=76)
st.sidebar.markdown("""
<div style="padding: 0.25rem 0 0.75rem 0;">
    <div style="font-weight: 700; color: #F8FAFC; font-size: 1.1rem; line-height: 1.2;">Market Analysis</div>
    <div style="color: #F59E0B; font-size: 0.75rem; font-weight: 700;">Powered by RG</div>
</div>
""", unsafe_allow_html=True)
role_badge = f"<span class='badge-bullish' style='font-size: 0.72rem;'>{current_role.upper()}</span>" if current_role == "admin" else "<span class='badge-neutral' style='font-size: 0.72rem;'>USER</span>"
st.sidebar.markdown(f"""
<div class="fintech-card" style="padding: 0.85rem 1rem; margin-bottom: 1rem;">
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
        <span style="font-weight: 700; color: #F8FAFC; font-size: 0.95rem;">{current_user}</span>
        {role_badge}
    </div>
    <div style="display: flex; justify-content: space-between; font-size: 0.8rem; color: #94A3B8;">
        <span>Access:</span>
        <span style='color: #10B981; font-weight: 600;'>● {'Admin Control' if current_role == 'admin' else '100% Free'}</span>
    </div>
</div>
""", unsafe_allow_html=True)
if st.sidebar.button("🚪 Sign Out", use_container_width=True):
    log_activity(
        st.session_state.username or None,
        "USER_LOGOUT",
        "User signed out" if current_role != "admin" else "Admin signed out",
    )
    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.role = ""
    st.rerun()
# =========================================================
# PAYMENT CALLBACKS DISABLED
# This build does not create or verify real-money payment transactions.
# =========================================================
# =========================================================
# ADMIN CONTROL PANEL ROUTER (ALL 10 COMPLETE MODULES)
# =========================================================
if current_role == "admin":
    if not verify_admin_access(current_user):
        st.error("Admin access denied or account disabled.")
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.role = ""
        st.rerun()
    st.sidebar.markdown("<hr>", unsafe_allow_html=True)
    st.sidebar.markdown("<div style='font-size: 0.8rem; font-weight: 700; color: #94A3B8; margin-bottom: 0.5rem; text-transform: uppercase;'>Admin Operations</div>", unsafe_allow_html=True)
    admin_menu = st.sidebar.radio(
        "Navigation",
        [
            "📊 Admin Dashboard",
            "👥 User Management",
            "🖥️ System Monitoring",
            "📋 Activity Logs",
            "🔐 Security Logs",
            "⚙️ App Configuration",
            "🗂️ Data Access",
            "🌐 API Monitoring",
            "🗄️ Database Monitoring",
            "💾 Backup Status",
            "📈 Live Market Analysis",
        ],
        key="admin_navigation_radio",
        label_visibility="collapsed",
    )
    st.sidebar.markdown("<hr>", unsafe_allow_html=True)
    st.sidebar.caption("System Mode: Admin Security Guard Active")
    # -----------------------------------------------------
    # 1. ADMIN DASHBOARD
    # -----------------------------------------------------
    if admin_menu == "📊 Admin Dashboard":
        st.markdown("""
        <div class="fintech-hero-card">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                <h1 style="margin: 0; font-size: 1.85rem;">📊 Executive Admin Dashboard</h1>
                <span class='badge-bullish'>● PLATFORM OPERATIONS &amp; ANALYTICS</span>
            </div>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">
                Real-time user growth, engagement telemetry, API health, and system diagnostics
            </p>
        </div>
        """, unsafe_allow_html=True)
        summary = get_admin_dashboard_summary(current_user) or {}
        total_users = int(summary.get("total_users", 0) or 0)
        active_users = int(summary.get("active_users", 0) or 0)
        inactive_users = max(0, total_users - active_users)
        act_count = get_activity_log_count()
        sec_count = get_security_log_count()
        db_snap = get_database_monitor_snapshot(run_integrity_check=False)
        api_sum = get_api_monitoring_summary()
        cfg_count = len(get_app_configurations() or {})

        st.subheader("👥 User Growth & Platform Engagement")
        u_c1, u_c2, u_c3, u_c4 = st.columns(4)
        u_c1.metric("Total Registered Users", f"{total_users:,}")
        u_c2.metric("Active Accounts", f"{active_users:,}")
        u_c3.metric("Inactive Accounts", f"{inactive_users:,}")
        u_c4.metric("Activity Events", f"{act_count:,}")

        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("🛡️ System Health & Operational Telemetry")
        s_c1, s_c2, s_c3, s_c4 = st.columns(4)
        s_c1.metric("Security Events", f"{sec_count:,}")
        s_c2.metric("Database Status", db_snap.get("status", "UNKNOWN"), delta=f"{db_snap.get('database_size_mb', 0):.2f} MB", delta_color="off")
        s_c3.metric("API Health Checks (UP)", f"{api_sum.get('up', 0):,} / {api_sum.get('total', 0):,}")
        s_c4.metric("Active Configurations", f"{cfg_count:,}")

        st.markdown("<br>", unsafe_allow_html=True)
        chart_c1, chart_c2 = st.columns(2)
        with chart_c1:
            st.markdown("**User Account Distribution**")
            fig_users = px.pie(
                names=["Active Users", "Inactive Users"],
                values=[active_users, inactive_users],
                hole=0.55,
                color_discrete_sequence=["#10B981", "#64748B"],
            )
            fig_users.update_layout(
                height=280,
                margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#94A3B8"),
            )
            st.plotly_chart(fig_users, use_container_width=True)

        with chart_c2:
            st.markdown("**Top Platform Activity Breakdown**")
            recent_acts = get_activity_logs(limit=200) or []
            if recent_acts:
                act_df = pd.DataFrame(recent_acts)
                if "action" in act_df.columns:
                    top_acts = act_df["action"].value_counts().head(6).reset_index()
                    top_acts.columns = ["Action", "Count"]
                    fig_act = px.bar(
                        top_acts,
                        x="Action",
                        y="Count",
                        color="Action",
                        color_discrete_sequence=["#38BDF8", "#10B981", "#F59E0B", "#818CF8", "#34D399", "#FB7185"],
                    )
                    fig_act.update_layout(
                        height=280,
                        margin=dict(l=10, r=10, t=10, b=10),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="#94A3B8"),
                        showlegend=False,
                    )
                    st.plotly_chart(fig_act, use_container_width=True)
                else:
                    st.info("No activity action breakdown available.")
            else:
                st.info("No activity events recorded yet.")

        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("🕒 Recent Platform Activity Feed")
        feed_logs = get_activity_logs(limit=8) or []
        if feed_logs:
            st.dataframe(pd.DataFrame(feed_logs), use_container_width=True, hide_index=True)
        else:
            st.info("No recent activity recorded yet.")
        st.stop()
    # -----------------------------------------------------
    # 2. USER MANAGEMENT
    # -----------------------------------------------------
    elif admin_menu == "👥 User Management":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">👥 User Directory &amp; Account Management</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Inspect registered user accounts, roles, and account status.</p>
        </div>
        """, unsafe_allow_html=True)
        users = get_all_users(current_user)
        if users:
            df = pd.DataFrame(users)
            search_username = st.text_input("🔍 Search User by Username or Email", placeholder="Type username or email...")
            if search_username:
                df = df[
                    df["username"].str.contains(search_username, case=False, na=False) |
                    df["email"].str.contains(search_username, case=False, na=False)
                ]
            display_cols = [c for c in ["username", "email", "mobile", "country", "role", "active"] if c in df.columns]
            st.dataframe(
                df[display_cols],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "username": st.column_config.TextColumn("Username"),
                    "email": st.column_config.TextColumn("Email Address"),
                    "mobile": st.column_config.TextColumn("Mobile Number"),
                    "country": st.column_config.TextColumn("Country"),
                    "role": st.column_config.TextColumn("Role"),
                    "active": st.column_config.CheckboxColumn("Account Active"),
                }
            )
            if "country" in df.columns:
                _country_counts = df["country"].fillna("Unknown").value_counts().reset_index()
                _country_counts.columns = ["Country", "Users"]
                st.caption("🌍 Users by Country:")
                st.dataframe(_country_counts, use_container_width=True, hide_index=True)
            c1, c2 = st.columns([3, 1])
            with c1:
                st.caption(f"Total matching users: {len(df):,}")
            with c2:
                st.download_button(
                    "⬇️ Export Users CSV",
                    df.to_csv(index=False).encode("utf-8-sig"),
                    file_name="users_export.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            st.markdown("<hr>", unsafe_allow_html=True)
            st.subheader("🛠️ Manage or Remove User")
            _non_admin_users = [u["username"] for u in users if str(u.get("role", "")).lower() != "admin"]
            if _non_admin_users:
                _target_u = st.selectbox("Select User Account", _non_admin_users, key="admin_manage_user_select")
                _act_c1, _act_c2, _act_c3 = st.columns(3)
                with _act_c1:
                    if st.button("✅ Activate User", use_container_width=True, key="admin_act_user_btn"):
                        if activate_user(_target_u):
                            st.success(f"User '{_target_u}' activated.")
                            time.sleep(0.6)
                            st.rerun()
                with _act_c2:
                    if st.button("⏸️ Deactivate User", use_container_width=True, key="admin_deact_user_btn"):
                        if deactivate_user(_target_u):
                            st.warning(f"User '{_target_u}' deactivated.")
                            time.sleep(0.6)
                            st.rerun()
                with _act_c3:
                    if st.button("🗑️ Delete / Remove User", type="primary", use_container_width=True, key="admin_del_user_btn"):
                        _del_ok, _del_msg = delete_user_account(current_user, _target_u)
                        if _del_ok:
                            st.success(_del_msg)
                            time.sleep(0.6)
                            st.rerun()
                        else:
                            st.error(_del_msg)
            else:
                st.info("No non-admin users to manage or delete.")
        else:
            st.info("No registered users found in SQLite database.")
        st.stop()
    # -----------------------------------------------------
    # 3. SYSTEM MONITORING
    # -----------------------------------------------------
    elif admin_menu == "🖥️ System Monitoring":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">🖥️ System Telemetry & Performance</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Real-time resource utilization, CPU, RAM and hardware runtime statistics.</p>
        </div>
        """, unsafe_allow_html=True)
        cpu_usage = psutil.cpu_percent(interval=0.5)
        memory = psutil.virtual_memory()
        col1, col2, col3 = st.columns(3)
        col1.metric("CPU Utilization", f"{cpu_usage:.1f}%")
        col2.metric("RAM In-Use", f"{memory.percent:.1f}%")
        col3.metric("Available Physical RAM", f"{memory.available / (1024 ** 3):.2f} GB")
        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("Platform System Specifications")
        sys_info = pd.DataFrame([
            {"Parameter": "Application Name", "Specification": "Market Analysis (Fintech SaaS)"},
            {"Parameter": "Framework Engine", "Specification": f"Streamlit v{st.__version__}"},
            {"Parameter": "Database Engine", "Specification": "SQLite 3 (WAL Non-Blocking Mode)"},
            {"Parameter": "Telemetry Service", "Specification": "psutil Host Diagnostics"},
            {"Parameter": "Active PID", "Specification": str(os.getpid())},
            {"Parameter": "Python Runtime", "Specification": sys.version.split()[0]},
        ])
        st.table(sys_info)
        st.stop()
    # -----------------------------------------------------
    # 4. ACTIVITY LOGS
    # -----------------------------------------------------
    elif admin_menu == "📋 Activity Logs":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">📋 Audit & Activity Logs</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Comprehensive audit trail of user actions, security events, and administrative updates.</p>
        </div>
        """, unsafe_allow_html=True)
        filter_col1, filter_col2, filter_col3 = st.columns([1.5, 1, 1])
        with filter_col1:
            username_filter = st.text_input("Search Username", placeholder="Filter by username...", key="act_user_filter")
        with filter_col2:
            action_options = ["All"] + get_activity_log_actions()
            action_filter = st.selectbox("Action Type", action_options, key="act_action_filter")
        with filter_col3:
            limit_filter = st.selectbox("Record Limit", [100, 250, 500, 1000, 5000], index=0, key="act_limit_filter")
        date_col1, date_col2, date_col3 = st.columns([1, 1, 1])
        with date_col1:
            start_filter = st.date_input("From Date", value=None, key="act_start_date")
        with date_col2:
            end_filter = st.date_input("To Date", value=None, key="act_end_date")
        with date_col3:
            st.write("")
            st.write("")
            if st.button("🔄 Refresh Activity Logs", use_container_width=True):
                st.rerun()
        start_val = start_filter.isoformat() if start_filter else None
        end_val = end_filter.isoformat() if end_filter else None
        total_matching = get_activity_log_count(username=username_filter, action=action_filter, start_date=start_val, end_date=end_val)
        logs = get_activity_logs(limit=limit_filter, username=username_filter, action=action_filter, start_date=start_val, end_date=end_val)
        m1, m2, m3 = st.columns(3)
        m1.metric("Total Activities", f"{total_matching:,}")
        m2.metric("Displayed Records", f"{len(logs):,}")
        m3.metric("Limit", f"{limit_filter:,}")
        st.markdown("<hr>", unsafe_allow_html=True)
        if logs:
            activity_df = pd.DataFrame(logs)
            st.dataframe(activity_df, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Export Activity Logs as CSV",
                activity_df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"activity_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("No activity records match the selected filters.")
        st.stop()
    # -----------------------------------------------------
    # 5. SECURITY LOGS
    # -----------------------------------------------------
    elif admin_menu == "🔐 Security Logs":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">🔐 Security Event Logs</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Authentication attempts, signature verifications, and cryptographic security events.</p>
        </div>
        """, unsafe_allow_html=True)
        f1, f2 = st.columns(2)
        with f1:
            security_user = st.text_input("Filter by Username", key="sec_user_filter")
        with f2:
            event_types = ["All"] + get_security_log_event_types()
            security_event = st.selectbox("Security Event Type", event_types, key="sec_event_filter")
        total = get_security_log_count(username=security_user, event_type=security_event)
        security_rows = get_security_logs(limit=500, username=security_user, event_type=security_event)
        m1, m2 = st.columns(2)
        m1.metric("Matching Security Events", f"{total:,}")
        m2.metric("Displayed Events", f"{len(security_rows):,}")
        st.markdown("<hr>", unsafe_allow_html=True)
        if security_rows:
            security_df = pd.DataFrame(security_rows)
            st.dataframe(security_df, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Export Security Logs (CSV)",
                security_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="security_logs.csv",
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("No security events recorded matching criteria.")
        st.stop()
    # -----------------------------------------------------
    # 6. APP CONFIGURATION (FULL INTERACTIVE FORM)
    # -----------------------------------------------------
    elif admin_menu == "⚙️ App Configuration":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">⚙️ Application Global Configuration</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Manage application preferences. Changes are stored in SQLite with full audit history.</p>
        </div>
        """, unsafe_allow_html=True)
        try:
            config_rows = get_app_configurations()
            cfg = {key: row["config_value"] for key, row in config_rows.items()}
            with st.form("app_configuration_form"):
                st.subheader("General Settings")
                c1, c2 = st.columns(2)
                with c1:
                    app_name = st.text_input("Application Name", cfg.get("app_name", "Market Analysis"), max_chars=100)
                    support_email = st.text_input("Support Email", cfg.get("support_email", "support@market.terminal"))
                    currency_list = ["INR", "USD", "EUR", "GBP"]
                    currency_idx = currency_list.index(cfg.get("currency", "INR")) if cfg.get("currency", "INR") in currency_list else 0
                    currency = st.selectbox("Display Currency", currency_list, index=currency_idx)
                with c2:
                    app_description = st.text_area("Application Description", cfg.get("app_description", "Quantitative Market Analytics Terminal"), max_chars=300)
                    tz_list = ["Asia/Kolkata", "UTC", "Asia/Dubai", "Europe/London", "America/New_York"]
                    tz_idx = tz_list.index(cfg.get("timezone", "Asia/Kolkata")) if cfg.get("timezone", "Asia/Kolkata") in tz_list else 0
                    timezone_val = st.selectbox("Timezone", tz_list, index=tz_idx)
                st.markdown("<hr>", unsafe_allow_html=True)
                st.subheader("Application Controls")
                c1, c2 = st.columns(2)
                with c1:
                    maintenance = st.checkbox("Maintenance Mode", cfg.get("maintenance_mode", "false") == "true")
                    registration = st.checkbox("Allow New Registrations", cfg.get("registration_enabled", "true") == "true")
                    login_enabled = st.checkbox("Allow User Login", cfg.get("login_enabled", "true") == "true")
                with c2:
                    ref_list = [5, 10, 15, 30, 60]
                    cur_ref = int(cfg.get("refresh_interval", "5")) if str(cfg.get("refresh_interval", "5")).isdigit() else 5
                    refresh_idx = ref_list.index(cur_ref) if cur_ref in ref_list else 0
                    refresh = st.selectbox("Dashboard Refresh Interval (seconds)", ref_list, index=refresh_idx)
                st.markdown("<hr>", unsafe_allow_html=True)
                st.subheader("Notification Preferences")
                n1, n2 = st.columns(2)
                with n1:
                    notify_login = st.checkbox("Log-in Notifications", cfg.get("notification_login", "true") == "true")
                with n2:
                    notify_registration = st.checkbox("Registration Notifications", cfg.get("notification_registration", "true") == "true")
                submitted = st.form_submit_button("💾 Save Configuration Changes", type="primary", use_container_width=True)
                if submitted:
                    if not app_name.strip():
                        st.error("Application Name cannot be empty.")
                    else:
                        values = {
                            "app_name": app_name.strip(),
                            "app_description": app_description.strip(),
                            "support_email": support_email.strip(),
                            "currency": currency,
                            "timezone": timezone_val,
                            "maintenance_mode": str(maintenance).lower(),
                            "registration_enabled": str(registration).lower(),
                            "login_enabled": str(login_enabled).lower(),
                            "subscription_enabled": "false",
                            "refresh_interval": str(refresh),
                            "notification_login": str(notify_login).lower(),
                            "notification_registration": str(notify_registration).lower(),
                        }
                        save_app_configurations(values, current_user)
                        log_activity(current_user, "APP_CONFIGURATION_UPDATED", "Updated system configurations.")
                        st.success("Application configuration saved successfully!")
                        time.sleep(1)
                        st.rerun()
            st.markdown("<hr>", unsafe_allow_html=True)
            st.subheader("Configuration Audit Trail")
            history = get_configuration_history(100)
            if history:
                st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
            else:
                st.info("No configuration changes recorded yet.")
        except Exception as error:
            st.error(f"Unable to load App Configuration: {error}")
        st.stop()
    # -----------------------------------------------------
    # 7. DATA ACCESS (TABLE EXPLORER & CSV EXPORTER)
    # -----------------------------------------------------
    elif admin_menu == "🗂️ Data Access":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">🗂️ Read-Only Data Explorer</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Direct read-only inspection of SQLite system collections. Sensitive credentials are hidden.</p>
        </div>
        """, unsafe_allow_html=True)
        try:
            _raw_summary = get_data_access_summary()
            _hidden_ds = {"Payments", "Withdrawals", "Subscription Plans", "Ledger", "Payment Attempts"}
            summary = {k: v for k, v in _raw_summary.items() if k not in _hidden_ds}
            metric_cols = st.columns(4)
            for index, (label, count) in enumerate(summary.items()):
                metric_cols[index % 4].metric(label, f"{count:,}")
            st.markdown("<hr>", unsafe_allow_html=True)
            dataset = st.selectbox("Select Data Collection", list(summary.keys()), key="data_access_dataset")
            f1, f2, f3 = st.columns([2, 1, 1])
            with f1:
                search_text = st.text_input("Search records", placeholder="Filter username, email, ID...", key="data_access_search")
            with f2:
                status_values = ["All"] + get_data_access_status_values(dataset)
                status_filter = st.selectbox("Status Filter", status_values, key="data_access_status")
            with f3:
                row_limit = st.selectbox("Rows to display", [100, 250, 500, 1000], index=1, key="data_access_limit")
            date_start = date_end = None
            if dataset in ["Activity Logs", "Security Logs"]:
                d1, d2 = st.columns(2)
                with d1:
                    date_start = st.date_input("From date", value=None, key="da_start_date")
                with d2:
                    date_end = st.date_input("To date", value=None, key="da_end_date")
            records = get_data_access_records(
                dataset=dataset,
                search_text=search_text,
                status=status_filter,
                start_date=date_start.isoformat() if date_start else None,
                end_date=date_end.isoformat() if date_end else None,
                limit=row_limit,
            )
            st.subheader(f"{dataset} Records")
            if records:
                data_frame = pd.DataFrame(records)
                st.dataframe(data_frame, use_container_width=True, hide_index=True)
                st.download_button(
                    f"⬇️ Export {dataset} (CSV)",
                    data_frame.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"{dataset.lower().replace(' ', '_')}_export.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            else:
                st.info("No records found for the selected criteria.")
        except Exception as error:
            st.error(f"Unable to load Data Access: {error}")
        st.stop()
    # -----------------------------------------------------
    # 8. API MONITORING
    # -----------------------------------------------------
    elif admin_menu == "🌐 API Monitoring":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">🌐 External API Availability Monitor</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Verify external market data endpoint reachability, HTTP latency, and status codes.</p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("▶ Run Full API Health Checks", type="primary"):
            progress = st.progress(0)
            for check_index, target in enumerate(API_HEALTH_TARGETS):
                started = time.perf_counter()
                http_status = None
                try:
                    res = requests.get(target["url"], timeout=6)
                    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                    http_status = int(res.status_code)
                    result_status = "UP" if res.ok else "DOWN"
                    msg = "Endpoint responded successfully." if res.ok else f"HTTP {http_status}"
                except Exception as err:
                    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                    result_status = "DOWN"
                    msg = str(err)
                save_api_monitoring_result(
                    service_name=target["service"],
                    endpoint=target["url"],
                    status=result_status,
                    http_status=http_status,
                    response_ms=elapsed_ms,
                    message=msg
                )
                progress.progress((check_index + 1) / len(API_HEALTH_TARGETS))
            st.success("API health checks completed successfully!")
        summary = get_api_monitoring_summary()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Checks", f"{summary['total']:,}")
        m2.metric("Successful Checks", f"{summary['up']:,}")
        m3.metric("Issues", f"{summary['issues']:,}")
        avg_resp = f"{summary['avg_response_ms']:.2f} ms" if summary.get("avg_response_ms") is not None else "N/A"
        m4.metric("Avg Response Time", avg_resp)
        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("API Monitoring History")
        f1, f2, f3 = st.columns([2, 1, 1])
        with f1:
            service_filter = st.selectbox("Service", ["All"] + [item["service"] for item in API_HEALTH_TARGETS], key="api_srv_filter")
        with f2:
            status_filter = st.selectbox("Result Status", ["All", "UP", "DOWN", "ERROR"], key="api_res_filter")
        with f3:
            hist_limit = st.selectbox("Row Limit", [25, 50, 100, 250, 500], index=2, key="api_lim_filter")
        api_logs = get_api_monitoring_logs(limit=hist_limit, service_name=service_filter, status=status_filter)
        if api_logs:
            api_frame = pd.DataFrame(api_logs)
            st.dataframe(api_frame, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Export API Monitoring Logs",
                api_frame.to_csv(index=False).encode("utf-8-sig"),
                file_name="api_monitoring_history.csv",
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("No API checks recorded yet. Press the button above to run checks.")
        st.stop()
    # -----------------------------------------------------
    # 9. DATABASE MONITORING
    # -----------------------------------------------------
    elif admin_menu == "🗄️ Database Monitoring":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">🗄️ SQLite Database Health & Diagnostics</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Integrity diagnostics, table row counts, file size metrics, and connection latency.</p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("▶ Run Full Database Integrity Check", type="primary"):
            snap = get_database_monitor_snapshot(run_integrity_check=True)
            save_database_monitor_result(snap)
            if snap["status"] == "HEALTHY":
                st.success("Database check passed! Integrity verified.")
            else:
                st.error(f"Database alert: {snap.get('message')}")
        current_snap = get_database_monitor_snapshot(run_integrity_check=False)
        db_sum = get_database_monitor_summary()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Database Health", current_snap["status"])
        c2.metric("Database File Size", f"{current_snap['database_size_mb']:.3f} MB")
        c3.metric("Tracked Tables", f"{current_snap['table_count']:,}")
        c4.metric("Total Records", f"{current_snap['total_rows']:,}")
        c5, c6, c7 = st.columns(3)
        c5.metric("Query Latency", f"{current_snap['response_ms']:.2f} ms")
        c6.metric("Journal Mode", current_snap["journal_mode"])
        c7.metric("Logged Audits", f"{db_sum['total']:,}")
        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("Database Table Records Overview")
        if current_snap.get("table_counts"):
            _hidden_tbls = {"payments", "payment_attempts", "withdrawals", "subscription_plans", "ledger_entries", "payout_events"}
            tbl_df = pd.DataFrame([
                {"Table Name": k, "Row Count": v}
                for k, v in current_snap["table_counts"].items()
                if k not in _hidden_tbls
            ])
            st.dataframe(tbl_df, use_container_width=True, hide_index=True)
        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("Database Diagnostics History")
        db_logs = get_database_monitor_logs(limit=100)
        if db_logs:
            st.dataframe(pd.DataFrame(db_logs), use_container_width=True, hide_index=True)
        else:
            st.info("No database diagnostics history found.")
        st.stop()
    # -----------------------------------------------------
    # 10. BACKUP STATUS (BACKUP CREATION & DOWNLOADS)
    # -----------------------------------------------------
    elif admin_menu == "💾 Backup Status":
        st.markdown("""
        <div class="fintech-hero-card">
            <h1 style="margin: 0; font-size: 1.85rem;">💾 SQLite Backup & Disaster Recovery</h1>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">Atomic online backups, disaster snapshots, and point-in-time restore downloads.</p>
        </div>
        """, unsafe_allow_html=True)
        overview = get_database_backup_overview()
        c1, c2, c3 = st.columns(3)
        c1.metric("Database Size", f"{overview['database_size_mb']:.3f} MB")
        c2.metric("Available Backups", f"{overview['total_backups']:,}")
        c3.metric("Database Integrity", "HEALTHY" if overview["database_exists"] else "MISSING")
        st.caption(f"Storage Directory: `{overview['backup_directory']}`")
        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("Generate On-Demand Backup")
        if st.button("📦 Create Instant Database Backup", type="primary"):
            with st.spinner("Generating atomic SQLite backup..."):
                res = create_database_backup()
            st.success(f"Backup created: {res['file_name']} ({res['size_mb']:.3f} MB)")
            st.rerun()
        st.markdown("<hr>", unsafe_allow_html=True)
        st.subheader("Backup History & File Retrieval")
        history = get_database_backup_history()
        if history:
            b_df = pd.DataFrame(history)
            st.dataframe(b_df, use_container_width=True, hide_index=True)
            st.markdown("<br>", unsafe_allow_html=True)
            st.subheader("📥 Download Backup File (.db)")
            backup_names = [h["File Name"] for h in history]
            selected_b = st.selectbox("Select Backup to Download", backup_names)
            if selected_b:
                try:
                    b_path = get_database_backup_file(selected_b)
                    with open(b_path, "rb") as f:
                        f_bytes = f.read()
                    st.download_button(
                        f"⬇️ Download {selected_b}",
                        data=f_bytes,
                        file_name=selected_b,
                        mime="application/octet-stream",
                        use_container_width=True
                    )
                except Exception as err:
                    st.error(f"Unable to read backup file: {err}")
        else:
            st.info("No backups exist yet. Click the button above to create your first backup.")
        st.stop()
# =========================================================
# 100% FREE PLATFORM ACCESS (NO PAYWALL / NO PAID PLANS)
# =========================================================
free_platform.inject_seo_meta()

# =========================================================
# MARKET SETTINGS & TARGET CONTROLS (SIDEBAR)
# =========================================================
st.sidebar.markdown("<hr>", unsafe_allow_html=True)
st.sidebar.markdown("<div style='font-size: 0.8rem; font-weight: 700; color: #94A3B8; margin-bottom: 0.5rem; text-transform: uppercase;'>Market Controls</div>", unsafe_allow_html=True)
market_symbols = get_all_usdt_symbols()
if not market_symbols:
    market_symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]
if st.session_state.selected_market not in market_symbols:
    st.session_state.selected_market = market_symbols[0]
symbol = st.sidebar.selectbox(
    "Active Asset Pair",
    market_symbols,
    index=market_symbols.index(st.session_state.selected_market),
    key="active_symbol_selector",
)
st.session_state.selected_market = symbol
live_store.set_symbol(symbol)
coin_name = symbol.replace("USDT", "")
# Initial seed check
initial_market_data = get_live_market_data(symbol)
initial_stats = get_live_24h_stats(symbol)
if not initial_market_data or not initial_stats:
    try:
        if not initial_market_data:
            initial_market_data = get_market_data(symbol)
        if not initial_stats:
            initial_stats = get_24h_stats(symbol)
        live_store.seed_symbol(symbol, initial_market_data, initial_stats)
    except Exception:
        pass
initial_price = float(initial_market_data[-1]["price"]) if initial_market_data else 0.0
if st.session_state.get("target_market") != symbol or "target_price" not in st.session_state:
    st.session_state.target_market = symbol
    st.session_state.target_price = initial_price
st.sidebar.number_input(
    "Target Alert Level ($)",
    min_value=0.0,
    format="%.2f",
    key="target_price",
)
if st.sidebar.button("🔄 Instant Manual Refresh", use_container_width=True):
    st.rerun()
# =========================================================
# SIDEBAR LIVE MINI TICKER (STREAMLIT FRAGMENT)
# =========================================================
@fragment_decorator
def render_sidebar_metrics():
    market_data = get_live_market_data(symbol)
    stats = get_live_24h_stats(symbol)
    if not market_data or not stats:
        st.sidebar.caption("Connecting to real-time feed...")
        return
    cur_p = float(market_data[-1]["price"])
    avg_p = float(calculate_average(market_data))
    sig = get_signal(cur_p, avg_p)
    chg = float(stats["price_change_percent"])
    tgt = float(st.session_state.get("target_price", cur_p))
    st.sidebar.markdown(f"""
    <div style="background: #0F172A; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 10px; padding: 12px; margin-top: 10px;">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <span style="font-weight: 700; color: #F8FAFC; font-size: 1.1rem;">{coin_name}</span>
            <span style="font-family: 'JetBrains Mono', monospace; font-size: 1.1rem; font-weight: 700; color: #F8FAFC;">${cur_p:,.2f}</span>
        </div>
        <div style="display: flex; justify-content: space-between; font-size: 0.8rem; margin-top: 6px;">
            <span style="color: #94A3B8;">24h Delta:</span>
            <span style="color: {'#10B981' if chg >= 0 else '#EF4444'}; font-weight: 600;">{chg:+.2f}%</span>
        </div>
        <div style="display: flex; justify-content: space-between; font-size: 0.8rem; margin-top: 4px;">
            <span style="color: #94A3B8;">Signal:</span>
            <span style="font-weight: 700; color: {'#10B981' if sig == 'BULLISH' else '#EF4444' if sig == 'BEARISH' else '#F59E0B'};">{sig}</span>
        </div>
        <div style="display: flex; justify-content: space-between; font-size: 0.8rem; margin-top: 4px;">
            <span style="color: #94A3B8;">Target Status:</span>
            <span style="color: {'#10B981' if tgt > 0 and cur_p >= tgt else '#94A3B8'}; font-weight: 600;">
                {'Target Met' if tgt > 0 and cur_p >= tgt else 'Pending'}
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)
render_sidebar_metrics()

# =========================================================
# USER WORKSPACE NAVIGATION (TERMINAL vs ACCOUNT & SETTINGS)
# =========================================================
st.sidebar.markdown("<hr>", unsafe_allow_html=True)
user_nav = st.sidebar.radio(
    "Workspace",
    [
        "📈 Live Market Terminal",
        "🧮 Trading Calculators",
        "📓 Trade Journal & Checklist",
        "📚 Learn Technical Analysis",
        "🕒 Market Timings & Holidays",
        "⭐ Watchlist",
        "📅 Economic Calendar",
        "ℹ️ About & Legal",
        "⚙️ Account & Settings",
    ],
    key="user_workspace_nav",
    label_visibility="collapsed",
)
free_platform.render_ad_slot("sidebar_desktop_unit", "Sidebar", min_height=200, is_sidebar=True)

if user_nav == "🧮 Trading Calculators":
    free_platform.render_calculators_page()
    free_platform.render_community_and_footer()
    st.stop()

if user_nav == "📓 Trade Journal & Checklist":
    free_platform.render_journal_page()
    free_platform.render_community_and_footer()
    st.stop()

if user_nav == "📚 Learn Technical Analysis":
    free_platform.render_learn_page()
    free_platform.render_community_and_footer()
    st.stop()

if user_nav == "🕒 Market Timings & Holidays":
    free_platform.render_market_timings_page()
    free_platform.render_community_and_footer()
    st.stop()

if user_nav == "ℹ️ About & Legal":
    free_platform.render_about_legal_page()
    free_platform.render_community_and_footer()
    st.stop()

if user_nav == "⭐ Watchlist":
    st.markdown("""
    <div class="fintech-hero-card">
        <h1 style="margin: 0; font-size: 1.85rem;">⭐ My Crypto Watchlist</h1>
        <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">
            Track your favorite global market pairs with live 24h prices and quick chart switching.
        </p>
    </div>
    """, unsafe_allow_html=True)
    if "user_watchlist" not in st.session_state:
        st.session_state.user_watchlist = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]
    all_syms = get_all_usdt_symbols() or ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]
    w_c1, w_c2 = st.columns([3, 1])
    with w_c1:
        add_sym = st.selectbox("Add Pair to Watchlist", [s for s in all_syms if s not in st.session_state.user_watchlist] or all_syms)
    with w_c2:
        st.write("")
        st.write("")
        if st.button("➕ Add Pair", use_container_width=True, type="primary"):
            if add_sym not in st.session_state.user_watchlist:
                st.session_state.user_watchlist.append(add_sym)
                st.rerun()

    tickers = {t["Symbol"]: t for t in get_all_usdt_market_tickers()}
    for w_sym in list(st.session_state.user_watchlist):
        t = tickers.get(w_sym, {})
        price = t.get("Price", 0.0)
        chg = t.get("24h Change", 0.0)
        c1, c2, c3, c4 = st.columns([2, 1.5, 1.5, 1])
        c1.markdown(f"**{w_sym}**")
        c2.markdown(f"`${price:,.4f}`" if price else "Syncing...")
        chg_color = "#10B981" if chg >= 0 else "#EF4444"
        c3.markdown(f"<span style='color:{chg_color};font-weight:700;'>{chg:+.2f}%</span>", unsafe_allow_html=True)
        if c4.button("🗑️", key=f"rm_{w_sym}"):
            st.session_state.user_watchlist.remove(w_sym)
            st.rerun()
    st.stop()

if user_nav == "📅 Economic Calendar":
    st.markdown("""
    <div class="fintech-hero-card">
        <h1 style="margin: 0; font-size: 1.85rem;">📅 Economic Calendar</h1>
        <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">
            Live global macroeconomic events that impact crypto and financial markets.
        </p>
    </div>
    """, unsafe_allow_html=True)
    components.html("""
    <div class="tradingview-widget-container">
      <div class="tradingview-widget-container__widget"></div>
      <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-events.js" async>
      {
        "colorTheme": "dark",
        "isTransparent": true,
        "width": "100%",
        "height": "650",
        "locale": "en",
        "importanceFilter": "-1,0,1"
      }
      </script>
    </div>
    """, height=670)
    st.stop()

if user_nav == "⚙️ Account & Settings":
    st.markdown("""
    <div class="fintech-hero-card">
        <h1 style="margin: 0; font-size: 1.85rem;">⚙️ Account & Settings</h1>
        <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 0.9rem;">
            Manage your profile and security preferences.
        </p>
    </div>
    """, unsafe_allow_html=True)

    user_rec = auth.USER_DATA.get(current_user, {})
    p_col1, p_col2 = st.columns(2)
    with p_col1:
        st.markdown(f"""
        <div class="fintech-card">
            <h3 style="margin-top:0;">👤 Profile Details</h3>
            <p><b>Username:</b> {current_user}</p>
            <p><b>Email:</b> {user_rec.get('email', 'N/A')}</p>
            <p><b>Mobile:</b> {user_rec.get('mobile', 'N/A')}</p>
            <p><b>Role:</b> {current_role.upper()}</p>
        </div>
        """, unsafe_allow_html=True)
    with p_col2:
        st.markdown(f"""
        <div class="fintech-card">
            <h3 style="margin-top:0;">🆓 Account Access</h3>
            <p><b>Access Tier:</b> {'Admin Control' if current_role == 'admin' else '100% Free Forever'}</p>
            <p><b>Status:</b> Active (All Tools Unlocked)</p>
            <p><b>Features:</b> Live Charts, Indicators, Calculators, Journal &amp; Guides</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    st.subheader("🔐 Change Password")
    with st.form("change_password_form"):
        cur_pw = st.text_input("Current Password", type="password")
        new_pw = st.text_input("New Password (min 8 chars)", type="password")
        cnf_pw = st.text_input("Confirm New Password", type="password")
        if st.form_submit_button("Update Password", type="primary"):
            stored_pw = user_rec.get("password", "")
            if not auth.verify_password(cur_pw, stored_pw):
                st.error("Current password is incorrect.")
            elif len(new_pw) < 8:
                st.error("New password must be at least 8 characters.")
            elif new_pw != cnf_pw:
                st.error("New passwords do not match.")
            else:
                new_hash = auth.hash_password(new_pw)
                with database.get_connection() as conn:
                    conn.execute("UPDATE users SET password = ? WHERE username = ?", (new_hash, current_user))
                    conn.commit()
                if current_user in auth.USER_DATA:
                    auth.USER_DATA[current_user]["password"] = new_hash
                log_activity(current_user, "PASSWORD_CHANGED", "User updated password from Account & Settings.")
                st.success("Password updated successfully!")
    st.stop()

# =========================================================
# MAIN LIVE MARKET DASHBOARD (STREAMLIT FRAGMENT)
# =========================================================
@fragment_decorator
def render_main_market_dashboard():
    market_data = get_live_market_data(symbol)
    stats = get_live_24h_stats(symbol)
    if not market_data or not stats:
        st.info("⚡ Synchronizing real-time market data feed. The dashboard will populate momentarily.")
        return
    current_price = float(market_data[-1]["price"])
    average = float(calculate_average(market_data))
    signal = get_signal(current_price, average)
    indicator_values = calculate_indicators(market_data)
    demo_prediction = get_demo_prediction(current_price, indicator_values)
    price_change_24h = float(stats["price_change_percent"])
    high_price = float(stats["high_price"])
    low_price = float(stats["low_price"])
    volume_24h = float(stats["volume"])
    target_price = float(st.session_state.get("target_price", current_price))
    price_difference = ((current_price - average) / average * 100) if average else 0.0
    # -----------------------------------------------------
    # TOP HEADER & HERO SUMMARY BAR
    # -----------------------------------------------------
    top_col1, top_col2 = st.columns([2.5, 1.2])
    with top_col1:
        st.markdown(f"""
        <div style="display: flex; align-items: baseline; gap: 14px;">
            <h1 style="margin: 0; font-size: 2.2rem;">{coin_name} <span style="font-size: 1.2rem; color: #64748B;">/ USDT</span></h1>
            <span class="badge-bullish" style="vertical-align: middle;">● 100% FREE · LIVE</span>
            <span style="color: #64748B; font-size: 0.85rem;"><span class="live-dot"></span> LIVE AUTO-REFRESH (5s)</span>
        </div>
        """, unsafe_allow_html=True)
    with top_col2:
        st.markdown(f"""
        <div style="text-align: right; padding-top: 4px;">
            <div style="color: #94A3B8; font-size: 0.8rem;">Last Synchronized</div>
            <div style="font-family: 'JetBrains Mono', monospace; font-size: 1rem; color: #F8FAFC; font-weight: 600;">
                {datetime.now().strftime('%H:%M:%S')} UTC
            </div>
        </div>
        """, unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    free_platform.render_ad_slot("navbar_top_banner", "Top Banner", min_height=85)
    # -----------------------------------------------------
    # 4 CORE METRIC CARDS
    # -----------------------------------------------------
    m_col1, m_col2, m_col3, m_col4 = st.columns(4)
    with m_col1:
        st.metric(
            label="Current Spot Price",
            value=f"${current_price:,.2f}",
            delta=f"{price_change_24h:+.2f}% (24h)",
            delta_color="normal",
        )
    with m_col2:
        st.metric(
            label="Recent Mean Average",
            value=f"${average:,.2f}",
            delta=f"{price_difference:+.2f}% vs Mean",
            delta_color="off",
        )
    with m_col3:
        st.metric(
            label="24h High Range",
            value=f"${high_price:,.2f}",
            delta=f"{(current_price - high_price)/high_price*100:+.2f}% from High",
            delta_color="inverse",
        )
    with m_col4:
        st.metric(
            label="24h Base Volume",
            value=f"{volume_24h:,.2f} {coin_name}",
            delta=f"Low: ${low_price:,.2f}",
            delta_color="off",
        )
    st.markdown("<br>", unsafe_allow_html=True)
    # -----------------------------------------------------
    # ALGORITHMIC MOMENTUM & TECHNICAL INDICATORS SECTION
    # -----------------------------------------------------
    sig_col, ind_col = st.columns([1.2, 2.2])
    with sig_col:
        # Use multi-factor algorithmic signal (not simple SMA cross) for badge
        _display_signal = demo_prediction.get("signal", signal)
        if _display_signal == "BULLISH":
            badge_html = "<span class='badge-bullish' style='font-size: 1rem;'>▲ BULLISH MOMENTUM</span>"
            border_glow = "border-color: rgba(16, 185, 129, 0.4);"
        elif _display_signal == "BEARISH":
            badge_html = "<span class='badge-bearish' style='font-size: 1rem;'>▼ BEARISH PRESSURE</span>"
            border_glow = "border-color: rgba(239, 68, 68, 0.4);"
        elif _display_signal == "NEUTRAL":
            badge_html = "<span class='badge-neutral' style='font-size: 1rem;'>◆ NEUTRAL CONSOLIDATION</span>"
            border_glow = "border-color: rgba(245, 158, 11, 0.4);"
        else:
            # Fallback: show Bearish/Bullish/Neutral based on simple signal
            if signal == "BULLISH":
                badge_html = "<span class='badge-bullish' style='font-size: 1rem;'>▲ BULLISH MOMENTUM</span>"
                border_glow = "border-color: rgba(16, 185, 129, 0.4);"
            elif signal == "BEARISH":
                badge_html = "<span class='badge-bearish' style='font-size: 1rem;'>▼ BEARISH PRESSURE</span>"
                border_glow = "border-color: rgba(239, 68, 68, 0.4);"
            else:
                badge_html = "<span class='badge-neutral' style='font-size: 1rem;'>◆ NEUTRAL CONSOLIDATION</span>"
                border_glow = "border-color: rgba(245, 158, 11, 0.4);"
        st.markdown(f"""
        <div class="fintech-card" style="height: 100%; {border_glow}">
            <div style="font-size: 0.8rem; color: #94A3B8; text-transform: uppercase; font-weight: 700; margin-bottom: 8px;">
                Quantitative Momentum Engine
            </div>
            <div style="margin-bottom: 12px;">{badge_html}</div>
            <div style="font-size: 0.95rem; color: #E2E8F0; margin-bottom: 10px;">
                <b>Algorithmic Model:</b> {demo_prediction['signal']}
            </div>
            <div style="font-size: 0.85rem; color: #94A3B8; line-height: 1.5;">
                {demo_prediction['reason']}
            </div>
            <div style="margin-top: 14px; padding-top: 10px; border-top: 1px solid rgba(255,255,255,0.06); font-size: 0.78rem; color: #64748B;">
                *Institutional quantitative scoring based on mathematical kline momentum.
            </div>
        </div>
        """, unsafe_allow_html=True)
    with ind_col:
        sma_val = indicator_values.get("sma_14")
        ema_val = indicator_values.get("ema_14")
        rsi_val = indicator_values.get("rsi_14")
        macd_val = indicator_values.get("macd")
        st.markdown("""
        <div class="fintech-card">
            <div style="font-size: 0.8rem; color: #94A3B8; text-transform: uppercase; font-weight: 700; margin-bottom: 12px;">
                Technical Indicator Suite (14-Period & Momentum)
            </div>
        """, unsafe_allow_html=True)
        i_c1, i_c2, i_c3 = st.columns(3)
        with i_c1:
            st.metric("SMA (14)", f"${sma_val:,.2f}" if sma_val else "N/A")
            st.metric("EMA (14)", f"${ema_val:,.2f}" if ema_val else "N/A")
        with i_c2:
            rsi_text = f"{rsi_val:.2f}" if rsi_val else "N/A"
            rsi_badge = "Neutral"
            if rsi_val and rsi_val > 70:
                rsi_badge = "Overbought (>70)"
            elif rsi_val and rsi_val < 30:
                rsi_badge = "Oversold (<30)"
            st.metric("RSI (14)", rsi_text, delta=rsi_badge, delta_color="off")
        with i_c3:
            if macd_val and isinstance(macd_val, dict):
                st.metric("MACD Line", f"{macd_val['macd']:.4f}")
                st.metric("Histogram", f"{macd_val['histogram']:+.4f}", delta=f"Signal: {macd_val['signal']:.4f}")
            else:
                st.metric("MACD", "Insufficient Data")
        st.markdown("</div>", unsafe_allow_html=True)
    st.markdown("<hr>", unsafe_allow_html=True)

# =========================================================
# LIVE CANDLESTICK CHART (ISOLATED FROM 5s FRAGMENT RELOAD)
# =========================================================
def render_live_candlestick_chart():
    st.markdown("<div style='font-size:0.85rem;font-weight:700;color:#94A3B8;text-transform:uppercase;margin-bottom:6px;'>🌐 Multi-Market Chart Explorer</div>", unsafe_allow_html=True)
    _mc1, _mc2, _mc3 = st.columns([1.3, 1.5, 1.2])
    with _mc1:
        _mkt_cat = st.selectbox(
            "Market / Exchange",
            [
                "Crypto (Spot)",
                "Global Indices (World)",
                "Forex (All Major & INR)",
                "Commodities (Metals, Energy & Agri)",
                "Indian Market (NSE / BSE)",
                "US Stocks & ETFs",
                "European & UK Stocks",
                "Asian & Global Stocks",
                "Bonds & Futures",
                "Custom Ticker",
            ],
            key="multi_mkt_cat",
        )
    _PRESETS = {
        "Global Indices (World)": {
            "S&P 500 (USA)": "^GSPC",
            "NASDAQ 100 (USA)": "^NDX",
            "Dow Jones 30 (USA)": "^DJI",
            "Russell 2000 (USA)": "^RUT",
            "NIFTY 50 (India)": "^NSEI",
            "BANK NIFTY (India)": "^NSEBANK",
            "SENSEX (India)": "^BSESN",
            "FTSE 100 (UK)": "^FTSE",
            "DAX 40 (Germany)": "^GDAXI",
            "CAC 40 (France)": "^FCHI",
            "Nikkei 225 (Japan)": "^N225",
            "Hang Seng (Hong Kong)": "^HSI",
            "Shanghai Composite (China)": "000001.SS",
            "KOSPI (South Korea)": "^KS11",
            "ASX 200 (Australia)": "^AXJO",
            "TSX Composite (Canada)": "^GSPTSE",
            "Bovespa (Brazil)": "^BVSP",
            "US Dollar Index (DXY)": "DX-Y.NYB",
            "CBOE Volatility (VIX)": "^VIX",
        },
        "Forex (All Major & INR)": {
            "EUR / USD": "EURUSD=X",
            "GBP / USD": "GBPUSD=X",
            "USD / JPY": "USDJPY=X",
            "USD / CHF": "USDCHF=X",
            "AUD / USD": "AUDUSD=X",
            "USD / CAD": "USDCAD=X",
            "NZD / USD": "NZDUSD=X",
            "EUR / GBP": "EURGBP=X",
            "EUR / JPY": "EURJPY=X",
            "GBP / JPY": "GBPJPY=X",
            "USD / INR": "USDINR=X",
            "EUR / INR": "EURINR=X",
            "GBP / INR": "GBPINR=X",
            "AED / INR": "AEDINR=X",
        },
        "Commodities (Metals, Energy & Agri)": {
            "Gold (XAU/USD)": "GC=F",
            "Silver (XAG/USD)": "SI=F",
            "Platinum": "PL=F",
            "Palladium": "PA=F",
            "Copper": "HG=F",
            "Crude Oil (WTI)": "CL=F",
            "Brent Crude Oil": "BZ=F",
            "Natural Gas": "NG=F",
            "Wheat": "ZW=F",
            "Corn": "ZC=F",
            "Coffee": "KC=F",
        },
        "Indian Market (NSE / BSE)": {
            "NIFTY 50": "^NSEI",
            "BANK NIFTY": "^NSEBANK",
            "SENSEX": "^BSESN",
            "RELIANCE (NSE)": "RELIANCE.NS",
            "TCS (NSE)": "TCS.NS",
            "HDFC BANK (NSE)": "HDFCBANK.NS",
            "ICICI BANK (NSE)": "ICICIBANK.NS",
            "INFOSYS (NSE)": "INFY.NS",
            "SBI (NSE)": "SBIN.NS",
            "BHARTI AIRTEL (NSE)": "BHARTIARTL.NS",
            "ITC (NSE)": "ITC.NS",
            "L&T (NSE)": "LT.NS",
            "TATA MOTORS (NSE)": "TATAMOTORS.NS",
            "TATA STEEL (NSE)": "TATASTEEL.NS",
            "ADANI ENT (NSE)": "ADANIENT.NS",
            "BAJAJ FINANCE (NSE)": "BAJFINANCE.NS",
        },
        "US Stocks & ETFs": {
            "Apple (AAPL)": "AAPL",
            "Microsoft (MSFT)": "MSFT",
            "NVIDIA (NVDA)": "NVDA",
            "Tesla (TSLA)": "TSLA",
            "Amazon (AMZN)": "AMZN",
            "Alphabet / Google (GOOGL)": "GOOGL",
            "Meta (META)": "META",
            "Netflix (NFLX)": "NFLX",
            "AMD (AMD)": "AMD",
            "S&P 500 ETF (SPY)": "SPY",
            "NASDAQ 100 ETF (QQQ)": "QQQ",
        },
        "European & UK Stocks": {
            "ASML Holding": "ASML",
            "LVMH (Paris)": "MC.PA",
            "SAP SE (Germany)": "SAP.DE",
            "Siemens (Germany)": "SIE.DE",
            "Shell (London)": "SHEL.L",
            "HSBC (London)": "HSBA.L",
            "AstraZeneca (London)": "AZN.L",
            "BP (London)": "BP.L",
        },
        "Asian & Global Stocks": {
            "Toyota Motor (Tokyo)": "7203.T",
            "Sony Group (Tokyo)": "6758.T",
            "Samsung Electronics (Korea)": "005930.KS",
            "TSMC (Taiwan/US)": "TSM",
            "Alibaba (BABA)": "BABA",
            "Tencent (HK)": "0700.HK",
        },
        "Bonds & Futures": {
            "US 10Y Treasury Yield": "^TNX",
            "US 30Y Treasury Yield": "^TYX",
            "US 5Y Treasury Yield": "^FVX",
            "S&P 500 E-Mini Futures": "ES=F",
            "NASDAQ 100 Futures": "NQ=F",
            "Dow Jones Futures": "YM=F",
        },
    }
    if _mkt_cat != "Crypto (Spot)":
        with _mc2:
            if _mkt_cat == "Custom Ticker":
                _ext_label = st.text_input("Enter Any Symbol (e.g. AAPL, RELIANCE.NS, GC=F, EURUSD=X)", value="GC=F", key="custom_mkt_ticker").strip().upper()
                _ext_ticker = _ext_label
            else:
                _cat_map = _PRESETS[_mkt_cat]
                _ext_label = st.selectbox("Select Instrument", list(_cat_map.keys()), key=f"inst_{_mkt_cat}")
                _ext_ticker = _cat_map[_ext_label]
        with _mc3:
            _ext_tf_map = {
                "1m": ("1m", "1d"),
                "5m": ("5m", "5d"),
                "15m": ("15m", "5d"),
                "1H": ("60m", "1mo"),
                "1D": ("1d", "6mo"),
                "1W": ("1wk", "2y"),
                "1M": ("1mo", "5y"),
                "1Y": ("1d", "1y"),
                "ALL": ("1mo", "max"),
            }
            _ext_tf_choice = st.selectbox("Timeframe", list(_ext_tf_map.keys()), key="ext_tf_choice")
            _yi, _yr = _ext_tf_map[_ext_tf_choice]
        _ext_data = cached_multi_market_klines(_ext_ticker, interval=_yi, range_str=_yr)
        if not _ext_data:
            st.warning(f"No chart data available right now for {_ext_label} ({_ext_ticker}).")
            return
        _ext_json = __import__('json').dumps(_ext_data)
        _ext_html = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box;}
body{background:#0A0F1E;font-family:'Inter',sans-serif;overflow:hidden;}
#cw{position:relative;width:100%;height:560px;background:#0A0F1E;}
#lwchart{width:100%;height:100%;}
#lbl{position:absolute;top:10px;left:12px;z-index:10;color:#F8FAFC;font-weight:700;font-size:13px;}
#ohlc{position:absolute;top:32px;left:12px;z-index:10;color:#94A3B8;font-size:11px;font-family:monospace;}
#pl{position:absolute;top:10px;right:52px;z-index:10;color:#F8FAFC;font-size:14px;font-weight:700;font-family:monospace;background:rgba(10,15,30,0.9);padding:3px 10px;border-radius:5px;}
#fsb{position:absolute;top:10px;right:10px;z-index:10;background:#1A2235;color:#94A3B8;border:1px solid rgba(255,255,255,0.1);border-radius:5px;padding:3px 8px;font-size:13px;cursor:pointer;}
</style></head><body>
<div id="cw">
  <div id="lbl">__EXT_LABEL__ · __EXT_TF__ · <span style="color:#10B981;">● LIVE</span></div>
  <div id="ohlc"></div>
  <div id="pl">-</div>
  <button id="fsb" onclick="var e=document.getElementById('cw');if(!document.fullscreenElement)e.requestFullscreen();else document.exitFullscreen();">&#x26F6;</button>
  <div id="lwchart"></div>
</div>
<script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
<script>
var cw=document.getElementById('cw');
var chart=LightweightCharts.createChart(document.getElementById('lwchart'),{
  width:cw.clientWidth,height:cw.clientHeight,
  layout:{background:{type:'solid',color:'#0A0F1E'},textColor:'#94A3B8',fontSize:11},
  grid:{vertLines:{color:'rgba(255,255,255,0.03)'},horzLines:{color:'rgba(255,255,255,0.03)'}},
  crosshair:{mode:LightweightCharts.CrosshairMode.Normal},
  localization:{timeFormatter:function(t){return new Date(t*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});}},
  rightPriceScale:{borderColor:'rgba(255,255,255,0.06)'},
  timeScale:{borderColor:'rgba(255,255,255,0.06)',timeVisible:true,secondsVisible:false},
  watermark:{visible:false}
});
var cs=chart.addCandlestickSeries({upColor:'#26a69a',downColor:'#ef5350',borderUpColor:'#26a69a',borderDownColor:'#ef5350',wickUpColor:'#26a69a',wickDownColor:'#ef5350'});
var vs=chart.addHistogramSeries({priceFormat:{type:'volume'},priceScaleId:'',scaleMargins:{top:0.85,bottom:0}});
var d=__EXT_JSON__;
cs.setData(d.map(function(x){return{time:x.time,open:x.open,high:x.high,low:x.low,close:x.close}}));
vs.setData(d.map(function(x){return{time:x.time,value:x.volume,color:x.close>=x.open?'rgba(38,166,154,0.4)':'rgba(239,83,80,0.4)'}}));
chart.timeScale().fitContent();
function upd(c){
  if(!c||c.close==null)return;
  pl.textContent=Number(c.close).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:4});
  pl.style.color=c.close>=c.open?'#26a69a':'#ef5350';
  var dtStr=c.time?('<span style="color:#F59E0B;margin-right:8px;">'+new Date(c.time*1000).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})+' IST</span>'):'';
  ohlc.innerHTML=dtStr+'O '+Number(c.open).toFixed(2)+' H '+Number(c.high).toFixed(2)+' L '+Number(c.low).toFixed(2)+' C '+Number(c.close).toFixed(2);
}
upd(d[d.length-1]);
chart.subscribeCrosshairMove(function(p){if(p.time){var c=p.seriesData.get(cs);if(c)upd(c);}});
new ResizeObserver(function(){chart.resize(cw.clientWidth,cw.clientHeight);}).observe(cw);
</script></body></html>""".replace("__EXT_LABEL__", _ext_label).replace("__EXT_TF__", _ext_tf_choice).replace("__EXT_JSON__", _ext_json)
        components.html(_ext_html, height=580, scrolling=False)
        return
    _m15_data = get_m15_klines(symbol, limit=200)
    _m15_json = __import__('json').dumps(_m15_data)
    _coin_label = symbol.replace("USDT", "") + "/USDT"
    _lwc_html = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
*{margin:0;padding:0;box-sizing:border-box;}
body{background:#0A0F1E;font-family:'Inter',sans-serif;overflow:hidden;}
#cw{position:relative;width:100%;height:600px;background:#0A0F1E;}
#lwchart{width:100%;height:100%;}
#tb{position:absolute;top:8px;left:8px;z-index:10;display:flex;gap:4px;align-items:center;flex-wrap:wrap;}
.tfb{background:#1A2235;color:#94A3B8;border:1px solid rgba(255,255,255,0.08);border-radius:5px;padding:3px 9px;font-size:11px;font-weight:600;cursor:pointer;transition:all 0.15s;}
.tfb:hover{background:#2D3A52;color:#E2E8F0;}
.tfb.act{background:#E76F51;color:#fff;border-color:#E76F51;}
.sep{width:1px;height:16px;background:rgba(255,255,255,0.1);margin:0 2px;}
#pl{position:absolute;top:8px;right:52px;z-index:10;color:#F8FAFC;font-size:14px;font-weight:700;font-family:monospace;background:rgba(10,15,30,0.9);padding:3px 10px;border-radius:5px;}
#fsb{position:absolute;top:8px;right:8px;z-index:10;background:#1A2235;color:#94A3B8;border:1px solid rgba(255,255,255,0.1);border-radius:5px;padding:3px 8px;font-size:13px;cursor:pointer;}
#ohlc{position:absolute;top:38px;left:8px;z-index:10;color:#64748B;font-size:11px;font-family:monospace;}
#sb{position:absolute;bottom:8px;left:8px;z-index:10;font-size:10px;color:#475569;}
</style>
</head>
<body>
<div id="cw">
  <div id="tb">
    <span style="color:#94A3B8;font-weight:700;font-size:12px;margin-right:2px;">__COIN_LABEL__</span>
    <div class="sep"></div>
    <button class="tfb" id="b1m"  onclick="lTF('1m',this)">1m</button>
    <button class="tfb" id="b5m"  onclick="lTF('5m',this)">5m</button>
    <button class="tfb act" id="b15m" onclick="lTF('15m',this)">15m</button>
    <button class="tfb" id="b30m" onclick="lTF('30m',this)">30m</button>
    <div class="sep"></div>
    <button class="tfb" id="b1h"  onclick="lTF('1h',this)">1H</button>
    <button class="tfb" id="b4h"  onclick="lTF('4h',this)">4H</button>
    <button class="tfb" id="b12h" onclick="lTF('12h',this)">12H</button>
    <div class="sep"></div>
    <button class="tfb" id="b1d"  onclick="lRange('1D',this)">1D</button>
    <button class="tfb" id="b1w"  onclick="lRange('1W',this)">1W</button>
    <button class="tfb" id="b1M"  onclick="lRange('1M',this)">1M</button>
    <div class="sep"></div>
    <button class="tfb" id="b1y"  onclick="lRange('1Y',this)">1Y</button>
    <button class="tfb" id="b2y"  onclick="lRange('2Y',this)">2Y</button>
    <button class="tfb" id="ball" onclick="lRange('ALL',this)">ALL</button>
  </div>
  <div id="ohlc"></div>
  <div id="pl">-</div>
  <button id="fsb" title="Fullscreen" onclick="var e=document.getElementById('cw');if(!document.fullscreenElement)e.requestFullscreen();else document.exitFullscreen();">&#x26F6;</button>
  <div id="lwchart"></div>
  <div id="sb"></div>
</div>
<script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
<script>
var SYM="__SYMBOL__",cTF="15m",chart,cs,vs,allData=[];
var TFL={"1m":200,"5m":200,"15m":200,"30m":200,"1h":200,"4h":200,"12h":200,"1d":365,"1w":156,"1M":120};
var TFN={"1m":"1 Min","5m":"5 Min","15m":"15 Min","30m":"30 Min","1h":"1 Hour","4h":"4 Hour","12h":"12 Hour","1d":"1 Day","1w":"1 Week","1M":"1 Month"};
// Default visible candles count for each TF (so 1M shows last 12 months, not 2017-now)
var SHOW_BARS={"1d":30,"1w":26,"1M":12};
function initChart(){
  var cw=document.getElementById('cw');
  chart=LightweightCharts.createChart(document.getElementById('lwchart'),{
    width:cw.clientWidth,height:cw.clientHeight,
    layout:{background:{type:'solid',color:'#0A0F1E'},textColor:'#94A3B8',fontSize:11},
    grid:{vertLines:{color:'rgba(255,255,255,0.03)'},horzLines:{color:'rgba(255,255,255,0.03)'}},
    crosshair:{mode:LightweightCharts.CrosshairMode.Normal},
    localization:{
      timeFormatter:function(t){
        var dt=new Date(t*1000);
        return dt.toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});
      }
    },
    rightPriceScale:{borderColor:'rgba(255,255,255,0.06)'},
    timeScale:{borderColor:'rgba(255,255,255,0.06)',timeVisible:true,secondsVisible:false,tickMarkFormatter:function(t){
      var dt=new Date(t*1000);
      return dt.toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',hour12:false});
    }},
    watermark:{visible:false}
  });
  cs=chart.addCandlestickSeries({upColor:'#26a69a',downColor:'#ef5350',borderUpColor:'#26a69a',borderDownColor:'#ef5350',wickUpColor:'#26a69a',wickDownColor:'#ef5350'});
  vs=chart.addHistogramSeries({priceFormat:{type:'volume'},priceScaleId:'',scaleMargins:{top:0.85,bottom:0}});
  var d=__M15_JSON__;
  if(d&&d.length){
    allData=d;
    cs.setData(d.map(function(x){return{time:x.time,open:x.open,high:x.high,low:x.low,close:x.close}}));
    vs.setData(d.map(function(x){return{time:x.time,value:x.volume,color:x.close>=x.open?'rgba(38,166,154,0.4)':'rgba(239,83,80,0.4)'}}));
    chart.timeScale().fitContent();
    upPL(d[d.length-1]);
  }
  chart.subscribeCrosshairMove(function(p){
    if(p.time){var c=p.seriesData.get(cs);if(c)upPL(c);}
  });
  new ResizeObserver(function(){
    var w=document.getElementById('cw');
    chart.resize(w.clientWidth,w.clientHeight);
  }).observe(document.getElementById('cw'));
  document.getElementById('sb').textContent='● LIVE REAL-TIME · 15 Min · __COIN_LABEL__';
}
function fmtIST(t){
  if(!t)return '';
  var dt=new Date(t*1000);
  return dt.toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})+' IST';
}
function upPL(c){
  var el=document.getElementById('pl');
  if(el&&c&&c.close!=null){
    var v=parseFloat(c.close);
    el.textContent='$'+v.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:6});
    el.style.color=c.close>=c.open?'#26a69a':'#ef5350';
  }
  var el2=document.getElementById('ohlc');
  if(el2&&c&&c.open!=null){
    var dtStr=c.time?'<span style="color:#F59E0B;margin-right:8px;">'+fmtIST(c.time)+'</span>':'';
    el2.innerHTML=dtStr+
      '<span style="color:#94A3B8">O</span> '+parseFloat(c.open).toFixed(4)+
      ' <span style="color:#26a69a">H</span> '+parseFloat(c.high).toFixed(4)+
      ' <span style="color:#ef5350">L</span> '+parseFloat(c.low).toFixed(4)+
      ' <span style="color:#94A3B8">C</span> '+parseFloat(c.close).toFixed(4);
  }
}
function applyData(raw, label, showBars){
  allData=raw.map(function(c){return{time:Math.floor(c[0]/1000),open:parseFloat(c[1]),high:parseFloat(c[2]),low:parseFloat(c[3]),close:parseFloat(c[4]),volume:parseFloat(c[5])};});
  cs.setData(allData.map(function(x){return{time:x.time,open:x.open,high:x.high,low:x.low,close:x.close}}));
  vs.setData(allData.map(function(x){return{time:x.time,value:x.volume,color:x.close>=x.open?'rgba(38,166,154,0.4)':'rgba(239,83,80,0.4)'}}));
  if(showBars && allData.length > showBars){
    var fromT = allData[allData.length - showBars].time;
    var toT = allData[allData.length - 1].time;
    chart.timeScale().setVisibleRange({from:fromT, to:toT});
  } else {
    chart.timeScale().fitContent();
  }
  upPL(allData[allData.length-1]);
  document.getElementById('sb').textContent='● LIVE REAL-TIME · '+label+' · __COIN_LABEL__';
}
var activeWS=null;
function connectWS(tf){
  if(activeWS){try{activeWS.close();}catch(e){} activeWS=null;}
  var url='wss://stream.binance.com:9443/ws/'+SYM.toLowerCase()+'@kline_'+tf;
  try{
    activeWS=new WebSocket(url);
    activeWS.onmessage=function(evt){
      try{
        var msg=JSON.parse(evt.data);
        if(!msg||!msg.k)return;
        var k=msg.k;
        var cd={time:Math.floor(k.t/1000),open:parseFloat(k.o),high:parseFloat(k.h),low:parseFloat(k.l),close:parseFloat(k.c)};
        cs.update(cd);
        vs.update({time:cd.time,value:parseFloat(k.v),color:cd.close>=cd.open?'rgba(38,166,154,0.4)':'rgba(239,83,80,0.4)'});
        upPL(cd);
      }catch(e){}
    };
    activeWS.onerror=function(){
      try{
        activeWS=new WebSocket('wss://data-stream.binance.vision/ws/'+SYM.toLowerCase()+'@kline_'+tf);
      }catch(e){}
    };
  }catch(e){}
}
function lTF(tf,btn){
  cTF=tf;
  document.querySelectorAll('.tfb').forEach(function(b){b.classList.remove('act');});
  if(btn)btn.classList.add('act');
  document.getElementById('sb').textContent='Loading '+(TFN[tf]||tf)+'...';
  var lim=TFL[tf]||200;
  fetch('https://data-api.binance.vision/api/v3/klines?symbol='+SYM+'&interval='+tf+'&limit='+lim)
    .then(function(r){return r.json();})
    .then(function(raw){
      if(!Array.isArray(raw))throw new Error('bad');
      applyData(raw, TFN[tf]||tf, SHOW_BARS[tf]||0);
      connectWS(tf);
    })
    .catch(function(){document.getElementById('sb').textContent='Reconnecting...';});
}
function lRange(rng,btn){
  document.querySelectorAll('.tfb').forEach(function(b){b.classList.remove('act');});
  if(btn)btn.classList.add('act');
  var cfg={'1D':{tf:'15m',lim:96,bars:0},'1W':{tf:'1h',lim:168,bars:0},'1M':{tf:'4h',lim:180,bars:0},'1Y':{tf:'1d',lim:365,bars:0},'2Y':{tf:'1w',lim:104,bars:0},'ALL':{tf:'1M',lim:120,bars:0}};
  var c=cfg[rng]||cfg['ALL'];
  cTF=c.tf;
  document.getElementById('sb').textContent='Loading '+rng+'...';
  fetch('https://data-api.binance.vision/api/v3/klines?symbol='+SYM+'&interval='+c.tf+'&limit='+c.lim)
    .then(function(r){return r.json();})
    .then(function(raw){
      if(!Array.isArray(raw))throw new Error('bad');
      applyData(raw, rng, c.bars);
      connectWS(c.tf);
    })
    .catch(function(){document.getElementById('sb').textContent='Reconnecting...';});
}
function refr(){
  if(activeWS&&activeWS.readyState===1)return;
  fetch('https://data-api.binance.vision/api/v3/klines?symbol='+SYM+'&interval='+cTF+'&limit=2')
    .then(function(r){return r.json();})
    .then(function(raw){
      if(!Array.isArray(raw)||!raw.length)return;
      var c=raw[raw.length-1];
      var cd={time:Math.floor(c[0]/1000),open:parseFloat(c[1]),high:parseFloat(c[2]),low:parseFloat(c[3]),close:parseFloat(c[4])};
      cs.update(cd);
      vs.update({time:cd.time,value:parseFloat(c[5]),color:cd.close>=cd.open?'rgba(38,166,154,0.4)':'rgba(239,83,80,0.4)'});
      upPL(cd);
    }).catch(function(){});
}
initChart();
connectWS(cTF);
setInterval(refr,5000);
</script>
</body></html>""".replace("__COIN_LABEL__", _coin_label).replace("__SYMBOL__", symbol).replace("__M15_JSON__", _m15_json)
    components.html(_lwc_html, height=610, scrolling=False)

def render_lower_market_dashboard():
    market_data = get_live_market_data(symbol)
    st.markdown("<hr>", unsafe_allow_html=True)
    st.subheader("🌐 Global Crypto Benchmark Overview")
    overview_coins = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]
    overview_cols = st.columns(3)
    for i, o_coin in enumerate(overview_coins):
        c_data = get_live_market_data(o_coin)
        c_stats = get_live_24h_stats(o_coin)
        c_display = o_coin.replace("USDT", "")
        with overview_cols[i]:
            if c_data and c_stats:
                c_price = float(c_data[-1]["price"])
                c_avg = float(calculate_average(c_data))
                c_chg = float(c_stats["price_change_percent"])
                c_sig = get_signal(c_price, c_avg)
                st.markdown(f"""
                <div class="fintech-card">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <span style="font-weight: 700; color: #F8FAFC; font-size: 1.15rem;">{c_display} / USDT</span>
                        <span style="font-weight: 700; color: {'#10B981' if c_sig == 'BULLISH' else '#EF4444' if c_sig == 'BEARISH' else '#F59E0B'}; font-size: 0.8rem;">
                            {c_sig}
                        </span>
                    </div>
                    <div style="font-size: 1.5rem; font-weight: 700; color: #F8FAFC; font-family: 'JetBrains Mono', monospace;">
                        ${c_price:,.2f}
                    </div>
                    <div style="display: flex; justify-content: space-between; font-size: 0.82rem; margin-top: 6px; color: #94A3B8;">
                        <span>24h Change: <b style="color: {'#10B981' if c_chg >= 0 else '#EF4444'};">{c_chg:+.2f}%</b></span>
                        <span>High: ${float(c_stats['high_price']):,.2f}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.caption(f"{c_display} loading...")
    st.markdown("<hr>", unsafe_allow_html=True)
    # -----------------------------------------------------
    # ALL USDT SPOT MARKETS WATCHLIST TABLE
    # -----------------------------------------------------
    st.subheader("📑 Live Spot Market Screener")
    st.caption("Live streaming quote book for all USDT trading pairs.")
    all_market_rows = get_all_usdt_market_tickers()
    if all_market_rows:
        all_market_table = pd.DataFrame(all_market_rows)
        search_market = st.text_input("🔍 Filter Market Screener", placeholder="Search symbol (e.g. SOL, ADA, DOGE, XRP)...")
        if search_market:
            s_val = search_market.strip().upper()
            all_market_table = all_market_table[all_market_table["Symbol"].str.contains(s_val, na=False)]
        all_market_table = all_market_table.sort_values("Quote Volume", ascending=False)
        st.dataframe(
            all_market_table,
            use_container_width=True,
            hide_index=True,
            height=420,
            column_config={
                "Symbol": st.column_config.TextColumn("Pair"),
                "Price": st.column_config.NumberColumn("Last Price", format="$%.4f"),
                "24h Change": st.column_config.NumberColumn("24h Change %", format="%.2f%%"),
                "24h High": st.column_config.NumberColumn("24h High", format="$%.4f"),
                "24h Low": st.column_config.NumberColumn("24h Low", format="$%.4f"),
                "Volume": st.column_config.NumberColumn("Base Volume", format="%.2f"),
                "Quote Volume": st.column_config.NumberColumn("USDT Turnover", format="$%.2f"),
            },
        )
    else:
        st.info("Market screener is synchronizing live quotes...")
    st.markdown("<hr>", unsafe_allow_html=True)
    # -----------------------------------------------------
    # RECENT TICK EXECUTION & SYSTEM DISCLOSURES
    # -----------------------------------------------------
    history_col, status_col = st.columns([1.5, 1])
    with history_col:
        st.subheader("⏱️ Recent Candle Records (Latest 10)")
        history_table = pd.DataFrame(market_data).iloc[::-1].head(10)
        history_table = history_table.rename(columns={"time": "Timestamp", "price": "Close Price", "volume": "Candle Volume"})
        st.dataframe(
            history_table,
            use_container_width=True,
            hide_index=True,
            height=280,
            column_config={
                "Close Price": st.column_config.NumberColumn("Price ($)", format="$%.2f"),
                "Candle Volume": st.column_config.NumberColumn("Volume", format="%.4f"),
                "Timestamp": st.column_config.TextColumn("UTC Time"),
            }
        )
    with status_col:
        st.subheader("🛡️ Terminal Integrity & Guard")
        st.markdown(f"""
        <div class="fintech-card" style="font-size: 0.82rem; color: #94A3B8; line-height: 1.6;">
            <div><b>Data Feed:</b> Real-Time Market Feed</div>
            <div><b>Selected Instrument:</b> {symbol} (Spot)</div>
            <div><b>Payment Gate:</b> Disabled (educational build)</div>
            <div><b>Account Access:</b> 100% Free Full Terminal Access</div>
            <div><b>Auto-Refresh:</b> Real-Time WebSocket + Smooth Sync</div>
            <div style="margin-top: 8px; color: #64748B;">
                Signals are mathematical calculations based on historical klines and do not constitute professional financial advice.
            </div>
        </div>
        """, unsafe_allow_html=True)
render_main_market_dashboard()
free_platform.render_ad_slot("above_chart_banner", "Market Banner", min_height=85)
render_live_candlestick_chart()
free_platform.render_partner_brokers_section()
free_platform.render_ad_slot("below_chart_banner", "Below Chart", min_height=90)
render_lower_market_dashboard()
free_platform.render_community_and_footer()
