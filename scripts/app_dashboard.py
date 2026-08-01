import sys
from pathlib import Path
import sqlite3
import pandas as pd
import streamlit as st

try:
    from streamlit_autorefresh import st_autorefresh
    HAS_AUTOREFRESH = True
except ImportError:
    HAS_AUTOREFRESH = False

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from src.edge_node.storage import LocalStorage

st.set_page_config(
    page_title="Tableau de Bord de Supervision - Edge Node",
    page_icon="📡",
    layout="wide"
)

if HAS_AUTOREFRESH:
    st_autorefresh(interval=2000, limit=None, key="fsm_autorefresh")

st.title("📡 Tableau de Bord de Supervision - Edge Node")

db = LocalStorage()

def get_db_connection():
    conn = sqlite3.connect("edge_buffer.db", timeout=30.0)
    conn.execute("PRAGMA busy_timeout = 30000;")
    return conn

def get_real_pending_count():
    try:
        return db.count_pending()
    except Exception:
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) FROM buffer_data WHERE synced = 0")
                res = cursor.fetchone()
                return res[0] if res else 0
        except Exception:
            return 0

def get_all_buffer_data():
    try:
        with get_db_connection() as conn:
            df = pd.read_sql("SELECT * FROM buffer_data ORDER BY id DESC LIMIT 50", conn)
            
            if "value" in df.columns:
                df["temperature"] = df["value"]
            elif "payload" in df.columns:
                import json
                def parse_payload(p):
                    try:
                        d = json.loads(p) if isinstance(p, str) else p
                        return float(d.get("temperature", d)) if isinstance(d, dict) else float(d)
                    except Exception:
                        return None
                df["temperature"] = df["payload"].apply(parse_payload)
            
            return df
    except Exception:
        return pd.DataFrame()

def get_latest_fsm_state():
    try:
        pending = get_real_pending_count()
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT synced FROM buffer_data ORDER BY id DESC LIMIT 1")
            res = cursor.fetchone()
            
            if res is not None:
                is_online = (res[0] == 1)
                
                if is_online and pending == 0:
                    return "ONLINE"
                elif is_online and pending > 0:
                    return "RESYNC"
                elif not is_online and pending < 50:
                    return "DEGRADED"
                else:
                    return "HORS LIGNE"
    except Exception:
        pass
    
    return "HORS LIGNE"


col1, col2, col3 = st.columns(3)

etat_fsm = get_latest_fsm_state()

with col1:
    if etat_fsm in ["OK", "NOMINAL", "CONNECTED", "EN LIGNE", "ONLINE"]:
        st.success(f"🟢 État FSM : {etat_fsm}")
    elif etat_fsm in ["DEGRADED", "WARNING"]:
        st.warning(f"🟡 État FSM : {etat_fsm}")
    elif etat_fsm in ["HORS LIGNE", "OFFLINE", "DISCONNECTED", "CRITICAL"]:
        st.error(f"🔴 État FSM : {etat_fsm}")
    elif etat_fsm in ["RECOVERING", "RESYNC", "SYNCING"]:
        st.info(f"🔵 État FSM : {etat_fsm}")
    else:
        st.error(f"🔴 État FSM : {etat_fsm}")

df_measures = get_all_buffer_data()
temp_val = "N/A"

if not df_measures.empty and "temperature" in df_measures.columns:
    latest_temp = df_measures.iloc[0]["temperature"]
    if pd.notnull(latest_temp):
        temp_val = f"{float(latest_temp):.2f} °C"

with col2:
    st.metric("Dernière Valeur Capteur", temp_val)

nb_attente = get_real_pending_count()

with col3:
    st.metric("Messages en Attente (Cloud)", nb_attente)

st.markdown("---")

st.subheader("📈 Évolution des Mesures de Température")

if not df_measures.empty and "temperature" in df_measures.columns:
    df_chart = df_measures.iloc[::-1].copy()
    df_chart = df_chart.dropna(subset=["temperature"])
    
    if not df_chart.empty:
        df_chart.set_index("timestamp", inplace=True)
        st.line_chart(df_chart[["temperature"]])
    else:
        st.info("Aucune valeur valide de température à afficher.")
else:
    st.info("Aucune donnée historisée dans la base SQLite locale.")

st.markdown("---")

st.subheader("📋 Historique du Tampon ( `buffer_data` )")

if not df_measures.empty:
    cols_to_display = [c for c in ["id", "timestamp", "sensor_id", "value", "status", "synced"] if c in df_measures.columns]
    
    if cols_to_display:
        st.dataframe(df_measures[cols_to_display], use_container_width=True)
    else:
        st.dataframe(df_measures, use_container_width=True)
else:
    st.info("Aucune donnée disponible dans la table buffer_data.")