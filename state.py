"""
state.py — Définition du GraphState partagé entre tous les nœuds LangGraph 
ce qui permet un partage facile des données entre les différents noeuds. 

Chaque nœud lit les champs dont il a besoin et enrichit l'état avec ses résultats.
Le pipeline est linéaire.
"""

from typing import Any, TypedDict


class GraphState(TypedDict, total=False):
    # ── Entrée brute (JSON fournie par la route FastAPI avant d'invoquer le graph) ──
    raw_records: list[dict]

    # ── Nœud 1 : ingestion ──────────────────────────────────────────────────
    df: Any                          # pd.DataFrame principal (index = timestamp)
    stats: dict                      # {metric: {min, max, avg, p95}}
    service_status_distribution: dict  # {service: {online, degraded, offline}}
    analysis_period: dict            # {from: str, to: str}
    total_records: int

    # ── Nœud 2 : anomaly_detection ──────────────────────────────────────────
    anomalies_df: Any                # pd.DataFrame filtré sur les anomalies
    anomaly_count: int
    critical_count: int
    warning_count: int

    # ── Nœud 3 : context_generation ───────────────────────────────────────────
    incidents: list                  # liste de dicts d'incidents groupés
    patterns: dict                   # {most_affected_metrics, avg_duration, peak_hours, ...}

    # ── Nœud 4 : llm_recommendation ─────────────────────────────────────────
    recommendations: list            # liste de dicts de recommandations Claude
    generated_at: str                # ISO timestamp de génération du rapport
