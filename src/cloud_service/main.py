import json
import logging
import os
import signal
import sys
import time
from pathlib import Path
import paho.mqtt.client as mqtt

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)

MQTT_BROKER = os.getenv("MQTT_BROKER_HOST", "mqtt-broker")
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", 1883))
MQTT_TOPIC = "edge/telemetry"
CLIENT_ID = "CloudServiceReceiver"

running = True


def signal_handler(signum, frame):
    global running
    logging.info("[CLOUD] Arrêt du service Cloud demandé...")
    running = False


def on_connect(client, userdata, flags, rc, properties=None):
    code = getattr(rc, "reason_code", rc)
    if code == 0:
        logging.info(
            f"[CLOUD] Connecté au Broker MQTT ({MQTT_BROKER}:{MQTT_PORT})"
        )
        client.subscribe(MQTT_TOPIC)
        logging.info(f"[CLOUD] Abonné au topic : {MQTT_TOPIC}")
    else:
        logging.error(f"[CLOUD] Échec de connexion MQTT (Code: {code})")


def on_disconnect(client, userdata, rc, properties=None):
    logging.warning("[CLOUD] Déconnecté du Broker MQTT. Tentative de reconnexion...")


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        logging.info(f"[CLOUD] Message reçu : {payload}")
    except Exception as e:
        logging.error(f"[CLOUD] Erreur décodage message : {e}")


def main():
    global running

    # Capture des signaux d'arrêt pour Docker
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Instanciation compatible Paho MQTT v2 / v1
    try:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT_ID
        )
    except AttributeError:
        client = mqtt.Client(client_id=CLIENT_ID)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    # Réduction du délai de reconnexion automatique entre 1s et 3s max
    client.reconnect_delay_set(min_delay=1, max_delay=3)

    logging.info(
        f"[CLOUD] Connexion au broker MQTT ({MQTT_BROKER}:{MQTT_PORT})..."
    )

    # Lancement du loop réseau en arrière-plan
    client.loop_start()

    while running:
        try:
            client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
            break
        except Exception as e:
            logging.warning(
                f"[CLOUD] Attente du Broker MQTT... ({e})"
            )
            time.sleep(2)

    # Boucle principale maintenant le service actif
    while running:
        time.sleep(1)

    # Nettoyage à l'arrêt
    client.loop_stop()
    client.disconnect()
    logging.info("[CLOUD] Service Cloud arrêté proprement.")


if __name__ == "__main__":
    main()