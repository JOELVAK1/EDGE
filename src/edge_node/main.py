import json
import logging
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
import paho.mqtt.client as mqtt

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from src.edge_node.sensor_sim import SensorSimulator
from src.edge_node.storage import LocalStorage

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)

MQTT_BROKER = os.getenv("MQTT_BROKER_HOST", os.getenv("MQTT_BROKER", "localhost"))
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", os.getenv("MQTT_PORT", 1883)))
MQTT_TOPIC = "edge/telemetry"
CLIENT_ID = "EdgeNodeService"
DB_FILE = "edge_buffer.db"


class EdgeNodeApp:

    def __init__(self):
        self.sensor = SensorSimulator()
        self.storage = LocalStorage()
        self.is_connected = False

        self._enable_wal()

        # Support universel Paho MQTT v1 et v2
        try:
            self.client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT_ID
            )
        except AttributeError:
            self.client = mqtt.Client(client_id=CLIENT_ID)

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect

        # Forcer des re-tentatives rapides (1s à 3s max)
        self.client.reconnect_delay_set(min_delay=1, max_delay=3)

    def _get_db(self):
        conn = sqlite3.connect(DB_FILE, timeout=60.0)
        conn.execute("PRAGMA busy_timeout = 60000;")
        return conn

    def _enable_wal(self):
        try:
            with self._get_db() as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.commit()
            print("[EDGE] Mode WAL activé avec succès.", flush=True)
        except Exception as e:
            print(f"[EDGE] Erreur activation WAL : {e}", flush=True)

    # Utilisation de *args pour accepter n'importe quel nombre d'arguments envoyés par Paho
    def on_connect(self, client, userdata, flags, rc, *args):
        code = getattr(rc, "reason_code", rc)
        if code == 0:
            self.is_connected = True
            print(
                f"[EDGE] Connecté au Broker MQTT ({MQTT_BROKER}:{MQTT_PORT}).",
                flush=True,
            )
            self._log_event("OK")
        else:
            self.is_connected = False
            print(f"[EDGE] Échec de connexion MQTT (Code: {code})", flush=True)
            self._log_event("HORS LIGNE")

    def on_disconnect(self, client, userdata, *args):
        self.is_connected = False
        print("[EDGE] Déconnecté du Broker MQTT.", flush=True)
        self._log_event("HORS LIGNE")

    def _log_event(self, event_type):
        try:
            with self._get_db() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "CREATE TABLE IF NOT EXISTS edge_events ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, "
                    "event_type TEXT)"
                )
                cursor.execute(
                    "INSERT INTO edge_events (event_type) VALUES (?)",
                    (event_type,),
                )
                conn.commit()
        except Exception as e:
            print(f"[EDGE] Erreur enregistrement événement : {e}", flush=True)

    def connect_mqtt(self):
        try:
            print(f"[EDGE] Connexion à {MQTT_BROKER}:{MQTT_PORT}...", flush=True)
            self.client.connect_async(MQTT_BROKER, MQTT_PORT, keepalive=60)
            self.client.loop_start()
        except Exception as e:
            self.is_connected = False
            print(f"[EDGE] Broker non joignable : {e}", flush=True)
            self._log_event("HORS LIGNE")

    def get_sensor_temperature(self):
        if hasattr(self.sensor, "read_temperature"):
            return self.sensor.read_temperature()
        elif hasattr(self.sensor, "get_data"):
            data = self.sensor.get_data()
            return (
                data.get("temperature", 20.0)
                if isinstance(data, dict)
                else float(data)
            )
        elif hasattr(self.sensor, "generate_data"):
            data = self.sensor.generate_data()
            return (
                data.get("temperature", 20.0)
                if isinstance(data, dict)
                else float(data)
            )
        else:
            import random

            return round(20.0 + random.uniform(-2.0, 3.0), 2)

    def resync_buffer(self):
        if not self.is_connected:
            return

        try:
            with self._get_db() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id, timestamp, sensor_id, value, status FROM buffer_data WHERE synced = 0 ORDER BY id ASC LIMIT 50"
                )
                pending_messages = cursor.fetchall()

            if pending_messages:
                print(
                    f"[EDGE] Resynchronisation de {len(pending_messages)} messages...",
                    flush=True,
                )

                synced_ids = []
                for msg in pending_messages:
                    if not self.is_connected:
                        break

                    msg_id, timestamp, sensor_id, value, status = msg
                    payload_str = json.dumps(
                        {
                            "sensor_id": sensor_id,
                            "temperature": value,
                            "timestamp": timestamp,
                            "status": status,
                        }
                    )

                    res = self.client.publish(MQTT_TOPIC, payload_str)
                    if res.rc == mqtt.MQTT_ERR_SUCCESS:
                        synced_ids.append(msg_id)
                    else:
                        self.is_connected = False
                        break
                    time.sleep(0.02)

                if synced_ids:
                    with self._get_db() as conn:
                        cursor = conn.cursor()
                        cursor.executemany(
                            "UPDATE buffer_data SET synced = 1 WHERE id = ?",
                            [(i,) for i in synced_ids],
                        )
                        conn.commit()

        except Exception as e:
            print(f"[EDGE] Erreur resynchronisation : {e}", flush=True)

    def run(self):
        print("=== DÉMARRAGE DU NŒUD EDGE ===", flush=True)
        self.connect_mqtt()

        while True:
            try:
                temperature = round(float(self.get_sensor_temperature()), 2)
                now_str = datetime.now().isoformat()
                sensor_id = "EDGE_SENSOR_01"
                status_str = "OK"

                # Essai de publication en direct
                sent_successfully = False
                if self.is_connected:
                    try:
                        res = self.client.publish(
                            MQTT_TOPIC,
                            json.dumps(
                                {
                                    "sensor_id": sensor_id,
                                    "temperature": temperature,
                                    "timestamp": now_str,
                                    "status": status_str,
                                }
                            ),
                        )
                        if res.rc == mqtt.MQTT_ERR_SUCCESS:
                            sent_successfully = True
                        else:
                            self.is_connected = False
                    except Exception:
                        self.is_connected = False

                synced_flag = 1 if sent_successfully else 0

                # Sauvegarde en BDD (synced = 1 si envoyé, 0 si hors ligne)
                with self._get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "CREATE TABLE IF NOT EXISTS buffer_data ("
                        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "timestamp TEXT, "
                        "sensor_id TEXT, "
                        "value REAL, "
                        "status TEXT, "
                        "synced INTEGER DEFAULT 0)"
                    )
                    cursor.execute(
                        "INSERT INTO buffer_data (timestamp, sensor_id, value, status, synced) VALUES (?, ?, ?, ?, ?)",
                        (now_str, sensor_id, temperature, status_str, synced_flag),
                    )
                    conn.commit()

                if sent_successfully:
                    print(
                        f"[EDGE] Mode ONLINE - Donnée transmise : {temperature:.2f} °C",
                        flush=True,
                    )
                    # Dépilage du buffer
                    self.resync_buffer()
                else:
                    print(
                        f"[EDGE] Mode OFFLINE - Enregistré en local : {temperature:.2f} °C",
                        flush=True,
                    )

            except Exception as e:
                print(f"[EDGE] Erreur boucle principale : {e}", flush=True)

            time.sleep(2)


if __name__ == "__main__":
    app = EdgeNodeApp()
    app.run()