import streamlit as st
import streamlit.components.v1 as components
import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl
import google.generativeai as genai

st.set_page_config(page_title="💧 Tank Controller", page_icon="💧", layout="wide")

# ── API ───────────────────────────────────────────────────────────────────────
GEMINI_API_KEY = "AIzaSyBqspDu3THZQIs6C9wx9VHMFimb-tY68u0"  # 👈 paste your key
genai.configure(api_key=GEMINI_API_KEY)
gemini = genai.GenerativeModel("gemini-pro")

# ── Fuzzy System ──────────────────────────────────────────────────────────────
@st.cache_resource
def build_fuzzy():
    wl = ctrl.Antecedent(np.arange(0, 101, 1), 'water_level')
    ir = ctrl.Antecedent(np.arange(0, 101, 1), 'inflow_rate')
    ps = ctrl.Consequent(np.arange(0, 101, 1), 'pump_speed')

    # water_level membership functions
    wl['low']    = fuzz.trimf(wl.universe, [0,   0,  50])
    wl['medium'] = fuzz.trimf(wl.universe, [20, 50,  80])
    wl['high']   = fuzz.trimf(wl.universe, [60, 100, 100])

    # inflow_rate membership functions  ← fixed: slow/normal/fast
    ir['slow']   = fuzz.trimf(ir.universe, [0,   0,  50])
    ir['normal'] = fuzz.trimf(ir.universe, [25, 50,  75])
    ir['fast']   = fuzz.trimf(ir.universe, [50, 100, 100])

    # pump_speed membership functions
    ps['low']    = fuzz.trimf(ps.universe, [0,   0,  50])
    ps['medium'] = fuzz.trimf(ps.universe, [20, 50,  80])
    ps['high']   = fuzz.trimf(ps.universe, [60, 100, 100])

    rules = [
        ctrl.Rule(wl['low']    & ir['slow'],   ps['low']),
        ctrl.Rule(wl['low']    & ir['normal'], ps['medium']),
        ctrl.Rule(wl['low']    & ir['fast'],   ps['high']),
        ctrl.Rule(wl['medium'] & ir['slow'],   ps['low']),
        ctrl.Rule(wl['medium'] & ir['normal'], ps['medium']),
        ctrl.Rule(wl['medium'] & ir['fast'],   ps['high']),
        ctrl.Rule(wl['high']   & ir['slow'],   ps['medium']),
        ctrl.Rule(wl['high']   & ir['normal'], ps['high']),
        ctrl.Rule(wl['high']   & ir['fast'],   ps['high']),
    ]
    return ctrl.ControlSystem(rules)

fuzzy_system = build_fuzzy()

def get_pump(level, inflow):
    try:
        sim = ctrl.ControlSystemSimulation(fuzzy_system)
        sim.input['water_level'] = level
        sim.input['inflow_rate'] = inflow
        sim.compute()
        return sim.output['pump_speed']
    except:
        return 50.0

def ai_balance(pump, inflow, level, lo, hi):
    try:
        r = gemini.generate_content(
            f"Tank level:{level:.0f}% pump:{pump:.0f} inflow:{inflow:.0f}. "
            f"Target {lo}-{hi}%. Return ONLY two numbers: pump,inflow"
        )
        p, i = map(float, r.text.strip().split(","))
        return max(0, min(100, p)), max(0, min(100, i))
    except:
        return pump, inflow

# ── SVG Tank ──────────────────────────────────────────────────────────────────
def tank_html(level, pump_on, inflow_on, lo, hi):
    pct = max(0.0, min(100.0, level))
    H, W = 240, 120
    wh   = int(H * pct / 100)
    wy   = 30 + (H - wh)

    if lo <= pct <= hi:  color, status = "#0ea5e9", f"✅ BALANCED"
    elif pct < lo:        color, status = "#f59e0b", "⬇ LOW"
    else:                 color, status = "#ef4444", "⬆ HIGH"

    zhy = 30 + int(H * (1 - hi / 100))   # high zone line y
    zly = 30 + int(H * (1 - lo / 100))   # low zone line y

    def drops(cx, base, on):
        if not on: return ""
        return "".join([
            f'<circle cx="{cx}" cy="{base+i*9}" r="3" fill="{color}">'
            f'<animate attributeName="cy" values="{base+i*9};{base+i*9+26}" dur="0.5s" begin="{i*0.17}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="1;0" dur="0.5s" begin="{i*0.17}s" repeatCount="indefinite"/>'
            f'</circle>' for i in range(3)])

    wave = ""
    if wh > 5:
        wave = (
            f'<path d="M12,{wy} Q{12+30},{wy-5} {12+60},{wy} Q{12+90},{wy+5} {12+W-4},{wy} L{12+W-4},{wy+10} L12,{wy+10} Z"'
            f' fill="{color}" opacity="0.4">'
            f'<animate attributeName="d" dur="2s" repeatCount="indefinite"'
            f' values="M12,{wy} Q{12+30},{wy-5} {12+60},{wy} Q{12+90},{wy+5} {12+W-4},{wy} L{12+W-4},{wy+10} L12,{wy+10} Z;'
            f'M12,{wy+4} Q{12+30},{wy-1} {12+60},{wy+4} Q{12+90},{wy+9} {12+W-4},{wy+4} L{12+W-4},{wy+10} L12,{wy+10} Z;'
            f'M12,{wy} Q{12+30},{wy-5} {12+60},{wy} Q{12+90},{wy+5} {12+W-4},{wy} L{12+W-4},{wy+10} L12,{wy+10} Z"/>'
            f'</path>'
        )

    return f"""<!DOCTYPE html><html><body style="margin:0;background:#0a0f1e;display:flex;justify-content:center;">
    <svg width="200" height="380" xmlns="http://www.w3.org/2000/svg">
      <!-- Inflow pipe top -->
      <rect x="79" y="0" width="14" height="34" fill="#334155" rx="3" opacity="{'1' if inflow_on else '0.3'}"/>
      <text x="86" y="12" text-anchor="middle" font-size="8" fill="#64748b" font-family="monospace">IN</text>
      {drops(86, 2, inflow_on)}

      <!-- Tank body -->
      <rect x="10" y="30" width="{W}" height="{H}" fill="#0f172a" stroke="#334155" stroke-width="2.5" rx="8"/>
      <clipPath id="c"><rect x="12" y="32" width="{W-4}" height="{H-4}" rx="6"/></clipPath>
      <g clip-path="url(#c)">
        <rect x="12" y="{wy}" width="{W-4}" height="{wh}" fill="{color}" opacity="0.75"/>
        {wave}
      </g>

      <!-- Zone lines -->
      <line x1="10" y1="{zhy}" x2="{10+W}" y2="{zhy}" stroke="#22d3ee" stroke-width="1" stroke-dasharray="5,4" opacity="0.8"/>
      <text x="{14+W}" y="{zhy+4}" font-size="9" fill="#22d3ee" font-family="monospace">{hi}%</text>
      <line x1="10" y1="{zly}" x2="{10+W}" y2="{zly}" stroke="#22d3ee" stroke-width="1" stroke-dasharray="5,4" opacity="0.8"/>
      <text x="{14+W}" y="{zly+4}" font-size="9" fill="#22d3ee" font-family="monospace">{lo}%</text>

      <!-- Current level label -->
      <text x="{10+W//2}" y="{max(wy-6,42)}" text-anchor="middle" font-size="12"
            fill="{color}" font-family="monospace" font-weight="bold">{pct:.0f}%</text>

      <!-- Pump pipe bottom -->
      <rect x="53" y="{30+H}" width="14" height="34" fill="#334155" rx="3" opacity="{'1' if pump_on else '0.3'}"/>
      <text x="60" y="{30+H+46}" text-anchor="middle" font-size="8" fill="#64748b" font-family="monospace">OUT</text>
      {drops(60, 30+H+2, pump_on)}

      <!-- Status -->
      <text x="100" y="{30+H+64}" text-anchor="middle" font-size="13"
            fill="{color}" font-family="monospace" font-weight="bold">{status}  {pct:.1f}%</text>
    </svg></body></html>"""

# ── Session state ─────────────────────────────────────────────────────────────
for k, v in [("started",False),("pump_on",False),("inflow_on",False),
              ("level",50.0),("tick",0),("pump_val",0.0),
              ("inflow_slider",50.0),("zone_lo",65),("zone_hi",80)]:
    if k not in st.session_state:
        st.session_state[k] = v

# ══════════════════════════════════════════════════════════════════════════════
# STARTUP SCREEN
# ══════════════════════════════════════════════════════════════════════════════
if not st.session_state.started:
    st.title("💧 Tank Controller — Setup")
    st.divider()
    left, right = st.columns(2, gap="large")
    with left:
        init_level  = st.slider("🪣 Starting Water Level (%)", 0, 100, 50)
        init_inflow = st.slider("🌊 Initial Inflow Rate (%)",  0, 100, 50)
        zone_range  = st.slider("🎯 Target Maintain Zone (%)", 0, 100, (65, 80))
        init_pump   = st.toggle("Pump ON at start",   False)
        init_flow   = st.toggle("Inflow ON at start", True)
        st.caption(f"System will maintain level between **{zone_range[0]}%** and **{zone_range[1]}%**")
        if st.button("🚀 Start Simulation", use_container_width=True):
            st.session_state.update(
                level=float(init_level), inflow_slider=float(init_inflow),
                pump_on=init_pump, inflow_on=init_flow, started=True,
                tick=0, zone_lo=zone_range[0], zone_hi=zone_range[1]
            )
            st.rerun()
    with right:
        st.markdown("**Live Preview**")
        components.html(tank_html(init_level, init_flow, init_pump,
                                  zone_range[0], zone_range[1]), height=380)
    st.stop()

# ══════════════════════════════════════════════════════════════════════════════
# MAIN SIMULATION
# ══════════════════════════════════════════════════════════════════════════════
lo, hi = st.session_state.zone_lo, st.session_state.zone_hi

st.title("💧 AI Tank Controller")
st.caption(f"Fuzzy Logic + Gemini AI · Target Zone: **{lo}% – {hi}%**")

with st.sidebar:
    st.markdown("### Controls")
    inflow_input = st.slider("Inflow Rate (%)", 0.0, 100.0, float(st.session_state.inflow_slider), 0.5)
    st.session_state.inflow_slider = inflow_input  # always tracks slider, never overwritten by sim

    # Target zone can be adjusted live too
    zone_live = st.slider("🎯 Maintain Zone (%)", 0, 100, (lo, hi))
    st.session_state.zone_lo, st.session_state.zone_hi = zone_live[0], zone_live[1]
    lo, hi = zone_live[0], zone_live[1]

    c1, c2 = st.columns(2)
    if c1.button("🟢 Pump"):   st.session_state.pump_on   = True
    if c2.button("🔴 Pump"):   st.session_state.pump_on   = False
    c3, c4 = st.columns(2)
    if c3.button("🟢 Inflow"): st.session_state.inflow_on = True
    if c4.button("🔴 Inflow"): st.session_state.inflow_on = False
    if st.button("🔄 Reset", use_container_width=True):
        st.session_state.started = False; st.rerun()

@st.fragment(run_every=0.8)
def run_sim():
    lo = st.session_state.zone_lo
    hi = st.session_state.zone_hi
    inflow_input = st.session_state.inflow_slider  # always matches slider

    if st.session_state.pump_on or st.session_state.inflow_on:
        pump   = get_pump(st.session_state.level, inflow_input) if st.session_state.pump_on else 0.0
        inflow = inflow_input if st.session_state.inflow_on else 0.0
        pump, inflow = ai_balance(pump, inflow, st.session_state.level, lo, hi)

        if   st.session_state.level < lo: inflow += 10; pump -= 10
        elif st.session_state.level > hi: pump   += 10; inflow -= 10

        pump, inflow = max(0, min(100, pump)), max(0, min(100, inflow))
        st.session_state.level = max(0, min(100, st.session_state.level + inflow*0.08 - pump*0.08))
        st.session_state.tick += 1
        st.session_state.pump_val = pump
        # do NOT overwrite inflow_slider here

    level = st.session_state.level
    col1, col2 = st.columns([1, 2], gap="large")

    with col1:
        components.html(
            tank_html(level, st.session_state.pump_on, st.session_state.inflow_on, lo, hi),
            height=420
        )

    with col2:
        st.markdown("### 📊 Live Metrics")
        m1, m2 = st.columns(2)
        m3, m4 = st.columns(2)
        m1.metric("💧 Water Level",   f"{level:.1f}%")
        m2.metric("🔧 Pump Speed",    f"{st.session_state.pump_val:.1f}")
        m3.metric("🌊 Inflow Rate",   f"{st.session_state.inflow_slider:.1f}")
        m4.metric("⏱ Elapsed Ticks", st.session_state.tick)

        st.markdown("### 🎯 Zone Status")
        if   lo <= level <= hi: st.success(f"✅ BALANCED — Level {level:.1f}% is within target {lo}–{hi}%")
        elif level < lo:         st.warning(f"⬇ LOW — Level {level:.1f}% is below target {lo}%")
        else:                    st.error(  f"⬆ HIGH — Level {level:.1f}% is above target {hi}%")

        st.markdown("### 📈 Fill Level")
        st.progress(int(level))
        st.caption(f"Target zone: {lo}% ── {hi}%")

        st.markdown("### 🔌 Device State")
        d1, d2 = st.columns(2)
        d1.info(f"Pump:   {'🟢 ON' if st.session_state.pump_on else '🔴 OFF'}")
        d2.info(f"Inflow: {'🟢 ON' if st.session_state.inflow_on else '🔴 OFF'}")

run_sim()