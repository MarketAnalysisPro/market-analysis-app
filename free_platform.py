"""
Modular Free Platform Components for Market Analysis App.
Includes:
  - Google AdSense-ready responsive placeholder slots (non-intrusive)
  - Partner Brokers / Affiliate configuration & cards
  - Client-side JavaScript Trading Calculators Hub
  - Interactive Pre-Trade Checklist & localStorage Trading Journal + CSV Export
  - Learn Technical Analysis educational glossary
  - Market Holidays & Session Timings reference
  - Community & Updates section + Legal/Compliance pages & Footer
"""

import html
import json
import streamlit as st
import streamlit.components.v1 as components


# =========================================================
# CENTRAL CONFIGURATION (EASY TO UPDATE)
# =========================================================
SITE_NAME = "Market Analysis · Powered by RG"
LEGAL_OWNER = "Rajput Gauravsingh"
SUPPORT_EMAIL = "gauravrajput40167@gmail.com"
SITE_URL = "https://marketlivetrend.site/"

PARTNER_BROKERS = [
    {
        "name": "Angel One",
        "badge": "Zero Account Opening",
        "description": "Full-featured demat & trading account with smart API, research tools, and mobile terminal.",
        "cta": "Open Free Demat Account",
        "url": "https://angel-one.onelink.me/Wjgr/qk71o91z",
    },
    {
        "name": "Dhan",
        "badge": "TradingView Charts",
        "description": "Lightning-fast options & equity execution with built-in TradingView charting integration.",
        "cta": "Open Free Demat Account",
        "url": "https://join.dhan.co/?invite=KJMRZ74221",
    },
]

COMMUNITY_LINKS = {
    "telegram_url": "https://t.me/Market_Analysis_1",
    "whatsapp_url": "https://whatsapp.com/channel/0029VbEW1fm9WtC0TTzk2S20",
}

MARKET_SESSIONS = [
    {"Market": "Crypto Spot & Futures (24x7)", "Region": "Global", "Open (IST)": "00:00 (24x7)", "Close (IST)": "23:59 (24x7)", "Open (UTC)": "00:00", "Close (UTC)": "23:59"},
    {"Market": "NSE / BSE (Indian Equities)", "Region": "India", "Open (IST)": "09:15 AM", "Close (IST)": "03:30 PM", "Open (UTC)": "03:45 AM", "Close (UTC)": "10:00 AM"},
    {"Market": "MCX Commodity Market", "Region": "India", "Open (IST)": "09:00 AM", "Close (IST)": "11:30 PM", "Open (UTC)": "03:30 AM", "Close (UTC)": "06:00 PM"},
    {"Market": "London Stock Exchange (LSE)", "Region": "UK", "Open (IST)": "01:30 PM", "Close (IST)": "10:00 PM", "Open (UTC)": "08:00 AM", "Close (UTC)": "04:30 PM"},
    {"Market": "NYSE / NASDAQ (US Equities)", "Region": "USA", "Open (IST)": "07:00 PM", "Close (IST)": "01:30 AM", "Open (UTC)": "01:30 PM", "Close (UTC)": "08:00 PM"},
    {"Market": "Tokyo Stock Exchange (TSE)", "Region": "Japan", "Open (IST)": "05:30 AM", "Close (IST)": "11:30 AM", "Open (UTC)": "12:00 AM", "Close (UTC)": "06:00 AM"},
]

MARKET_HOLIDAYS = [
    {"Date": "2026-01-26", "Day": "Monday", "Occasion": "Republic Day", "Markets Closed": "NSE / BSE / MCX"},
    {"Date": "2026-03-03", "Day": "Tuesday", "Occasion": "Holi", "Markets Closed": "NSE / BSE"},
    {"Date": "2026-03-30", "Day": "Monday", "Occasion": "Id-Ul-Fitr (Ramzan Eid)", "Markets Closed": "NSE / BSE"},
    {"Date": "2026-04-03", "Day": "Friday", "Occasion": "Good Friday", "Markets Closed": "NSE / BSE / NYSE / LSE"},
    {"Date": "2026-04-14", "Day": "Tuesday", "Occasion": "Dr. Baba Saheb Ambedkar Jayanti", "Markets Closed": "NSE / BSE"},
    {"Date": "2026-05-01", "Day": "Friday", "Occasion": "Maharashtra Day", "Markets Closed": "NSE / BSE"},
    {"Date": "2026-08-15", "Day": "Saturday", "Occasion": "Independence Day", "Markets Closed": "NSE / BSE"},
    {"Date": "2026-10-02", "Day": "Friday", "Occasion": "Mahatma Gandhi Jayanti", "Markets Closed": "NSE / BSE / MCX"},
    {"Date": "2026-11-08", "Day": "Sunday", "Occasion": "Diwali Laxmi Pujan (Muhurat Trading)", "Markets Closed": "NSE / BSE"},
    {"Date": "2026-12-25", "Day": "Friday", "Occasion": "Christmas", "Markets Closed": "NSE / BSE / NYSE / LSE"},
]

TECHNICAL_GLOSSARY = [
    {
        "title": "1. Relative Strength Index (RSI)",
        "tag": "Momentum Oscillator",
        "summary": "RSI measures the speed and magnitude of recent price changes on a scale from 0 to 100 (default 14 periods).",
        "details": [
            "**Formula:** `RSI = 100 - [100 / (1 + RS)]`, where `RS = Average Gain / Average Loss` over 14 candles.",
            "**Overbought Zone (> 70):** Suggests price has rallied strongly and may consolidate or pull back.",
            "**Oversold Zone (< 30):** Suggests heavy selling pressure that may precede a relief bounce.",
            "**Example:** If BTCUSDT RSI drops to 26 near a major daily support level and prints a bullish engulfing candle, traders watch for a mean-reversion bounce.",
        ],
    },
    {
        "title": "2. Moving Average Convergence Divergence (MACD)",
        "tag": "Trend & Momentum",
        "summary": "MACD tracks trend direction and momentum shifts using the difference between two Exponential Moving Averages.",
        "details": [
            "**Components:** `MACD Line = EMA(12) - EMA(26)`, `Signal Line = EMA(9) of MACD Line`, `Histogram = MACD Line - Signal Line`.",
            "**Bullish Crossover:** MACD Line crosses above Signal Line (histogram turns positive).",
            "**Bearish Crossover:** MACD Line crosses below Signal Line (histogram turns negative).",
            "**Example:** When price makes a higher low while MACD makes a higher low above the zero line, it confirms trend continuation.",
        ],
    },
    {
        "title": "3. Moving Averages (EMA & SMA)",
        "tag": "Trend Following",
        "summary": "Moving averages smooth out price noise to reveal the underlying market trend and dynamic support/resistance.",
        "details": [
            "**SMA (Simple Moving Average):** Equal weight to all N closing prices (e.g., SMA 20, SMA 50, SMA 200).",
            "**EMA (Exponential Moving Average):** Puts higher weight on recent prices, reacting faster to new moves (e.g., EMA 9, EMA 20, EMA 50).",
            "**Golden Cross / Death Cross:** 50-period MA crossing above/below the 200-period MA signals major trend shifts.",
            "**Example:** In an uptrend, price repeatedly pulling back to EMA 20 and bouncing indicates healthy institutional trend support.",
        ],
    },
    {
        "title": "4. Support & Resistance Levels",
        "tag": "Price Action",
        "summary": "Horizontal zones where buying demand (Support) or selling supply (Resistance) historically reverses price.",
        "details": [
            "**Support:** A price floor where buyers step in repeatedly to absorb selling pressure.",
            "**Resistance:** A price ceiling where sellers take profits or initiate shorts.",
            "**Role Reversal (Polarity):** Once resistance is broken on strong volume, it often acts as new support on a retest.",
            "**Example:** If ETHUSDT breaks above $3,500 resistance with a 2x volume spike, $3,500 becomes a key retest support zone.",
        ],
    },
    {
        "title": "5. Volume Analysis",
        "tag": "Confirmation",
        "summary": "Volume measures the total number of coins/shares traded in a candle and confirms whether a price move is genuine.",
        "details": [
            "**High-Volume Breakout:** Strong conviction from buyers/sellers; breakouts are far more likely to hold.",
            "**Low-Volume Rally/Drop:** Weak participation; higher chance of a fakeout or quick reversal.",
            "**Volume Climax:** Extreme volume spikes after an extended trend often mark exhaustion.",
            "**Example:** A breakout above a 4H range on 3x average volume carries much higher reliability than a thin weekend spike.",
        ],
    },
    {
        "title": "6. Candlestick Patterns",
        "tag": "Market Psychology",
        "summary": "Candlesticks visualize the battle between buyers and sellers (Open, High, Low, Close) within a chosen timeframe.",
        "details": [
            "**Pin Bar / Hammer:** Long lower wick showing buyers rejected lower prices near support.",
            "**Bullish / Bearish Engulfing:** A candle whose body completely engulfs the previous candle, signaling a momentum shift.",
            "**Doji:** Open and close are nearly identical, indicating indecision before a potential directional move.",
            "**Example:** A Hammer candle forming right at the 61.8% Fibonacci retracement level signals potential buyer absorption.",
        ],
    },
]


# =========================================================
# 1. GOOGLE ADSENSE-READY AD SLOTS (NON-INTRUSIVE)
# =========================================================
def render_ad_slot(slot_id: str, label: str = "Sponsored", min_height: int = 90, is_sidebar: bool = False):
    """
    Render a live Google AdSense unit when ADSENSE_CLIENT_ID is configured in environment variables,
    otherwise render a clean AdSense-ready placeholder container.
    """
    import os
    adsense_client = (os.getenv("ADSENSE_CLIENT_ID") or "ca-pub-1904737570039747").strip()
    slot_env_map = {
        "navbar_top_banner": os.getenv("ADSENSE_SLOT_TOP", "").strip(),
        "above_chart_banner": os.getenv("ADSENSE_SLOT_CHART", "").strip(),
        "above_global_banner": os.getenv("ADSENSE_SLOT_GLOBAL", "").strip(),
        "below_chart_banner": os.getenv("ADSENSE_SLOT_BELOW_CHART", "").strip(),
        "sidebar_desktop_unit": os.getenv("ADSENSE_SLOT_SIDEBAR", "").strip(),
    }
    ad_slot_num = slot_env_map.get(slot_id) or (os.getenv("ADSENSE_SLOT_DEFAULT") or "").strip()

    if adsense_client and ad_slot_num:
        ad_unit_html = f"""
        <div style="width:100%;min-height:{min_height}px;margin:0.4rem 0;text-align:center;border-radius:10px;background:rgba(15,23,42,0.45);border:1px solid rgba(148,163,184,0.16);overflow:hidden;">
          <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={html.escape(adsense_client)}" crossorigin="anonymous"></script>
          <ins class="adsbygoogle"
               style="display:block"
               data-ad-client="{html.escape(adsense_client)}"
               data-ad-slot="{html.escape(ad_slot_num)}"
               data-ad-format="auto"
               data-full-width-responsive="true"></ins>
          <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
        </div>
        """
        if is_sidebar:
            with st.sidebar:
                components.html(ad_unit_html, height=min_height + 20, scrolling=False)
        else:
            components.html(ad_unit_html, height=min_height + 20, scrolling=False)
        return

    margin = "0.5rem 0" if is_sidebar else "0.85rem 0"
    ad_html = "\n".join(line.strip() for line in f"""
    <!-- GOOGLE ADSENSE SLOT: {slot_id} ({label}) - Set ADSENSE_CLIENT_ID + ADSENSE_SLOT_* in Railway Variables -->
    <div id="adsense-slot-{slot_id}" style="width:100%;min-height:{min_height}px;margin:{margin};padding:10px 14px;border-radius:10px;border:1px dashed rgba(148,163,184,0.28);background:rgba(15,23,42,0.55);display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;box-sizing:border-box;">
        <span style="font-size:0.68rem;letter-spacing:0.08em;text-transform:uppercase;color:#64748B;">Advertisement · {html.escape(label)}</span>
        <span style="font-size:0.78rem;color:#94A3B8;margin-top:3px;">Responsive AdSense Unit (<code>{html.escape(slot_id)}</code>)</span>
    </div>
    """.splitlines() if line.strip())
    target = st.sidebar if is_sidebar else st
    target.markdown(ad_html, unsafe_allow_html=True)


# =========================================================
# SEO & OPENGRAPH META TAGS HELPER
# =========================================================
def inject_seo_meta(page_title: str = "Market Analysis | Powered by RG", description: str = "100% free real-time global charts, RSI/MACD/EMA indicators, trading calculators, trade journal, and technical analysis guides."):
    """Inject OpenGraph & SEO meta tags safely into document head."""
    t_js = json.dumps(page_title)
    d_js = json.dumps(description)
    u_js = json.dumps(SITE_URL)
    components.html(
        f"""
        <script>
        (function() {{
          try {{
            var doc = window.parent.document;
            function upsertMeta(attr, key, val) {{
              var el = doc.querySelector('meta[' + attr + '="' + key + '"]');
              if (!el) {{
                el = doc.createElement('meta');
                el.setAttribute(attr, key);
                doc.head.appendChild(el);
              }}
              el.setAttribute('content', val);
            }}
            upsertMeta('name', 'description', {d_js});
            upsertMeta('name', 'google-adsense-account', 'ca-pub-1904737570039747');
            upsertMeta('property', 'og:title', {t_js});
            upsertMeta('property', 'og:description', {d_js});
            upsertMeta('property', 'og:type', 'website');
            upsertMeta('property', 'og:url', {u_js});
            if (!doc.head.querySelector('script[src*="ca-pub-1904737570039747"]')) {{
              var ads = doc.createElement('script');
              ads.async = true;
              ads.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1904737570039747';
              ads.crossOrigin = 'anonymous';
              doc.head.appendChild(ads);
            }}
          }} catch(e) {{}}
        }})();
        </script>
        """,
        height=0,
        scrolling=False,
    )


# =========================================================
# 2. PARTNER BROKERS / AFFILIATE SECTION
# =========================================================
def render_partner_brokers_section(compact: bool = False):
    """Render clean affiliate-compliant Partner Brokers cards."""
    st.markdown(
        """
        <div style="margin-top: 0.75rem; margin-bottom: 0.5rem;">
            <h3 style="margin:0; font-size:1.25rem; color:#F8FAFC;">🤝 Partner Brokers</h3>
            <p style="color:#94A3B8; font-size:0.85rem; margin:4px 0 10px 0;">
                Explore trusted platforms to open a free Demat &amp; trading account.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    cols = st.columns(len(PARTNER_BROKERS))
    for idx, broker in enumerate(PARTNER_BROKERS):
        with cols[idx]:
            desc_html = "" if compact else f"<p style='color:#94A3B8;font-size:0.82rem;line-height:1.45;margin:8px 0 12px 0;'>{html.escape(broker['description'])}</p>"
            card_html = "\n".join(line.strip() for line in f"""
                <div class="fintech-card" style="height:100%; display:flex; flex-direction:column; justify-content:space-between;">
                    <div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                            <span style="font-weight:700; font-size:1.05rem; color:#F8FAFC;">{html.escape(broker['name'])}</span>
                            <span class="badge-bullish" style="font-size:0.7rem;">{html.escape(broker['badge'])}</span>
                        </div>
                        {desc_html}
                    </div>
                    <a href="{html.escape(broker['url'])}" target="_blank" rel="sponsored noopener noreferrer"
                       style="display:block; text-align:center; padding:9px 12px; border-radius:8px;
                              background:linear-gradient(135deg,#F59E0B,#D97706); color:#111827;
                              font-weight:700; font-size:0.84rem; text-decoration:none; margin-top:8px;">
                        {html.escape(broker['cta'])} ↗
                    </a>
                </div>
            """.splitlines() if line.strip())
            st.markdown(card_html, unsafe_allow_html=True)


# =========================================================
# 3. FREE TRADING CALCULATORS HUB (/tools/)
# =========================================================
def render_calculators_page():
    inject_seo_meta(
        "Free Trading Calculators Hub | Position Size, Pivot & SIP",
        "Free instant trading calculators: Position Size & Risk-Reward, Pivot Point & Fibonacci Retracement, and Compound / SIP Return Calculator.",
    )
    st.markdown(
        """
        <div class="fintech-hero-card">
            <h1 style="margin:0; font-size:1.85rem;">🧮 Free Trading Calculators Hub</h1>
            <p style="color:#94A3B8; margin:4px 0 0 0; font-size:0.9rem;">
                Instant client-side risk management, Fibonacci/Pivot levels, and compounding calculators — 100% free.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_ad_slot("tools_top_banner", "Calculators Top Banner", min_height=85)

    calc_html = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{box-sizing:border-box;margin:0;padding:0;}
body{background:#080C14;color:#E2E8F0;font-family:'Inter',-apple-system,sans-serif;padding:4px;}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(310px,1fr));gap:16px;}
.card{background:#0F172A;border:1px solid rgba(255,255,255,0.08);border-radius:14px;padding:18px;}
.card h3{font-size:1.05rem;color:#F8FAFC;margin-bottom:4px;}
.sub{font-size:0.78rem;color:#94A3B8;margin-bottom:14px;}
label{display:block;font-size:0.76rem;color:#94A3B8;margin-top:8px;margin-bottom:4px;font-weight:600;}
input{width:100%;padding:8px 10px;border-radius:8px;border:1px solid rgba(255,255,255,0.12);background:#080C14;color:#F8FAFC;font-size:0.88rem;font-family:monospace;}
.row{display:grid;grid-template-columns:1fr 1fr;gap:10px;}
.res{margin-top:14px;padding:12px;border-radius:10px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.22);font-size:0.84rem;line-height:1.65;}
.res b{color:#10B981;font-family:monospace;}
.lvl-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:10px;font-size:0.8rem;font-family:monospace;}
.lvl{background:#080C14;padding:6px 8px;border-radius:6px;border:1px solid rgba(255,255,255,0.06);display:flex;justify-content:space-between;}
.r{color:#EF4444;} .s{color:#10B981;} .p{color:#F59E0B;}
</style></head>
<body>
<div class="grid">
  <!-- 1. Position Size & Risk-Reward -->
  <div class="card">
    <h3>1. Position Size &amp; Risk-Reward</h3>
    <div class="sub">Calculate exact quantity, risk capital, and R:R ratio before entering.</div>
    <div class="row">
      <div><label>Account Capital (₹ / $)</label><input id="ps_cap" type="number" value="100000" oninput="calcPS()"></div>
      <div><label>Risk per Trade (%)</label><input id="ps_risk" type="number" step="0.1" value="1.5" oninput="calcPS()"></div>
    </div>
    <div class="row">
      <div><label>Entry Price</label><input id="ps_entry" type="number" step="any" value="500" oninput="calcPS()"></div>
      <div><label>Stop Loss Price</label><input id="ps_sl" type="number" step="any" value="485" oninput="calcPS()"></div>
    </div>
    <label>Target Price</label>
    <input id="ps_tgt" type="number" step="any" value="545" oninput="calcPS()">
    <div class="res" id="ps_out"></div>
  </div>

  <!-- 2. Pivot Point & Fibonacci -->
  <div class="card">
    <h3>2. Pivot Point &amp; Fibonacci</h3>
    <div class="sub">Classic Pivot (PP, R1-R3, S1-S3) &amp; key Fibonacci retracement levels.</div>
    <div class="row">
      <div><label>Previous High</label><input id="pv_h" type="number" step="any" value="2520" oninput="calcPV()"></div>
      <div><label>Previous Low</label><input id="pv_l" type="number" step="any" value="2440" oninput="calcPV()"></div>
    </div>
    <label>Previous Close</label>
    <input id="pv_c" type="number" step="any" value="2495" oninput="calcPV()">
    <div class="lvl-grid" id="pv_out"></div>
  </div>

  <!-- 3. Compound / SIP Return -->
  <div class="card">
    <h3>3. Compound / SIP Return</h3>
    <div class="sub">Project long-term wealth growth with monthly SIP &amp; lump-sum capital.</div>
    <div class="row">
      <div><label>Initial Capital</label><input id="sip_init" type="number" value="50000" oninput="calcSIP()"></div>
      <div><label>Monthly SIP</label><input id="sip_m" type="number" value="10000" oninput="calcSIP()"></div>
    </div>
    <div class="row">
      <div><label>Expected Return (% / yr)</label><input id="sip_r" type="number" step="0.5" value="14" oninput="calcSIP()"></div>
      <div><label>Duration (Years)</label><input id="sip_y" type="number" value="10" oninput="calcSIP()"></div>
    </div>
    <div class="res" id="sip_out"></div>
  </div>
</div>

<script>
function fmt(n){return isFinite(n)?Number(n).toLocaleString('en-IN',{maximumFractionDigits:2}):'0';}
function calcPS(){
  var cap=parseFloat(ps_cap.value)||0, rp=parseFloat(ps_risk.value)||0;
  var en=parseFloat(ps_entry.value)||0, sl=parseFloat(ps_sl.value)||0, tg=parseFloat(ps_tgt.value)||0;
  var riskAmt=cap*(rp/100);
  var slDist=Math.abs(en-sl);
  var qty=slDist>0?(riskAmt/slDist):0;
  var rewAmt=qty*Math.abs(tg-en);
  var rr=slDist>0?(Math.abs(tg-en)/slDist):0;
  ps_out.innerHTML='Position Size (Qty): <b>'+fmt(qty)+'</b><br>'+
    'Max Risk Amount: <b>'+fmt(riskAmt)+'</b><br>'+
    'Potential Reward: <b>'+fmt(rewAmt)+'</b><br>'+
    'Risk : Reward Ratio: <b>1 : '+rr.toFixed(2)+'</b>';
}
function calcPV(){
  var h=parseFloat(pv_h.value)||0, l=parseFloat(pv_l.value)||0, c=parseFloat(pv_c.value)||0;
  var pp=(h+l+c)/3;
  var r1=2*pp-l, s1=2*pp-h;
  var r2=pp+(h-l), s2=pp-(h-l);
  var r3=h+2*(pp-l), s3=l-2*(h-pp);
  var diff=h-l;
  var f382=h-0.382*diff, f50=h-0.5*diff, f618=h-0.618*diff;
  pv_out.innerHTML=
    '<div class="lvl"><span class="p">Pivot (PP)</span><span>'+pp.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="p">Fib 50%</span><span>'+f50.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="r">R1</span><span>'+r1.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="s">S1</span><span>'+s1.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="r">R2</span><span>'+r2.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="s">S2</span><span>'+s2.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="r">R3</span><span>'+r3.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="s">S3</span><span>'+s3.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="p">Fib 38.2%</span><span>'+f382.toFixed(2)+'</span></div>'+
    '<div class="lvl"><span class="p">Fib 61.8%</span><span>'+f618.toFixed(2)+'</span></div>';
}
function calcSIP(){
  var init=parseFloat(sip_init.value)||0, m=parseFloat(sip_m.value)||0;
  var r=(parseFloat(sip_r.value)||0)/100/12, n=(parseFloat(sip_y.value)||0)*12;
  var fvInit=init*Math.pow(1+r,n);
  var fvSip=r>0?(m*((Math.pow(1+r,n)-1)/r)*(1+r)):(m*n);
  var totalVal=fvInit+fvSip;
  var invested=init+(m*n);
  var estRet=totalVal-invested;
  sip_out.innerHTML='Total Invested: <b>'+fmt(invested)+'</b><br>'+
    'Estimated Returns: <b>'+fmt(estRet)+'</b><br>'+
    'Total Future Value: <b>'+fmt(totalVal)+'</b>';
}
calcPS(); calcPV(); calcSIP();
</script></body></html>"""
    components.html(calc_html, height=430, scrolling=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    render_partner_brokers_section(compact=True)
    render_ad_slot("tools_bottom_banner", "Calculators Bottom Banner", min_height=90)


# =========================================================
# 4. FREE PRE-TRADE CHECKLIST & TRADING JOURNAL (/journal/)
# =========================================================
def render_journal_page():
    inject_seo_meta(
        "Free Pre-Trade Checklist & Trading Journal",
        "Interactive Pre-Trade Checklist and Trading Journal stored locally in your browser with instant CSV export.",
    )
    st.markdown(
        """
        <div class="fintech-hero-card">
            <h1 style="margin:0; font-size:1.85rem;">📓 Pre-Trade Checklist &amp; Trading Journal</h1>
            <p style="color:#94A3B8; margin:4px 0 0 0; font-size:0.9rem;">
                Saved automatically in your browser (localStorage) with one-click CSV export — 100% free &amp; private.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    journal_html = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{box-sizing:border-box;margin:0;padding:0;}
body{background:#080C14;color:#E2E8F0;font-family:'Inter',-apple-system,sans-serif;padding:4px;}
.card{background:#0F172A;border:1px solid rgba(255,255,255,0.08);border-radius:14px;padding:18px;margin-bottom:16px;}
h3{font-size:1.05rem;color:#F8FAFC;margin-bottom:10px;}
.chk-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;}
.chk{display:flex;align-items:center;gap:8px;background:#080C14;padding:10px 12px;border-radius:8px;border:1px solid rgba(255,255,255,0.06);font-size:0.84rem;cursor:pointer;}
.chk input{width:16px;height:16px;accent-color:#10B981;}
.score{margin-top:10px;font-size:0.85rem;font-weight:700;color:#10B981;}
.form-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:12px;}
input,select{width:100%;padding:8px 10px;border-radius:8px;border:1px solid rgba(255,255,255,0.12);background:#080C14;color:#F8FAFC;font-size:0.85rem;}
.btns{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px;}
button{padding:9px 16px;border-radius:8px;border:none;font-weight:700;font-size:0.83rem;cursor:pointer;}
.btn-add{background:#10B981;color:#080C14;}
.btn-exp{background:#F59E0B;color:#111827;}
.btn-clr{background:#1E293B;color:#EF4444;border:1px solid rgba(239,68,68,0.3);}
table{width:100%;border-collapse:collapse;font-size:0.82rem;}
th,td{padding:9px 10px;text-align:left;border-bottom:1px solid rgba(255,255,255,0.07);}
th{color:#94A3B8;font-size:0.75rem;text-transform:uppercase;}
.long{color:#10B981;font-weight:700;} .short{color:#EF4444;font-weight:700;}
</style></head>
<body>
<div class="card">
  <h3>✅ Pre-Trade Discipline Checklist</h3>
  <div class="chk-grid" id="chk_list">
    <label class="chk"><input type="checkbox" onchange="updChk()"> Higher-Timeframe Trend Aligned</label>
    <label class="chk"><input type="checkbox" onchange="updChk()"> Key Support / Resistance Verified</label>
    <label class="chk"><input type="checkbox" onchange="updChk()"> Risk &le; 1–2% of Account Capital</label>
    <label class="chk"><input type="checkbox" onchange="updChk()"> Hard Stop-Loss Level Defined</label>
    <label class="chk"><input type="checkbox" onchange="updChk()"> Risk : Reward &ge; 1 : 2</label>
    <label class="chk"><input type="checkbox" onchange="updChk()"> Calm Mindset (No FOMO / Revenge)</label>
  </div>
  <div class="score" id="chk_score">Readiness: 0 / 6 checks completed</div>
</div>

<div class="card">
  <h3>📝 Trading Journal Log</h3>
  <div class="form-row">
    <input id="j_sym" placeholder="Symbol (e.g. BTCUSDT)" />
    <select id="j_dir"><option value="LONG">LONG</option><option value="SHORT">SHORT</option></select>
    <input id="j_en" type="number" step="any" placeholder="Entry Price" />
    <input id="j_ex" type="number" step="any" placeholder="Exit Price" />
    <input id="j_note" placeholder="Setup / Notes (e.g. RSI bounce)" />
  </div>
  <div class="btns">
    <button class="btn-add" onclick="addTrade()">➕ Add Trade</button>
    <button class="btn-exp" onclick="exportCSV()">⬇️ Export CSV</button>
    <button class="btn-clr" onclick="clearAll()">🗑️ Clear Journal</button>
  </div>
  <div style="overflow-x:auto;">
    <table>
      <thead><tr><th>Date</th><th>Symbol</th><th>Direction</th><th>Entry</th><th>Exit</th><th>Change %</th><th>Notes</th><th></th></tr></thead>
      <tbody id="j_body"></tbody>
    </table>
  </div>
</div>

<script>
var KEY='market_app_free_journal_v1';
function updChk(){
  var boxes=document.querySelectorAll('#chk_list input[type=checkbox]');
  var done=[].filter.call(boxes,function(b){return b.checked;}).length;
  var el=document.getElementById('chk_score');
  el.textContent='Readiness: '+done+' / '+boxes.length+' checks completed'+(done===boxes.length?' — Ready to Execute!':'');
  el.style.color=done>=5?'#10B981':(done>=3?'#F59E0B':'#94A3B8');
}
function loadTrades(){
  try{return JSON.parse(localStorage.getItem(KEY)||'[]');}catch(e){return [];}
}
function saveTrades(arr){localStorage.setItem(KEY,JSON.stringify(arr));}
function render(){
  var arr=loadTrades(),tb=document.getElementById('j_body');
  if(!arr.length){tb.innerHTML='<tr><td colspan="8" style="color:#64748B;text-align:center;">No trades logged yet. Add your first trade above!</td></tr>';return;}
  tb.innerHTML=arr.map(function(t,i){
    var pct=((t.dir==='LONG'?(t.ex-t.en):(t.en-t.ex))/t.en*100);
    var pStr=isFinite(pct)?((pct>=0?'+':'')+pct.toFixed(2)+'%'):'-';
    var pCol=pct>=0?'#10B981':'#EF4444';
    return '<tr><td>'+t.date+'</td><td><b>'+t.sym+'</b></td><td class="'+(t.dir==='LONG'?'long':'short')+'">'+t.dir+'</td><td>'+t.en+'</td><td>'+t.ex+'</td><td style="color:'+pCol+';font-weight:700;">'+pStr+'</td><td>'+t.note+'</td><td><button onclick="delTrade('+i+')" style="background:transparent;color:#94A3B8;padding:2px 6px;">✕</button></td></tr>';
  }).join('');
}
function addTrade(){
  var sym=(j_sym.value||'').trim().toUpperCase();
  var en=parseFloat(j_en.value), ex=parseFloat(j_ex.value);
  if(!sym||!isFinite(en)||!isFinite(ex)){alert('Please enter Symbol, Entry, and Exit price.');return;}
  var arr=loadTrades();
  arr.unshift({date:new Date().toISOString().slice(0,10),sym:sym,dir:j_dir.value,en:en,ex:ex,note:(j_note.value||'').replace(/</g,'')});
  saveTrades(arr);
  j_sym.value=''; j_en.value=''; j_ex.value=''; j_note.value='';
  render();
}
function delTrade(i){var a=loadTrades();a.splice(i,1);saveTrades(a);render();}
function clearAll(){if(confirm('Clear all journal entries?')){localStorage.removeItem(KEY);render();}}
function exportCSV(){
  var arr=loadTrades();if(!arr.length){alert('No entries to export.');return;}
  var rows=[['Date','Symbol','Direction','Entry','Exit','Notes']];
  arr.forEach(function(t){rows.push([t.date,t.sym,t.dir,t.en,t.ex,'"'+(t.note||'').replace(/"/g,'""')+'"']);});
  var csv=rows.map(function(r){return r.join(',');}).join('\\n');
  var blob=new Blob([csv],{type:'text/csv'});
  var a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='trading_journal.csv';a.click();
}
render();
</script></body></html>"""
    components.html(journal_html, height=620, scrolling=True)
    render_ad_slot("journal_bottom_banner", "Journal Bottom Banner", min_height=90)


# =========================================================
# 5. LEARN TECHNICAL ANALYSIS GLOSSARY (/learn/)
# =========================================================
def render_learn_page():
    inject_seo_meta(
        "Learn Technical Analysis | RSI, MACD, EMA, Support & Resistance",
        "Free educational guides on RSI, MACD, Moving Averages (EMA/SMA), Support & Resistance, Volume Analysis, and Candlestick Patterns.",
    )
    st.markdown(
        """
        <div class="fintech-hero-card">
            <h1 style="margin:0; font-size:1.85rem;">📚 Learn Technical Analysis</h1>
            <p style="color:#94A3B8; margin:4px 0 0 0; font-size:0.9rem;">
                Clear, practical guides to technical indicators, price action, and volume analysis.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_ad_slot("learn_top_banner", "Learn Top Banner", min_height=85)

    for topic in TECHNICAL_GLOSSARY:
        with st.container():
            st.markdown(
                f"""
                <div class="fintech-card" style="margin-bottom: 12px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                        <h3 style="margin:0; color:#F8FAFC; font-size:1.12rem;">{html.escape(topic['title'])}</h3>
                        <span class="badge-bullish" style="font-size:0.72rem;">{html.escape(topic['tag'])}</span>
                    </div>
                    <p style="color:#CBD5E1; font-size:0.92rem; margin-bottom:8px;">{html.escape(topic['summary'])}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            for bullet in topic["details"]:
                st.markdown(f"- {bullet}")
            st.markdown("<br>", unsafe_allow_html=True)

    render_partner_brokers_section(compact=True)
    render_ad_slot("learn_bottom_banner", "Learn Bottom Banner", min_height=90)


# =========================================================
# 6. MARKET HOLIDAYS & SESSION TIMINGS (/market-timings/)
# =========================================================
def render_market_timings_page():
    inject_seo_meta(
        "Market Holidays & Global Session Timings",
        "Live reference of NSE, BSE, MCX, NYSE, LSE, Tokyo, and 24/7 Crypto market session timings and annual holidays.",
    )
    st.markdown(
        """
        <div class="fintech-hero-card">
            <h1 style="margin:0; font-size:1.85rem;">🕒 Market Holidays &amp; Session Timings</h1>
            <p style="color:#94A3B8; margin:4px 0 0 0; font-size:0.9rem;">
                Major global exchange trading hours (IST &amp; UTC) and annual market holiday calendar.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.subheader("🌐 Global Market Session Timings")
    st.dataframe(MARKET_SESSIONS, use_container_width=True, hide_index=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    st.subheader("📅 Annual Market Holidays (2026)")
    st.dataframe(MARKET_HOLIDAYS, use_container_width=True, hide_index=True)

    render_ad_slot("timings_bottom_banner", "Market Timings Banner", min_height=90)


# =========================================================
# 7 & 8. ABOUT, CONTACT, PRIVACY, TERMS, DISCLAIMER & COMMUNITY
# =========================================================
def render_about_legal_page():
    inject_seo_meta(
        "About Us, Contact, Privacy Policy, Terms & Disclaimer",
        "Official legal disclosures, privacy policy, terms of use, and educational disclaimer for Market Analysis App.",
    )
    st.markdown(
        """
        <div class="fintech-hero-card">
            <h1 style="margin:0; font-size:1.85rem;">ℹ️ About Us &amp; Legal Disclosures</h1>
            <p style="color:#94A3B8; margin:4px 0 0 0; font-size:0.9rem;">
                Transparency, compliance, and contact information.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    t1, t2, t3, t4, t5 = st.tabs(["About Us", "Contact Us", "Privacy Policy", "Terms of Use", "Disclaimer"])
    with t1:
        st.markdown(f"""
        **{SITE_NAME}** is a 100% free quantitative market charting and educational analytics platform operated by **{LEGAL_OWNER}**.
        Our mission is to provide fast, accessible technical analysis charts, position-sizing calculators, trade journaling tools, and learning resources for market learners.
        """)
    with t2:
        st.markdown(f"""
        - **Legal Name / Proprietor:** {LEGAL_OWNER}
        - **Support Email:** `{SUPPORT_EMAIL}`
        - **Response Time:** 24–48 business hours
        """)
    with t3:
        st.markdown(f"""
        **Privacy Policy:** {SITE_NAME} (operated by **{LEGAL_OWNER}**) collects only minimal account details (username, email, mobile) when you choose to register.
        Browser tools such as the Trading Journal store data locally in your browser (`localStorage`). We do not sell personal information to third parties.
        Third-party advertising partners (such as Google AdSense) may use cookies to serve relevant ads.
        """)
    with t4:
        st.markdown(f"""
        **Terms of Use:** By accessing {SITE_NAME}, you agree to use all charts, indicators, calculators, and articles strictly for educational and informational purposes.
        All tools are provided "as is" without warranties of accuracy or uptime.
        """)
    with t5:
        st.warning(
            "**Disclaimer:** For educational and analytical purposes only. Not financial or investment advice. "
            "Cryptocurrency and equity markets carry substantial risk. Always consult a SEBI-registered or licensed financial advisor before making investment decisions."
        )


def render_community_and_footer():
    """Render 'Join Free Market Updates' section + AdSense-compliant legal footer."""
    st.markdown("<hr>", unsafe_allow_html=True)
    comm_html = "\n".join(line.strip() for line in f"""
        <div class="fintech-card" style="text-align:center; padding: 1.5rem;">
            <h3 style="margin:0 0 6px 0; color:#F8FAFC;">📢 Join Free Market Updates</h3>
            <p style="color:#94A3B8; font-size:0.88rem; margin-bottom:14px;">
                Get daily chart breakdowns, technical setups, and platform updates — 100% free.
            </p>
            <div style="display:flex; justify-content:center; gap:12px; flex-wrap:wrap;">
                <a href="{html.escape(COMMUNITY_LINKS['telegram_url'])}" target="_blank" rel="noopener noreferrer"
                   style="padding:9px 18px; border-radius:8px; background:#0284C7; color:#fff; font-weight:700; font-size:0.85rem; text-decoration:none;">
                    ✈️ Join Telegram Channel
                </a>
                <a href="{html.escape(COMMUNITY_LINKS['whatsapp_url'])}" target="_blank" rel="noopener noreferrer"
                   style="padding:9px 18px; border-radius:8px; background:#16A34A; color:#fff; font-weight:700; font-size:0.85rem; text-decoration:none;">
                    💬 Join WhatsApp Updates
                </a>
            </div>
        </div>
    """.splitlines() if line.strip())
    st.markdown(comm_html, unsafe_allow_html=True)
    st.markdown(
        f"""
        <div style="text-align:center; color:#64748B; font-size:0.78rem; margin-top:1rem; line-height:1.7;">
            <div><b>Disclaimer:</b> For educational and analytical purposes only. Not financial or investment advice.</div>
            <div>© 2026 {SITE_NAME} · Operated by <b style="color:#94A3B8;">{LEGAL_OWNER}</b> · Support: {SUPPORT_EMAIL}</div>
            <div>About Us · Contact Us · Privacy Policy · Terms of Use · Disclaimer</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
