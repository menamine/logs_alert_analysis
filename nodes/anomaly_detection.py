"""
nodes/anomaly_detection.py — Nœud 2 : Détection d'anomalies.

Responsabilités :
  - Appliquer des seuils (warning / critical) sur chaque métrique numérique
  - Détecter les services dégradés ou hors ligne
  - Identifier les co-occurrences d'anomalies (ex. CPU critique + latence élevée)
  - Produire un DataFrame filtré avec une colonne « severity » et « affected_metrics »

Choix techniques :
  - Masques booléens pandas : opération vectorisée O(n), instantanée sur 10 000 lignes
  - Score de sévérité entier (0=normal, 1=warning, 2=critical) puis mapping string
    → permet de combiner plusieurs conditions sans boucle Python
"""

import pandas as pd

from state import GraphState

# ── Seuils par métrique numérique ────────────────────────────────────────────

THRESHOLDS: dict[str, dict[str, float]] = {
    "cpu_usage":           {"warning": 75,   "critical": 90},
    "memory_usage":        {"warning": 75,   "critical": 85},
    "latency_ms":          {"warning": 200,  "critical": 300},
    "disk_usage":          {"warning": 80,   "critical": 87},
    "error_rate":          {"warning": 0.04, "critical": 0.10},
    "temperature_celsius": {"warning": 75,   "critical": 82},
    "io_wait":             {"warning": 8,    "critical": 12},
}

# ── Services avec des variables catégoriale ──────────────────────────────────
SERVICE_FIELDS: list[str] = ["database", "api_gateway", "cache"]


# ── Nœud LangGraph ───────────────────────────────────────────────────────────

def anomaly_detection_node(state: GraphState) -> GraphState:
    """
    Détecte les enregistrements anormaux dans le DataFrame principal.
    Met à jour le GraphState avec : anomalies_df, anomaly_count,
    critical_count, warning_count.
    """
    # récupération de la DF avec les champs validés
    df = state["df"].copy()
    # 1. Score de sévérité vectorisé ─────────────────────────────────────────
    #    0 = normal | 1 = warning | 2 = critical
    severity_score = pd.Series(0, index=df.index, dtype=int)
    for metric, thresholds in THRESHOLDS.items():
        # ignorer les métriques qui n'ont pas de seuil
        if metric not in df.columns:
            continue
        # Warning : score passe à au moins 1 en détectant les métriques avec seuils warning
        severity_score = severity_score.where(
            df[metric] <= thresholds["warning"],
            1,
        )
        # Critical : score passe à 2 (écrase le warning)
        severity_score = severity_score.where(
            df[metric] <= thresholds["critical"],
            2,
        )

    # Services dégradés / hors ligne
    for svc in SERVICE_FIELDS:
        if svc not in df.columns:
            continue
        severity_score = severity_score.where(
            df[svc] != "degraded",
            severity_score.clip(lower=1),
        )
        severity_score = severity_score.where(df[svc] != "offline", 2)

    # 2. Colonne severity textuelle
    df["severity"] = severity_score.map({0: "normal", 1: "warning", 2: "critical"})

    # 3. Filtrage : ne garder que les enregistrements anormaux
    anomalies_df = df[severity_score > 0].copy()

    # 4. Métriques concernées par enregistrement (apply acceptable ici :
    #    appliquée uniquement sur le sous-ensemble d'anomalies)
    def _get_affected(row: pd.Series) -> list[str]:
        affected: list[str] = []
        for metric, thresholds in THRESHOLDS.items():
            if metric in row.index and row[metric] > thresholds["warning"]:
                affected.append(metric)
        for svc in SERVICE_FIELDS:
            if svc in row.index and row[svc] != "online":
                affected.append(svc)
        return affected

    if not anomalies_df.empty:
        anomalies_df["affected_metrics"] = anomalies_df.apply(_get_affected, axis=1)
    else:
        anomalies_df["affected_metrics"] = pd.Series(dtype=object)

    critical_count = int((anomalies_df["severity"] == "critical").sum())
    warning_count  = int((anomalies_df["severity"] == "warning").sum())

    return {
        **state,
        "df":            df,
        "anomalies_df":  anomalies_df,
        "anomaly_count": len(anomalies_df),
        "critical_count": critical_count,
        "warning_count":  warning_count,
    }
