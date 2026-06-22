"""
Portfolio Analyzer — Streamlit Application
Design aligned with the provided HTML maquette.
"""

import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from core.aggregator import (
    build_positions_table,
    build_summary_by_company,
    build_summary_by_country,
    compute_pnl_summary,
)
from core.cump_engine import CUMPEngine
from core.fifo_engine import FIFOEngine
from core.parser import (
    auto_map_columns,
    detect_header_row,
    load_excel,
    parse_transactions,
)
from utils.auth import login, register
from utils.db import (
    get_preferences,
    get_user_id,
    init_db,
    migrate_from_json,
    save_dark_mode,
)
from utils.exporters import export_to_excel
from utils.validators import validate_mapping_completeness, validate_transactions

init_db()
migrate_from_json(Path('users.json'))

st.set_page_config(
    page_title='Portfolio Analyzer',
    page_icon='📊',
    layout='wide',
    initial_sidebar_state='expanded',
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Inter+Tight:wght@500;600;700&display=swap');
:root {
  --bg: #eef0f5;
  --surface: #ffffff;
  --border: #e3e6ee;
  --border-2: #cdd1df;
  --text-1: #0f1629;
  --text-2: #344060;
  --text-3: #6b7599;
  --text-4: #a0a8c0;
  --blue: #3b6ef5;
  --blue-2: #5585ff;
  --blue-light: #eff3fe;
  --blue-mid: #dce6fd;
  --green: #0f9956;
  --green-bg: #edfaf4;
  --red: #d63030;
  --red-bg: #fef0f0;
  --orange: #d4770a;
  --orange-bg: #fff8ee;
  --r: 12px;
  --shadow-sm: 0 1px 3px rgba(15,22,41,.06), 0 1px 2px rgba(15,22,41,.04);
  --shadow-md: 0 4px 20px rgba(15,22,41,.09);
  --shadow-lg: 0 8px 40px rgba(15,22,41,.12);
}

.dark {
  --bg: #1a1a1a;
  --surface: #2d2d2d;
  --border: #404040;
  --border-2: #555555;
  --text-1: #ffffff;
  --text-2: #cccccc;
  --text-3: #aaaaaa;
  --text-4: #888888;
  --blue-light: #1e3a5f;
  --blue-mid: #2c5aa0;
  --green-bg: #1e4a2e;
  --red-bg: #4a1e1e;
  --orange-bg: #4a2e1e;
}

html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"], .main, .block-container {
  font-family: 'Inter', sans-serif !important;
  background: var(--bg) !important;
  color: var(--text-1) !important;
}

#MainMenu, footer, header {
  visibility: hidden;
}

[data-testid="collapsedControl"] {
  visibility: visible !important;
}

[data-testid="stSidebar"] {
  min-width: 280px !important;
  width: 280px !important;
  transform: translateX(0px) !important;
  opacity: 1 !important;
  visibility: visible !important;
  background: var(--surface) !important;
}

[data-testid="stSidebar"] > div {
  visibility: visible !important;
}

[data-testid="collapsedControl"] {
  display: none !important;
}

[data-testid="stSidebar"] > div {
  padding: 20px 14px !important;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 6px 20px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 14px;
}
.brand-icon {
  width: 32px;
  height: 32px;
  background: var(--blue);
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 3px 10px rgba(59,110,245,.35);
}
.brand-name {
  font-family: 'Inter Tight', sans-serif;
  font-size: 13px;
  font-weight: 700;
  color: var(--text-1);
  letter-spacing: -.01em;
  line-height: 1.2;
}
.brand-ver {
  font-size: 9px;
  color: var(--text-4);
  margin-top: 1px;
  letter-spacing: .05em;
}
.upload-zone {
  background: linear-gradient(135deg, var(--blue-light), #f0f5ff);
  border: 1.5px dashed var(--blue-mid);
  border-radius: 10px;
  padding: 12px 13px;
  margin-bottom: 16px;
  position: relative;
  overflow: hidden;
}
.upload-zone:hover {
  border-color: var(--blue);
  transform: translateY(-1px);
  box-shadow: 0 4px 16px rgba(59,110,245,.12);
}
.uz-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.uz-icon { font-size: 16px; }
.uz-name { font-size: 11px; font-weight: 500; color: var(--blue); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.uz-ok { color: var(--green); font-size: 12px; font-weight: 700; }
.nav-label { font-size: 9px; letter-spacing: .12em; text-transform: uppercase; color: var(--text-4); font-weight: 600; padding: 0 8px; margin: 14px 0 5px; }
.nav-item { display: flex; align-items: center; gap: 9px; padding: 8px 10px; border-radius: 9px; font-size: 12px; color: var(--text-3); cursor: pointer; transition: all .16s ease; position: relative; overflow: hidden; }
.nav-item:hover { color: var(--text-1); background: var(--bg); }
.nav-item.active { background: var(--blue-light); color: var(--blue); font-weight: 600; }
.nav-badge { margin-left: auto; background: var(--border); color: var(--text-3); font-size: 9px; padding: 1px 6px; border-radius: 10px; font-weight: 600; transition: all .15s; }
.nav-item:hover .nav-badge, .nav-item.active .nav-badge { background: var(--blue-mid); color: var(--blue); }
.sb-foot { margin-top: auto; padding-top: 14px; border-top: 1px solid var(--border); }
.sb-user { display:flex; align-items:center; gap:9px; padding:9px 10px; border-radius:9px; cursor:pointer; transition:background .15s; margin-bottom:12px; }
.sb-user:hover { background: var(--bg); }
.ua { width:28px; height:28px; border-radius:50%; background: linear-gradient(135deg, var(--blue), var(--blue-2)); display:flex; align-items:center; justify-content:center; font-size:11px; font-weight:700; color:white; box-shadow:0 2px 8px rgba(59,110,245,.3); }
.un { font-size:12px; font-weight:500; color: var(--text-2); }
.ur { font-size:10px; color: var(--text-4); margin-top:1px; }
.btn-analyze { width:100%; padding:10px 14px; background: linear-gradient(135deg, var(--blue), var(--blue-2)); color:white; border:none; border-radius:9px; font-size:12px; font-weight:600; cursor:pointer; box-shadow:0 2px 12px rgba(59,110,245,.3); transition:all .2s ease; display:flex; align-items:center; justify-content:center; gap:7px; position:relative; overflow:hidden; }
.btn-analyze:hover { transform: translateY(-2px); box-shadow:0 6px 22px rgba(59,110,245,.45); }
.done-msg { display:flex; align-items:center; gap:7px; margin-top:9px; padding:8px 11px; background: var(--green-bg); border:1px solid #a7f3d0; border-radius:8px; font-size:11px; font-weight:500; color: var(--green); }
.topbar { height:52px; background: rgba(255,255,255,.92); backdrop-filter: blur(16px); border-bottom:1px solid var(--border); display:flex; align-items:center; justify-content:space-between; padding:0 28px; position:sticky; top:0; z-index:50; margin-bottom:20px; }
.tb-left { display:flex; align-items:center; gap:6px; }
.tb-crumb { font-size:12px; color: var(--text-4); }
.tb-sep { color: var(--border-2); font-size:14px; }
.tb-page { font-size:12px; font-weight:600; color: var(--text-1); }
.tb-right { display:flex; align-items:center; gap:8px; }
.pill { display:inline-flex; align-items:center; gap:5px; padding:5px 12px; border-radius:20px; font-size:11px; font-weight:500; border:1px solid transparent; cursor:pointer; transition:all .18s ease; }
.pill-warn { background: var(--orange-bg); color: var(--orange); border-color: rgba(252,211,77,.25); }
.pill-info { background: var(--bg); color: var(--text-3); border-color: var(--border); }
.pill-green { background: var(--green-bg); color: var(--green); border-color: rgba(167,243,208,.25); }
.live-dot { width:5px; height:5px; border-radius:50%; background: var(--green); animation:pulse 2s ease infinite; }
@keyframes pulse { 0%,100%{ box-shadow:0 0 0 0 rgba(15,153,86,.4); } 50%{ box-shadow:0 0 0 4px rgba(15,153,86,0); } }
.content { padding:0 28px 28px; }
.page-head { display:flex; align-items:center; justify-content:space-between; gap:12px; margin-bottom:20px; }
.page-title { font-family:'Inter Tight', sans-serif; font-size:21px; font-weight:700; color: var(--text-1); letter-spacing:-.025em; }
.page-sub { font-size:11px; color: var(--text-3); margin-top:3px; }
.head-btns { display:flex; gap:8px; }
.btn { display:inline-flex; align-items:center; gap:6px; padding:8px 17px; border-radius:9px; font-size:12px; font-weight:500; cursor:pointer; border:none; position:relative; overflow:hidden; transition:all .18s ease; }
.btn-outline { background:white; border:1px solid var(--border-2); color: var(--text-2); box-shadow: var(--shadow-sm); }
.btn-primary { background: linear-gradient(135deg, var(--blue), var(--blue-2)); color:white; box-shadow:0 2px 12px rgba(59,110,245,.3); }
.btn:hover { transform: translateY(-1px); }
.btn::after { content:''; position:absolute; inset:0; background: rgba(255,255,255,.15); opacity:0; transition:opacity .15s; }
.btn:hover::after { opacity:1; }
.kpi-grid { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap:12px; margin-bottom:22px; }
.kpi { background:white; border:1px solid var(--border); border-radius:var(--r); padding:17px 18px 15px; box-shadow:var(--shadow-sm); transition:all .22s ease; overflow:hidden; position:relative; }
.kpi:hover { transform:translateY(-3px); box-shadow:var(--shadow-lg); border-color:transparent; }
.kpi::after { content:''; position:absolute; top:0; left:0; right:0; height:3px; border-radius:var(--r) var(--r) 0 0; opacity:0; transition:opacity .22s; }
.kpi:hover::after { opacity:1; }
.kpi-a::after { background: linear-gradient(90deg, #3b6ef5, #a5c0ff); }
.kpi-b::after { background: linear-gradient(90deg, #5585ff, #90afff); }
.kpi-c::after { background: linear-gradient(90deg, #3b6ef5, #6ba0ff); }
.kpi-d::after { background: linear-gradient(90deg, #0f9956, #6ee7b7); }
.kpi-e::after { background: linear-gradient(90deg, #0f9956, #34d399); }
.kpi-top { display:flex; align-items:flex-start; justify-content:space-between; margin-bottom:11px; }
.kpi-label { font-size:9px; letter-spacing:.11em; text-transform:uppercase; font-weight:600; color: var(--text-3); }
.kpi-icon { width:28px; height:28px; border-radius:8px; display:flex; align-items:center; justify-content:center; flex-shrink:0; transition:transform .2s; }
.kpi:hover .kpi-icon { transform:scale(1.12) rotate(-5deg); }
.kpi-val { font-family:'Inter Tight',sans-serif; font-size:26px; font-weight:700; color: var(--text-1); letter-spacing:-.04em; line-height:1; }
.kpi-val.sm { font-size:20px; }
.kpi-val.grn { color: var(--green); }
.kpi-val.blu { color: var(--blue); }
.kpi-foot { margin-top:9px; font-size:11px; color: var(--text-4); display:flex; align-items:center; gap:5px; }
.tag { display:inline-flex; align-items:center; gap:3px; padding:2px 8px; border-radius:4px; font-size:10px; font-weight:600; }
.tag-g { background: var(--green-bg); color: var(--green); }
.tag-b { background: var(--blue-light); color: var(--blue); }
.tabs-bar { display:flex; gap:0; background:white; border:1px solid var(--border); border-radius:var(--r); padding:4px; box-shadow:var(--shadow-sm); width:fit-content; margin-bottom:20px; }
.tab { padding:7px 15px; border-radius:8px; font-size:12px; font-weight:500; color: var(--text-3); cursor:pointer; transition:all .15s ease; white-space:nowrap; }
.tab:hover { color: var(--text-1); background: var(--bg); }
.tab.active { background: var(--blue); color:white; box-shadow:0 2px 10px rgba(59,110,245,.3); }
.table-card { background:white; border:1px solid var(--border); border-radius:var(--r); overflow:hidden; box-shadow:var(--shadow-sm); transition:box-shadow .2s; margin-bottom:20px; }
.table-card:hover { box-shadow:var(--shadow-md); }
.stDataFrame table { font-family: 'Inter', sans-serif !important; font-size: 13px !important; }
.stDataFrame th { background: rgba(59,110,245,0.08) !important; color: var(--text-1) !important; }
.stDataFrame td { border-color: rgba(227,230,238,0.8) !important; }
.stDataFrame tbody tr:nth-child(odd) { background: rgba(59,110,245,0.02) !important; }
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)

if st.session_state.get("dark_mode", False):
    st.markdown(
        """
        <script>
        document.body.classList.add('dark');
        </script>
        """,
        unsafe_allow_html=True,
    )


def _fmt_number(value: float, decimals: int = 4) -> str:
    return f"{value:,.{decimals}f}"


def _color_pnl(val):
    color = "green" if val >= 0 else "red"
    return f"color: {color}; font-weight: bold"


def _display_styled(df: pd.DataFrame, height: int | None = None):
    if height is not None:
        st.dataframe(df, use_container_width=True, hide_index=True, height=height)
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)


def _apply_table_filters(df: pd.DataFrame, key_prefix: str, include_ticker: bool = True) -> pd.DataFrame:
    if df.empty:
        return df

    pays_choices = sorted(df["Pays"].dropna().unique()) if "Pays" in df.columns else []
    ent_choices = sorted(df["Entreprise"].dropna().unique()) if "Entreprise" in df.columns else []

    cols = st.columns(3)
    if pays_choices:
        pays = cols[0].multiselect("Tous les pays", pays_choices, key=f"{key_prefix}_pays")
    else:
        pays = []
    if ent_choices:
        entreprise = cols[1].multiselect("Toutes les entreprises", ent_choices, key=f"{key_prefix}_ent")
    else:
        entreprise = []
    ticker_search = ""
    if include_ticker and "Ticker" in df.columns:
        ticker_search = cols[2].text_input("Rechercher un ticker…", key=f"{key_prefix}_ticker")

    filtered = df.copy()
    if pays:
        filtered = filtered[filtered["Pays"].isin(pays)]
    if entreprise:
        filtered = filtered[filtered["Entreprise"].isin(entreprise)]
    if ticker_search and "Ticker" in filtered.columns:
        filtered = filtered[filtered["Ticker"].astype(str).str.contains(ticker_search.upper(), na=False)]
    return filtered


def _init_state():
    defaults = {
        "df_raw": None,
        "df_clean": None,
        "column_mapping": None,
        "sheet_names": [],
        "selected_sheet": None,
        "header_row": 0,
        "detected_header_row": 0,
        "fifo_result": None,
        "cump_result": None,
        "positions": None,
        "analysis_done": False,
        "errors": [],
        "warnings": [],
        "parse_warnings": [],
        "user": None,
        "user_id": None,
        "_uploaded_file_bytes": None,
        "_uploaded_file_name": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()


@st.cache_data
def _run_analysis_cached(df_bytes, sheet_name, header_row):
    """Cached analysis function to avoid recomputing on same data."""
    fobj = io.BytesIO(df_bytes)
    df, mapping, parse_warns = parse_transactions(
        fobj,
        sheet_name=sheet_name,
        column_mapping=None,
        header_row=header_row,
    )
    map_errors, map_warns = validate_mapping_completeness(mapping)
    errors, warnings = validate_transactions(df)
    if errors:
        return None, None, None, map_errors + errors, map_warns + parse_warns + warnings, mapping

    fifo = FIFOEngine()
    cump = CUMPEngine()
    fifo_result = fifo.process(df)
    cump_result = cump.process(df)
    positions = build_positions_table(fifo_result, cump_result)

    if fifo_result.errors:
        warnings += fifo_result.errors

    return df, fifo_result, cump_result, positions, warnings, mapping


def _run_analysis():
    st.session_state["analysis_done"] = False
    st.session_state["errors"] = []
    st.session_state["warnings"] = []
    with st.spinner("Analyse en cours..."):
        df, fifo_result, cump_result, positions, warnings, mapping = _run_analysis_cached(
            st.session_state["_uploaded_file_bytes"],
            st.session_state.get("selected_sheet"),
            st.session_state.get("header_row", 0),
        )
        if df is None:
            st.session_state["errors"] = warnings  # errors in this case
            st.session_state["analysis_done"] = False
            return

        st.session_state["column_mapping"] = mapping
        st.session_state["df_clean"] = df
        st.session_state["warnings"] = warnings
        st.session_state["fifo_result"] = fifo_result
        st.session_state["cump_result"] = cump_result
        st.session_state["positions"] = positions
        st.session_state["analysis_done"] = True



# Login page
if st.session_state["user"] is None:
    st.markdown(
        """
        <div class="topbar" style="justify-content:center;">
          <div class="tb-left">
            <span class="tb-crumb">Portfolio Analyzer</span>
            <span class="tb-sep">/</span>
            <span class="tb-page">Connexion</span>
          </div>
        </div>
        <div class="content" style="max-width:560px; margin:0 auto; padding-top:40px;">
          <div class="page-head">
            <div>
              <div class="page-title">Connexion</div>
              <div class="page-sub">Connectez-vous pour accéder à votre dashboard.</div>
            </div>
          </div>
        """,
        unsafe_allow_html=True,
    )

    login_user = st.text_input("Nom d'utilisateur", key="login_user")
    login_pass = st.text_input("Mot de passe", type="password", key="login_pass")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Se connecter", use_container_width=True):
            if login_user and login_pass:
                success, message = login(login_user, login_pass)
                if success:
                    st.session_state["user"] = login_user
                    st.session_state["user_id"] = get_user_id(login_user)
                    prefs = get_preferences(st.session_state["user_id"])
                    st.session_state["dark_mode"] = prefs.get("dark_mode", False)
                    st.rerun()
                else:
                    st.error(message)
            else:
                st.error("Veuillez saisir un nom d'utilisateur et un mot de passe.")

    with col2:
        if st.button("S'inscrire", use_container_width=True):
            if login_user and login_pass:
                success, message = register(login_user, login_pass)
                if success:
                    st.success(message)
                else:
                    st.error(message)
            else:
                st.error("Veuillez saisir un nom d'utilisateur et un mot de passe.")

    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()


with st.sidebar:
    st.sidebar.title("Portfolio Analyzer")
    st.sidebar.caption("FIFO strict · CUMP · v1.0")
    st.sidebar.markdown("---")

    uploaded = st.sidebar.file_uploader("Déposer un fichier Excel", type=["xlsx", "xls"], label_visibility="collapsed")
    if uploaded is not None:
        if uploaded.name != st.session_state.get("_uploaded_file_name"):
            st.session_state["_uploaded_file_bytes"] = uploaded.getvalue()
            st.session_state["_uploaded_file_name"] = uploaded.name
            try:
                fobj = io.BytesIO(st.session_state["_uploaded_file_bytes"])
                detected_row = detect_header_row(fobj)
                fobj = io.BytesIO(st.session_state["_uploaded_file_bytes"])
                df_raw, sheet_names, _ = load_excel(fobj, header_row=detected_row)
                st.session_state["df_raw"] = df_raw
                st.session_state["sheet_names"] = sheet_names
                st.session_state["detected_header_row"] = detected_row
                st.session_state["header_row"] = detected_row
                st.session_state["column_mapping"] = auto_map_columns(df_raw)
                st.session_state["analysis_done"] = False
            except Exception as exc:
                st.sidebar.error(f"Impossible de lire le fichier : {exc}")

    if st.session_state.get("_uploaded_file_name"):
        st.sidebar.markdown(
            f"""
            <div class="upload-zone">
              <div class="uz-row">
                <span class="uz-icon">📊</span>
                <span class="uz-name">{st.session_state['_uploaded_file_name']}</span>
                <span class="uz-ok">✓</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if st.session_state["sheet_names"]:
        st.sidebar.markdown("### Onglet")
        previous_sheet = st.session_state.get("selected_sheet")
        selected_index = 0
        if previous_sheet in st.session_state["sheet_names"]:
            selected_index = st.session_state["sheet_names"].index(previous_sheet)

        selected_sheet = st.sidebar.selectbox(
            "Onglet :",
            st.session_state["sheet_names"],
            index=selected_index,
            key="selected_sheet",
        )

        header_changed = selected_sheet != previous_sheet

        detected_row = st.session_state.get("detected_header_row", 0)
        header_row_input = st.sidebar.number_input(
            f"Ligne des en-têtes (détectée : {detected_row + 1})",
            min_value=1,
            max_value=30,
            value=st.session_state.get("header_row", detected_row) + 1,
            step=1,
            key="header_line",
        )
        new_header_row = int(header_row_input) - 1
        if new_header_row != st.session_state.get("header_row", detected_row):
            header_changed = True

        if header_changed:
            st.session_state["analysis_done"] = False
            st.session_state["df_clean"] = None
            st.session_state["fifo_result"] = None
            st.session_state["cump_result"] = None
            st.session_state["positions"] = None
            st.session_state["errors"] = []
            st.session_state["warnings"] = []
            try:
                fobj = io.BytesIO(st.session_state["_uploaded_file_bytes"])
                detected_row = detect_header_row(fobj, sheet_name=selected_sheet)
                fobj = io.BytesIO(st.session_state["_uploaded_file_bytes"])
                df_raw, _, _ = load_excel(
                    fobj,
                    sheet_name=selected_sheet,
                    header_row=new_header_row,
                )
                st.session_state["df_raw"] = df_raw
                st.session_state["detected_header_row"] = detected_row
                st.session_state["header_row"] = new_header_row
                st.session_state["column_mapping"] = auto_map_columns(df_raw)
            except Exception as exc:
                st.sidebar.error(f"Impossible de lire l’onglet sélectionné : {exc}")
        else:
            st.session_state["header_row"] = new_header_row

    analyze_btn = st.button("Analyser le portefeuille", type="primary", disabled=st.session_state["df_raw"] is None, use_container_width=True)
    if analyze_btn:
        _run_analysis()

    if st.session_state["analysis_done"]:
        st.markdown('<div class="done-msg">✓ Analyse terminée avec succès</div>', unsafe_allow_html=True)

    st.markdown("---")
    
    # Bloc utilisateur
    user = st.session_state.get("user", "Anonyme")
    user_initial = user[0].upper() if user else "?"
    st.markdown(
        f"""
        <div class="sb-user">
          <div class="ua">{user_initial}</div>
          <div>
            <div class="un">{user}</div>
            <div class="ur">Connecté</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    # Dark mode toggle
    dark_mode = st.sidebar.toggle("Mode sombre", value=st.session_state.get("dark_mode", False), key="dark_toggle")
    if dark_mode != st.session_state.get("dark_mode", False):
        st.session_state["dark_mode"] = dark_mode
        save_dark_mode(st.session_state.get("user_id"), dark_mode)
        st.rerun()
    
    if st.button("Se déconnecter", use_container_width=True, key="logout_btn"):
        st.session_state["user"] = None
        st.session_state["user_id"] = None
        st.rerun()
    
    st.markdown("---")
    st.markdown("[Aller au tableau Positions](#positions-actuelles)", unsafe_allow_html=True)
    st.markdown('<small>Portfolio Analyzer v1.0<br>FIFO strict + CUMP</small>', unsafe_allow_html=True)


# Main area
page_name = 'Dashboard'
df_raw = st.session_state.get('df_raw')
nb_tx = len(df_raw) if df_raw is not None else 0
page_subtitle = f"Portefeuille {st.session_state.get('selected_sheet') or '—'} · {nb_tx} transactions analysées"

st.markdown(
    f"""
    <div class="topbar">
      <div class="tb-left">
        <span class="tb-crumb">Portfolio Analyzer</span>
        <span class="tb-sep">/</span>
        <span class="tb-page">{page_name}</span>
      </div>
      <div class="tb-right">
        <div class="pill pill-info">FIFO strict + CUMP</div>
        <div class="pill pill-green"><span class="live-dot"></span>Analyse active</div>
      </div>
    </div>
    <div class="content">
      <div class="page-head" style="margin-bottom: 0;">
        <div>
          <div class="page-title">{page_name}</div>
          <div class="page-sub">{page_subtitle}</div>
        </div>
      </div>
    """,
    unsafe_allow_html=True,
)

# Boutons action
col_exp, col_new = st.columns([1, 1], gap="small")
with col_exp:
    if st.button("↓ Exporter", use_container_width=True, key="export_btn"):
        if st.session_state["df_clean"] is not None:
            try:
                results = {
                    "Transactions": st.session_state["df_clean"],
                    "Positions": st.session_state["positions"],
                    "FIFO Matchings": st.session_state["fifo_result"].to_matches_df() if st.session_state["fifo_result"] else pd.DataFrame(),
                    "Lots Restants": st.session_state["fifo_result"].to_remaining_df() if st.session_state["fifo_result"] else pd.DataFrame(),
                    "CUMP": st.session_state["cump_result"].to_final_df() if st.session_state["cump_result"] else pd.DataFrame(),
                    "Par Entreprise": build_summary_by_company(st.session_state["positions"]) if st.session_state["positions"] is not None else pd.DataFrame(),
                    "Par Pays": build_summary_by_country(st.session_state["positions"]) if st.session_state["positions"] is not None else pd.DataFrame(),
                    "P&L Résumé": compute_pnl_summary(st.session_state["fifo_result"]) if st.session_state["fifo_result"] else pd.DataFrame(),
                }
                export_bytes = export_to_excel(results)
                st.download_button(
                    label="📥 Télécharger le fichier",
                    data=export_bytes,
                    file_name="portfolio_analysis.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
                st.success("Fichier préparé pour téléchargement !")
            except Exception as e:
                st.error(f"Erreur lors de l'export : {e}")
        else:
            st.warning("Aucune analyse effectuée. Déposez un fichier et lancez l'analyse d'abord.")

with col_new:
    if st.button("⟳ Nouvelle analyse", use_container_width=True, key="new_analysis_btn"):
        st.session_state["df_raw"] = None
        st.session_state["df_clean"] = None
        st.session_state["column_mapping"] = None
        st.session_state["sheet_names"] = []
        st.session_state["header_row"] = 0
        st.session_state["detected_header_row"] = 0
        st.session_state["fifo_result"] = None
        st.session_state["cump_result"] = None
        st.session_state["positions"] = None
        st.session_state["analysis_done"] = False
        st.session_state["_uploaded_file_name"] = None
        st.rerun()

st.markdown("")
col1, col2, col3 = st.columns(3)
col1.info("Étape 1 : Déposez votre fichier Excel dans la barre latérale.")
col2.info("Étape 2 : Vérifiez le mapping des colonnes si nécessaire.")
col3.info("Étape 3 : Cliquez sur Analyser pour lancer les calculs.")

if not st.session_state["analysis_done"]:
    st.markdown("---")
    st.markdown("### Format attendu du fichier Excel")
    sample = pd.DataFrame({
        "Date": ["01/01/2024", "15/01/2024", "01/02/2024"],
        "Ticker": ["AAPL", "AAPL", "MSFT"],
        "Type": ["Achat", "Vente", "Achat"],
        "Quantite": [100, 50, 200],
        "Prix": [185.50, 192.30, 375.00],
        "Devise": ["USD", "USD", "USD"],
        "Pays": ["USA", "USA", "USA"],
        "Entreprise": ["Apple Inc.", "Apple Inc.", "Microsoft Corp."],
    })
    st.dataframe(sample, use_container_width=True, hide_index=True)

st.markdown("</div>", unsafe_allow_html=True)

if st.session_state["_uploaded_file_name"]:
    st.info("Le fichier est chargé, choisissez votre onglet et cliquez sur Analyser.")
else:
    st.info("Aucun fichier chargé. Déposez un fichier Excel pour commencer.")

components.html(
    """
    <div style='margin:16px 0;'>
      <button type='button' style='padding:10px 18px; border:none; border-radius:10px; background:#3b6ef5; color:white; font-size:14px; cursor:pointer;' onclick="(function(){ const c=window.parent.document.querySelector('[data-testid=\\"collapsedControl\\"]'); if(c){c.click(); } })()">
        Ouvrir la barre latérale
      </button>
      <span style='margin-left:12px; font-size:12px; color:#6b7599;'>Si la sidebar est masquée, cliquez ici.</span>
    </div>
    """,
    height=70,
)

if not st.session_state["analysis_done"]:
    if st.session_state["errors"]:
        for error in st.session_state["errors"]:
            st.markdown(f'<div class="error-box">🚫 <strong>Erreur :</strong> {error}</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    st.stop()

if st.session_state["warnings"]:
    st.warning("Il y a des avertissements. Vérifiez le détail dans le panneau de résultats.")

positions = st.session_state["positions"]
df_clean = st.session_state["df_clean"]
fifo_result = st.session_state["fifo_result"]
cump_result = st.session_state["cump_result"]

nb_transactions = len(df_clean)
nb_tickers = df_clean["Ticker"].nunique()
total_positions = len(positions) if positions is not None else 0
total_value = positions["Valeur Position"].sum() if positions is not None else 0.0
total_pnl = positions["P&L Réalisé Total"].sum() if positions is not None else 0.0

st.markdown(
    f"""
    <div class="kpi-grid">
      <div class="kpi kpi-a">
        <div class="kpi-top">
          <div class="kpi-label"># Transactions</div>
          <div class="kpi-icon" style="background:#eff3fe;color:#3b6ef5;">📄</div>
        </div>
        <div class="kpi-val">{nb_transactions}</div>
        <div class="kpi-foot">opérations importées</div>
      </div>
      <div class="kpi kpi-b">
        <div class="kpi-top">
          <div class="kpi-label">Tickers</div>
          <div class="kpi-icon" style="background:#eff3fe;color:#3b6ef5;">▣</div>
        </div>
        <div class="kpi-val blu">{nb_tickers}</div>
        <div class="kpi-foot">titres distincts</div>
      </div>
      <div class="kpi kpi-c">
        <div class="kpi-top">
          <div class="kpi-label">Positions ouvertes</div>
          <div class="kpi-icon" style="background:#eff3fe;color:#3b6ef5;">⚡</div>
        </div>
        <div class="kpi-val">{total_positions}</div>
        <div class="kpi-foot"><span class="tag tag-b">sur {nb_tickers} tickers</span></div>
      </div>
      <div class="kpi kpi-d">
        <div class="kpi-top">
          <div class="kpi-label">Valeur totale</div>
          <div class="kpi-icon" style="background:#edfaf4;color:#0f9956;">💰</div>
        </div>
        <div class="kpi-val sm">{_fmt_number(total_value, 2)}</div>
        <div class="kpi-foot">MAD · positions ouvertes</div>
      </div>
      <div class="kpi kpi-e">
        <div class="kpi-top">
          <div class="kpi-label">P&L Réalisé</div>
          <div class="kpi-icon" style="background:#edfaf4;color:#0f9956;">📈</div>
        </div>
        <div class="kpi-val sm grn">{'' if total_pnl < 0 else '+'}{_fmt_number(total_pnl, 2)}</div>
        <div class="kpi-foot"><span class="tag tag-g">▲ bénéfice réalisé</span></div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Visualizations
if positions is not None and not positions.empty:
    st.markdown("### Visualisations du portefeuille")
    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        # Pie chart by company
        company_value = positions.groupby("Entreprise")["Valeur Position"].sum().reset_index()
        company_value = company_value.sort_values("Valeur Position", ascending=False).head(10)  # Top 10
        fig_company = px.pie(
            company_value,
            values="Valeur Position",
            names="Entreprise",
            title="Répartition par Entreprise (Top 10)",
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        fig_company.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig_company, use_container_width=True)

    with col_chart2:
        # Pie chart by country
        country_value = positions.groupby("Pays")["Valeur Position"].sum().reset_index()
        fig_country = px.pie(
            country_value,
            values="Valeur Position",
            names="Pays",
            title="Répartition par Pays",
            color_discrete_sequence=px.colors.qualitative.Pastel
        )
        fig_country.update_traces(textposition='inside', textinfo='percent+label')
        st.plotly_chart(fig_country, use_container_width=True)

    # Bar chart for top positions
    st.markdown("#### Top 10 Positions par Valeur")
    top_positions = positions.nlargest(10, "Valeur Position")
    fig_bar = px.bar(
        top_positions,
        x="Ticker",
        y="Valeur Position",
        color="Entreprise",
        title="Top 10 Positions par Valeur",
        labels={"Valeur Position": "Valeur (MAD)"}
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    # P&L by company
    pnl_by_company = positions.groupby("Entreprise")["P&L Réalisé Total"].sum().reset_index()
    pnl_by_company = pnl_by_company[pnl_by_company["P&L Réalisé Total"] != 0].sort_values("P&L Réalisé Total", ascending=False)
    if not pnl_by_company.empty:
        fig_pnl = px.bar(
            pnl_by_company,
            x="Entreprise",
            y="P&L Réalisé Total",
            color="P&L Réalisé Total",
            color_continuous_scale=["red", "green"],
            title="P&L Réalisé par Entreprise",
            labels={"P&L Réalisé Total": "P&L (MAD)"}
        )
        st.plotly_chart(fig_pnl, use_container_width=True)

st.markdown('<a id="positions-actuelles"></a>', unsafe_allow_html=True)

st.markdown(
    """
    <div class="tabs-bar">
      <div class="tab active">Positions</div>
      <div class="tab">FIFO Détail</div>
      <div class="tab">Lots Restants</div>
      <div class="tab">CUMP</div>
      <div class="tab">Par Entreprise</div>
      <div class="tab">Par Pays</div>
      <div class="tab">P&L Résumé</div>
      <div class="tab">Transactions</div>
    </div>
    """,
    unsafe_allow_html=True,
)

tabs = st.tabs([
    "Positions",
    "FIFO Détail",
    "Lots Restants",
    "CUMP",
    "Par Entreprise",
    "Par Pays",
    "P&L Résumé",
    "Transactions",
])

with tabs[0]:
    st.markdown("### Positions actuelles")
    st.markdown("*Quantités restantes après FIFO · CUMP et valeur de la position*")
    if positions is None or positions.empty:
        st.info("Aucune position ouverte.")
    else:
        f1, f2, f3 = st.columns(3)
        pays_filter = f1.multiselect("Tous les pays", sorted(positions["Pays"].unique()), key="pos_pays")
        ent_filter = f2.multiselect("Toutes les entreprises", sorted(positions["Entreprise"].unique()), key="pos_ent")
        search = f3.text_input("Rechercher un ticker…", key="pos_search")

        filtered = positions.copy()
        if pays_filter:
            filtered = filtered[filtered["Pays"].isin(pays_filter)]
        if ent_filter:
            filtered = filtered[filtered["Entreprise"].isin(ent_filter)]
        if search:
            filtered = filtered[filtered["Ticker"].str.contains(search.upper(), na=False)]

        # Pagination
        rows_per_page = st.selectbox("Lignes par page", [10, 25, 50, 100], index=1, key="rows_per_page")
        total_rows = len(filtered)
        total_pages = (total_rows // rows_per_page) + 1
        page = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1, key="page")
        start_row = (page - 1) * rows_per_page
        end_row = start_row + rows_per_page
        paginated = filtered.iloc[start_row:end_row]

        st.markdown(f"**{total_rows} positions** · Page {page} sur {total_pages}")
        st.markdown('<div class="table-card">', unsafe_allow_html=True)
        _display_styled(paginated, height=500)
        st.markdown('</div>', unsafe_allow_html=True)

with tabs[1]:
    st.markdown("### Détail des matchings FIFO")
    matches_df = fifo_result.to_matches_df()
    if matches_df.empty:
        st.info("Aucun matching FIFO disponible.")
    else:
        filtered_matches = _apply_table_filters(matches_df, "fifo_matches")
        _display_styled(filtered_matches, height=500)
with tabs[2]:
    st.markdown("### Lots restants")
    remaining_df = fifo_result.to_remaining_df()
    if remaining_df.empty:
        st.info("Aucun lot restant.")
    else:
        filtered_remaining = _apply_table_filters(remaining_df, "remaining_lots")
        _display_styled(filtered_remaining, height=500)
with tabs[3]:
    st.markdown("### CUMP")
    cump_final_df = cump_result.to_final_df()
    if cump_final_df.empty:
        st.info("Aucune donnée CUMP.")
    else:
        filtered_cump = _apply_table_filters(cump_final_df, "cump_final")
        _display_styled(filtered_cump)
with tabs[4]:
    st.markdown("### Par Entreprise")
    by_company = build_summary_by_company(positions)
    if by_company.empty:
        st.info("Aucune donnée.")
    else:
        filtered_company = _apply_table_filters(by_company, "summary_company", include_ticker=False)
        st.dataframe(filtered_company, use_container_width=True, hide_index=True)

with tabs[5]:
    st.markdown("### Par Pays")
    by_country = build_summary_by_country(positions)
    if by_country.empty:
        st.info("Aucune donnée.")
    else:
        filtered_country = _apply_table_filters(by_country, "summary_country", include_ticker=False)
        st.dataframe(filtered_country, use_container_width=True, hide_index=True)

with tabs[6]:
    st.markdown("### P&L Résumé")
    pnl_df = compute_pnl_summary(fifo_result)
    if pnl_df.empty:
        st.info("Aucune donnée de P&L.")
    else:
        filtered_pnl = _apply_table_filters(pnl_df, "pnl_summary")
        st.dataframe(filtered_pnl, use_container_width=True, hide_index=True)

with tabs[7]:
    st.markdown("### Transactions")
    filtered_transactions = _apply_table_filters(df_clean, "transactions")
    st.dataframe(filtered_transactions, use_container_width=True, hide_index=True, height=500)

st.markdown("</div>", unsafe_allow_html=True)
