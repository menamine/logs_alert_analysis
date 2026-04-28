"""
nodes/ingestion.py — Nœud 1 : Ingestion & Analyse statistique globale.

Responsabilités :
  - Charger les enregistrements JSON bruts dans un DataFrame pandas
  - Valider la structure de chaque enregistrement via Pydantic
  - Calculer les statistiques globales (min / max / avg / p95) par métrique
  - Calculer la distribution des statuts de services
  - Exposer la période couverte et le nombre total d'enregistrements

Choix techniques :
  - pandas : vectorisé, describe() + quantile() bien plus rapides qu'une
    boucle Python sur ~10 000 enregistrementssur le fichier JSON
  - Pydantic : validation stricte du format d'entrée avant tout traitement
"""

import pandas as pd
from pydantic import BaseModel, ValidationError

from state import GraphState

# ── List des métriques numériques à analyser ─────────────────────────────────────────

NUMERIC_METRICS: list[str] = [
    "cpu_usage",
    "memory_usage",
    "latency_ms",
    "disk_usage",
    "network_in_kbps",
    "network_out_kbps",
    "io_wait",
    "thread_count",
    "active_connections",
    "error_rate",
    "uptime_seconds",
    "temperature_celsius",
    "power_consumption_watts",
]

# ── List des services à analyser (variables catégoriales) ───────────────────
SERVICE_FIELDS: list[str] = ["database", "api_gateway", "cache"]


# ── Modèle Pydantic de validation d'un enregistrement ───────────────────────

class ServiceStatus(BaseModel):
    database: str
    api_gateway: str
    cache: str


class MetricRecord(BaseModel):
    timestamp: str
    cpu_usage: float
    memory_usage: float
    latency_ms: float
    disk_usage: float
    network_in_kbps: float
    network_out_kbps: float
    io_wait: float
    thread_count: int
    active_connections: int
    error_rate: float
    uptime_seconds: int
    temperature_celsius: float
    power_consumption_watts: float
    service_status: ServiceStatus


# ── Nœud LangGraph ───────────────────────────────────────────────────────────

def ingestion_node(state: GraphState) -> GraphState:
    """
    Charge, valide et analyse statistiquement les enregistrements bruts.
    Met à jour le GraphState avec : df, stats, service_status_distribution,
    analysis_period, total_records.
    """

    # mettre à jours les différents champs de state
    raw_records: list[dict] = state["raw_records"]

    # 1. Validation Pydantic (lève ValueError si un champ est manquant/invalide)
    validated: list[dict] = []
    errors: list[str] = []
    for i, record in enumerate(raw_records):
        try:
            MetricRecord(**record)
            validated.append(record)
        except ValidationError as e:
            errors.append(f"Record #{i}: {e.error_count()} erreur(s)")

    if errors:
        # On logue les erreurs mais on continue avec les enregistrements valides
        print(f"[ingestion] {len(errors)} enregistrement(s) invalide(s) ignoré(s).")

    if not validated:
        # tous les éléments ne sont pas valides
        raise ValueError("Aucun enregistrement valide trouvé dans le fichier JSON.")

    # 2. Construction du DataFrame principal
    df = pd.DataFrame(validated)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.set_index("timestamp").sort_index()

    # Aplatir service_status en colonnes séparées (database, api_gateway, cache)
    service_df = df["service_status"].apply(pd.Series)
    df = pd.concat([df.drop(columns=["service_status"]), service_df], axis=1)

    # 3. Statistiques globales par métrique numérique (vectorisé)
    numeric_df = df[[m for m in NUMERIC_METRICS if m in df.columns]]
    stats: dict = {}
    for col in numeric_df.columns:
        stats[col] = {
            "min": round(float(numeric_df[col].min()), 2),
            "max": round(float(numeric_df[col].max()), 2),
            "avg": round(float(numeric_df[col].mean()), 2),
            "p95": round(float(numeric_df[col].quantile(0.95)), 2),
        }

    # 4. Distribution des statuts de services (value_counts vectorisé)
    service_status_distribution: dict = {}
    for svc in SERVICE_FIELDS:
        if svc in df.columns:
            counts = df[svc].value_counts().to_dict()
            service_status_distribution[svc] = {
                "online":   int(counts.get("online", 0)),
                "degraded": int(counts.get("degraded", 0)),
                "offline":  int(counts.get("offline", 0)),
            }

    # 5. Période couverte
    analysis_period = {
        "from": df.index.min().isoformat(),
        "to":   df.index.max().isoformat(),
    }

    return {
        **state,
        "df":                        df,
        "stats":                     stats,
        "service_status_distribution": service_status_distribution,
        "analysis_period":           analysis_period,
        "total_records":             len(df),
    }
