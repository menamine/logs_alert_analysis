# Infrastructure Analysis API

API FastAPI + pipeline LangGraph pour l'analyse de métriques d'infrastructure système. Détecte les anomalies, regroupe les incidents et génère des recommandations via GPT-4o.

## Prérequis

- Python 3.11+
- Une clé API OpenAI

## Installation

```bash
pip install -r requirements.txt
```

Configurer les variables d'environnement dans `.env` :

```env
OPENAI_API_KEY=sk-...
```

## Lancement

```bash
python main.py
```

Serveur disponible sur `http://localhost:8000`  
Documentation interactive (Swagger UI) : `http://localhost:8000/docs`

## Endpoints

Tous les endpoints acceptent un fichier JSON en `multipart/form-data` (champ `file`).

### `POST /make_analysis`
Statistiques globales sur les métriques (min / max / moyenne / p95) et distribution des statuts de services.

### `POST /analyse_incident`
Détecte les anomalies, les regroupe en incidents horodatés et identifie les patterns temporels (heures et jours de pointe).

### `POST /generate_report`
Pipeline complet : statistiques + incidents + recommandations générées par GPT-4o via LangChain.  
Appel LLM inclus — temps de réponse ~5–15 s.

## Format d'entrée

Tableau JSON d'enregistrements à intervalles réguliers (ex. toutes les 30 min) :

```json
[
  {
    "timestamp": "2023-10-01T12:00:00Z",
    "cpu_usage": 85,
    "memory_usage": 70,
    "latency_ms": 250,
    "disk_usage": 65,
    "network_in_kbps": 1200,
    "network_out_kbps": 900,
    "io_wait": 5,
    "thread_count": 150,
    "active_connections": 45,
    "error_rate": 0.02,
    "uptime_seconds": 360000,
    "temperature_celsius": 65,
    "power_consumption_watts": 250,
    "service_status": {
      "database": "online",
      "api_gateway": "degraded",
      "cache": "online"
    }
  }
]
```

## Format de sortie

### `POST /make_analysis`

```json
{
  "analysis_period": { "from": "2023-10-01T12:00:00+00:00", "to": "2023-10-08T12:00:00+00:00" },
  "total_records": 336,
  "stats": {
    "cpu_usage":    { "min": 12.0, "max": 99.0, "avg": 61.3, "p95": 93.0 },
    "memory_usage": { "min": 20.0, "max": 95.0, "avg": 58.1, "p95": 88.0 },
    "latency_ms":   { "min": 45.0, "max": 420.0, "avg": 190.0, "p95": 340.0 }
  },
  "service_status_distribution": {
    "database":    { "online": 300, "degraded": 20, "offline": 16 },
    "api_gateway": { "online": 290, "degraded": 30, "offline": 16 },
    "cache":       { "online": 310, "degraded": 15, "offline": 11 }
  }
}
```

### `POST /analyse_incident`

```json
{
  "total_anomalies": 87,
  "critical_count": 34,
  "warning_count": 53,
  "incidents": [
    {
      "id": 1,
      "start": "2023-10-01T12:00:00+00:00",
      "end": "2023-10-01T14:00:00+00:00",
      "duration_minutes": 120.0,
      "overall_severity": "critical",
      "affected_metrics": ["cpu_usage", "latency_ms", "temperature_celsius"],
      "services_degraded": ["api_gateway"],
      "anomaly_count": 4,
      "anomaly_events": [
        {
          "timestamp": "2023-10-01T12:00:00+00:00",
          "severity": "critical",
          "affected_metrics": ["cpu_usage", "latency_ms"],
          "services_degraded": ["api_gateway"]
        }
      ]
    }
  ],
  "patterns": {
    "most_affected_metrics": [["cpu_usage", 12], ["latency_ms", 9]],
    "avg_incident_duration_minutes": 90.0,
    "peak_hours": [14, 20, 2],
    "peak_days": ["Lundi", "Mercredi"],
    "total_incidents": 12
  }
}
```

### `POST /generate_report`

```json
{
  "generated_at": "2026-04-28T10:00:00+00:00",
  "summary": {
    "analysis_period": { "from": "...", "to": "..." },
    "total_records": 336,
    "anomaly_count": 87,
    "critical_count": 34,
    "warning_count": 53,
    "most_affected_metrics": ["cpu_usage", "latency_ms"]
  },
  "incidents": [ "... (même format que /analyse_incident)" ],
  "recommendations": [
    {
      "category": "CPU / Load Balancing",
      "severity": "critical",
      "action": "Mettre en place un auto-scaling horizontal",
      "details": "Les pics CPU > 90 % surviennent de façon récurrente sur les créneaux 14h et 20h...",
      "estimated_impact": "Réduction des latences de ~40 %"
    }
  ]
}
```

## Architecture

```
HTTP POST (fichier JSON)
       │
       ▼
  FastAPI route
       │
       ▼
  LangGraph pipeline
  ┌────────────────────────────────────────────────┐
  │  ingestion → anomaly_detection → context_      │
  │              generation → llm_recommendation   │
  └────────────────────────────────────────────────┘
       │
       ▼
  Réponse JSON
```

| Nœud | Rôle |
|---|---|
| `ingestion` | Chargement pandas, validation Pydantic, stats globales |
| `anomaly_detection` | Détection par seuils vectorisés, score de sévérité |
| `context_generation` | Regroupement en incidents, patterns temporels |
| `llm_recommendation` | Recommandations GPT-4o via LangChain structured output |

## Seuils d'anomalie

| Métrique | Warning | Critical |
|---|---|---|
| cpu_usage | > 75 % | > 90 % |
| memory_usage | > 75 % | > 85 % |
| latency_ms | > 200 ms | > 300 ms |
| disk_usage | > 80 % | > 87 % |
| error_rate | > 0.04 | > 0.10 |
| temperature_celsius | > 75 °C | > 82 °C |
| io_wait | > 8 | > 12 |
| service_status | degraded | offline |

> Pour modifier les seuils : `nodes/anomaly_detection.py` → dict `THRESHOLDS`

## Documentation technique

Consulter le document `Rapport technique.pdf`
