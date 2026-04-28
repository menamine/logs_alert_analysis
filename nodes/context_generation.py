"""
nodes/context_generation.py — Nœud 3 : Analyse de patterns & regroupement en incidents.

Responsabilités :
  - Regrouper les enregistrements anormaux en incidents (choix : gap > 2h = nouvel incident)
  - Calculer durée, sévérité globale, métriques les plus touchées par incident
  - Identifier les patterns temporels récurrents (heures et jours de pointe)
  - Préparer un résumé structuré consommable par le LLM (nœud 4)

Choix techniques :
  - pd.Series.diff() + cumsum() : regroupement vectorisé des anomalies consécutives
    sans boucle Python → O(n) sur le nombre d'anomalies
  - groupby("incident_id") : agrégations pandas natives (any, min, max, size)
  - collections.Counter : comptage des métriques les plus fréquentes
"""

from collections import Counter

import pandas as pd

from state import GraphState

SERVICE_FIELDS: list[str] = ["database", "api_gateway", "cache"]
DAY_NAMES: list[str] = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]

# Seuil de temps à configurer entre deux anomalies pour considérer un nouvel incident
GAP_THRESHOLD = pd.Timedelta("2h")


# ── Nœud LangGraph ───────────────────────────────────────────────────────────

def context_generation_node(state: GraphState) -> GraphState:
    """
    Regroupe les anomalies en incidents et identifie les patterns temporels.
    Met à jour le GraphState avec : incidents, patterns.
    """
    anomalies_df: pd.DataFrame = state["anomalies_df"]

    _empty_patterns = {
        "most_affected_metrics":       [],
        "avg_incident_duration_minutes": 0.0,
        "peak_hours":                  [],
        "peak_days":                   [],
        "total_incidents":             0,
    }

    if anomalies_df.empty:
        return {**state, "incidents": [], "patterns": _empty_patterns}

    # 1. Réinitialiser l'index pour travailler avec timestamp en colonne
    adf = anomalies_df.reset_index().sort_values("timestamp").copy()

    # 2. Regroupement vectorisé en incidents ─────────────────────────────────
    #    Un nouvel incident commence quand le gap avec l'entrée précédente > 2h
    time_gaps = adf["timestamp"].diff().fillna(pd.Timedelta(0))
    adf["incident_id"] = (time_gaps > GAP_THRESHOLD).cumsum()

    # 3. Construction de la liste d'incidents ────────────────────────────────
    incidents: list[dict] = []

    for inc_id, group in adf.groupby("incident_id"):
        start = group["timestamp"].min()
        end   = group["timestamp"].max()
        duration_min = (end - start).total_seconds() / 60

        overall_severity = (
            "critical" if (group["severity"] == "critical").any() else "warning"
        )

        # Métriques les plus touchées dans cet incident
        all_metrics: list[str] = []
        for metrics_list in group["affected_metrics"]:
            if isinstance(metrics_list, list):
                all_metrics.extend(metrics_list)
        
        # Services dégradés / hors ligne
        services_degraded: set[str] = set()
        for svc in SERVICE_FIELDS:
            if svc in group.columns and group[svc].isin(["degraded", "offline"]).any():
                services_degraded.add(svc)

        # Événements individuels avec détail par enregistrement
        events = []
        for _, row in group.iterrows():
            # Métriques en anomalie pour cet enregistrement précis
            evt_metrics = row["affected_metrics"] if isinstance(row["affected_metrics"], list) else []
            # Services dégradés/offline pour cet enregistrement précis
            evt_services = [
                svc for svc in SERVICE_FIELDS
                if svc in row.index and row[svc] != "online"
            ]
            events.append({
                "timestamp":         row["timestamp"].isoformat(),
                "severity":          row["severity"],
                "affected_metrics":  evt_metrics,
                "services_degraded": evt_services,
            })

        incidents.append({
            "id":                int(inc_id) + 1,
            "start":             start.isoformat(),
            "end":               end.isoformat(),
            "duration_minutes":  round(duration_min, 1),
            "overall_severity":          overall_severity,
            "affected_metrics":  list(set(all_metrics) - set(services_degraded)), # garder que les métriques 
            "services_degraded": list(services_degraded),
            "anomaly_count":     int(len(group)),
            "anomaly_events":    events,
        })

    # 4. Patterns globaux pour le context à passer au LLM ───────────────────────────
    all_metrics_global: list[str] = []
    for inc in incidents:
        all_metrics_global.extend(inc["affected_metrics"])
    most_affected = list(Counter(all_metrics_global).items())#[(m, f) for m, f in Counter(all_metrics_global)]
    most_affected.sort(key=lambda x: x[1], reverse=True)
    avg_duration = (
        sum(inc["duration_minutes"] for inc in incidents) / len(incidents)
    )

    # Heures et jours de pointe (groupby vectorisé)
    adf["hour"]      = adf["timestamp"].dt.hour
    adf["dayofweek"] = adf["timestamp"].dt.dayofweek

    hourly_counts = adf.groupby("hour").size().sort_values(ascending=False)
    peak_hours    = [int(h) for h in hourly_counts.head(3).index.tolist()]

    daily_counts = adf.groupby("dayofweek").size().sort_values(ascending=False)
    peak_days    = [DAY_NAMES[d] for d in daily_counts.head(2).index.tolist()]

    patterns: dict = {
        "most_affected_metrics":         most_affected,
        "avg_incident_duration_minutes": round(avg_duration, 1),
        "peak_hours":                    peak_hours,
        "peak_days":                     peak_days,
        "total_incidents":               len(incidents),
    }
    
    return {**state, "incidents": incidents, "patterns": patterns}
