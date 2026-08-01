import pandas as pd
import matplotlib.pyplot as plt
import os

LOG_EDGE = "logs/edge_events.csv"
LOG_CLOUD = "logs/cloud_received_data.csv"
OUTPUT_DIR = "logs/graphs"

os.makedirs(OUTPUT_DIR, exist_ok=True)

def analyser_performances():
    print("=== ANALYSE DES PERFORMANCES DU BANC D'ESSAI ===")
    
    # 1. Chargement des données
    if not os.path.exists(LOG_EDGE) or not os.path.exists(LOG_CLOUD):
        print("Erreur : Fichiers de logs introuvables dans le dossier logs/")
        return

    df_edge = pd.read_csv(LOG_EDGE)
    df_cloud = pd.read_csv(LOG_CLOUD)

    # 2. Calcul des métriques globales
    total_généré = len(df_edge[df_edge['event_type'].isin(['DATA_PUBLISHED_DIRECT', 'DATA_STORED_LOCAL'])])
    total_reçu_cloud = len(df_cloud)
    total_stocké_local = len(df_edge[df_edge['event_type'] == 'DATA_STORED_LOCAL'])

    # Calcul du Taux de Perte
    perte = max(0, total_généré - total_reçu_cloud)
    taux_perte = (perte / total_généré * 100) if total_généré > 0 else 0.0

    print(f"\n--- Métriques Globales ---")
    print(f"Messages générés au total : {total_généré}")
    print(f"Messages reçus au Cloud  : {total_reçu_cloud}")
    print(f"Messages mis en tampon  : {total_stocké_local}")
    print(f"Taux de perte calculé    : {taux_perte:.2f} %")

    # 3. Génération du graphique de l'état du tampon (Buffer SQLite)
    plt.figure(figsize=(10, 5))
    plt.plot(df_edge.index, df_edge['pending_buffer_count'], color='tab:red', linewidth=2, label='Messages en attente (SQLite)')
    plt.title("Évolution de la mémoire tampon locale (Mode Hors-ligne & Resync)")
    plt.xlabel("Événements successifs")
    plt.ylabel("Nombre de messages stockés")
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.legend()
    
    graph_path = os.path.join(OUTPUT_DIR, "evolution_buffer.png")
    plt.savefig(graph_path, dpi=300)
    print(f"\n[SUCCÈS] Graphique généré : {graph_path}")

if __name__ == "__main__":
    analyser_performances()