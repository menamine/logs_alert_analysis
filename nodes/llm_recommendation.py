"""
nodes/llm_recommendation.py — Nœud 4 : Génération de recommandations via LangChain + OpenAI.

Choix techniques :
  - langchain-openai : ChatOpenAI + with_structured_output() → aucun parsing manuel,
    validation Pydantic directe, et changement de provider en une simple ligne
  - RecommendationList (Pydantic) : schéma partagé avec api/schemas.py,
    LangChain l'injecte automatiquement comme tool schema côté OpenAI
  - Contexte limité aux 5 pires incidents pour maîtriser les tokens envoyés
"""

import json
import os
from datetime import datetime, timezone

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from state import GraphState

# Métriques clés envoyées au LLM (éviter le bruit)
KEY_METRICS = [
    "cpu_usage", "memory_usage", "latency_ms",
    "disk_usage", "error_rate", "temperature_celsius",
]


# ── Schéma de sortie structurée (Pydantic) ───────────────────────────────────

class Recommendation(BaseModel):
    category:         str
    severity:         str   # "critical" | "warning" | "info"
    action:           str
    details:          str
    estimated_impact: str


class RecommendationList(BaseModel):
    recommendations: list[Recommendation]


# ── Nœud LangGraph ───────────────────────────────────────────────────────────

def llm_recommendation_node(state: GraphState) -> GraphState:
    """
    Appelle gpt-4o via LangChain pour générer des recommandations structurées.
    with_structured_output() gère le function calling et la validation Pydantic.
    """
    llm = ChatOpenAI(
        model="gpt-4o",
        api_key=os.getenv("OPENAI_API_KEY"),
        max_tokens=2048,
    )
    structured_llm = llm.with_structured_output(RecommendationList)

    # 1. Contexte compact ────────────────────────────────────────────────────
    context = {
        "analysis_period": state["analysis_period"],
        "total_records":   state["total_records"],
        "anomaly_summary": {
            "total":    state["anomaly_count"],
            "critical": state["critical_count"],
            "warning":  state["warning_count"],
        },
        "key_stats": {
            k: v for k, v in state["stats"].items() if k in KEY_METRICS
        },
        "service_status_distribution": state["service_status_distribution"],
        "patterns": state["patterns"],
        # 5 pires incidents (critical en premier selon la sévérité 
        # et la durée de l'incident) pour économiser les tokens
        "worst_incidents": sorted(
            state["incidents"],
            key=lambda x: (x["overall_severity"] != "critical", -x["duration_minutes"]),
        )[:5],
    }

    prompt = f"""Tu es un expert en infrastructure système et DevOps travaillant pour une PME française.

Voici les données d'analyse d'infrastructure collectées sur la période {context['analysis_period']['from']} → {context['analysis_period']['to']} :

```json
{json.dumps(context, indent=2, ensure_ascii=False, default=str)}
```

Génère entre 4 et 8 recommandations concrètes et priorisées pour le CTO (Jean).

**Critères** :
- Ordonne par priorité décroissante (critical d'abord)
- Base-toi sur les chiffres observés
- Actions actionnables immédiatement ou à court terme
- Quantifie l'impact attendu quand c'est possible
- Répond en français, style clair et concis, sans jargon inutile
"""

    # 2. Appel LangChain — structured output garanti par Pydantic ────────────
    result: RecommendationList = structured_llm.invoke(prompt)
    return {
        **state,
        "recommendations": [r.model_dump() for r in result.recommendations],
        "generated_at":    datetime.now(timezone.utc).isoformat(),
    }
