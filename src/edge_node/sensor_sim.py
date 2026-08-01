import time
import random
from datetime import datetime

class SensorSimulator:
    def __init__(self, sensor_id="EDGE_SENSOR_01", base_temp=22.0, noise_level=0.5):
        """
        Simulateur de capteur IoT produisant des séries temporelles régulières.
        """
        self.sensor_id = sensor_id
        self.base_temp = base_temp
        self.noise_level = noise_level

    def read_data(self) -> dict:
        """
        Génère une mesure de température avec une légère fluctuation stochastique.
        """
        # Génération d'une valeur avec bruit gaussien
        fluctuation = random.gauss(0, self.noise_level)
        current_value = round(self.base_temp + fluctuation, 2)
        
        # Statut normal ou alerte locale simple
        status = "CRITICAL" if current_value > 25.0 else "OK"

        return {
            "timestamp": datetime.now().isoformat(),
            "sensor_id": self.sensor_id,
            "value": current_value,
            "status": status
        }

if __name__ == "__main__":
    # Test autonome du module
    sim = SensorSimulator()
    print("Test du générateur de données...")
    for _ in range(5):
        print(sim.read_data())
        time.sleep(1)