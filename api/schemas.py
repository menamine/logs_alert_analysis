"""
api/schemas.py — Modèles Pydantic des réponses des trois endpoints FastAPI : 
/make_analysis (ingestion), /analyse_incident et /generate_report (recommandation)

Ces modèles sont utilisés par FastAPI pour :
  - Valider la structure du dict retourné par le graphe LangGraph
  - Générer la documentation OpenAPI automatiquement (Swagger UI)
  - Sérialiser la réponse JSON avec les bons types

Hiérarchie des modèles :
  AnalysisResponse   → POST /make_analysis
  IncidentResponse   → POST /analyse_incident
  ReportResponse     → POST /generate_report
"""

from pydantic import BaseModel


# ── Sous-modèles partagés ────────────────────────────────────────────────────

class MetricStats(BaseModel):
    """Statistiques descriptives pour une métrique numérique."""
    min: float
    max: float
    avg: float
    p95: float


class ServiceStatusDistribution(BaseModel):
    """Comptage des statuts pour un service donné."""
    online:   int
    degraded: int
    offline:  int


class AnomalyEvent(BaseModel):
    """Un enregistrement anormal individuel au sein d'un incident."""
    timestamp:         str
    severity:          str
    affected_metrics:  list[str]
    services_degraded: list[str]


class Incident(BaseModel):
    """Groupe d'anomalies consécutives formant un incident."""
    id:                int
    start:             str
    end:               str
    duration_minutes:  float
    overall_severity:          str
    affected_metrics:  list[str]
    services_degraded: list[str]
    anomaly_count:     int
    anomaly_events:    list[AnomalyEvent]


class IncidentPatterns(BaseModel):
    """Patterns temporels et métriques récurrentes identifiés sur l'ensemble des incidents."""
    most_affected_metrics:         list[tuple[str, int]] # métric, fréquence
    avg_incident_duration_minutes: float
    peak_hours:                    list[int]
    peak_days:                     list[str]
    total_incidents:               int


class Recommendation(BaseModel):
    """Recommandation concrète générée par le LLM."""
    category:         str
    severity:         str   # "critical" | "warning" | "info"
    action:           str
    details:          str
    estimated_impact: str


# ── Réponses des endpoints ────────────────────────────────────────────────────

class AnalysisResponse(BaseModel):
    """Réponse de POST /make_analysis — statistiques globales."""
    analysis_period:             dict
    total_records:               int
    stats:                       dict[str, MetricStats]
    service_status_distribution: dict[str, ServiceStatusDistribution]


class ReportSummary(BaseModel):
    """Résumé exécutif inclus dans le rapport complet."""
    analysis_period:      dict
    total_records:        int
    anomaly_count:        int
    critical_count:       int
    warning_count:        int
    most_affected_metrics: list[tuple[str, int]] # métric, fréquence


class IncidentResponse(BaseModel):
    """Réponse de POST /analyse_incident — incidents et patterns."""
    total_anomalies: int
    critical_count:  int
    warning_count:   int
    incidents:       list[Incident]
    patterns:        IncidentPatterns


class ReportResponse(BaseModel):
    """Réponse de POST /generate_report — rapport complet avec recommandations LLM."""
    generated_at:    str
    summary:         ReportSummary
    incidents:       list[Incident]
    recommendations: list[Recommendation]
