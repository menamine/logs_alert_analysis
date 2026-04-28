"""
graph.py — Définition des pipelines LangGraph.

Trois graphes sont exposés, chacun correspondant à un endpoint FastAPI :

  build_analysis_graph()  → POST /make_analysis
      ingestion

  build_incident_graph()  → POST /analyse_incident
      ingestion → anomaly_detection → context_generation

  build_report_graph()    → POST /generate_report
      ingestion → anomaly_detection → context_generation → llm_recommendation

Choix technique :
  - StateGraph LangGraph avec TypedDict : pipeline linéaire, pas de fanout,
    donc le reducer par défaut (remplacement) est suffisant.
  - Les trois builders compilent le graphe à l'import (une seule fois) et
    l'instance compilée est réutilisée à chaque requête FastAPI → pas de
    surcoût de compilation par requête.
"""

from langgraph.graph import END, StateGraph

from nodes.anomaly_detection import anomaly_detection_node
from nodes.context_generation import context_generation_node
from nodes.ingestion import ingestion_node
from nodes.llm_recommendation import llm_recommendation_node
from state import GraphState
from IPython.display import Image, display


def build_analysis_graph():
    """
    Pipeline minimal : ingestion uniquement.
    Utilisé par POST /make_analysis pour calculer les statistiques globales.
    """
    g = StateGraph(GraphState)
    g.add_node("ingestion", ingestion_node)
    g.set_entry_point("ingestion")
    g.add_edge("ingestion", END)
    graph = g.compile()
    # pour suavegarder une visualisation du graphe (optionnel)
    # with open("analysis_graph.png", "wb") as png:
    #     png.write(graph.get_graph().draw_mermaid_png())
    return graph


def build_incident_graph():
    """
    Pipeline intermédiaire : ingestion → détection → context_generation.
    Utilisé par POST /analyse_incident pour identifier et regrouper les incidents.
    """
    g = StateGraph(GraphState)
    g.add_node("ingestion",          ingestion_node)
    g.add_node("anomaly_detection",  anomaly_detection_node)
    g.add_node("context_generation", context_generation_node)

    g.set_entry_point("ingestion")
    g.add_edge("ingestion",          "anomaly_detection")
    g.add_edge("anomaly_detection",  "context_generation")
    g.add_edge("context_generation", END)
    graph = g.compile()
    # pour suavegarder une visualisation du graphe (optionnel)
    # with open("incident_graph.png", "wb") as png:
    #     png.write(graph.get_graph().draw_mermaid_png())
    return graph


def build_report_graph():
    """
    Pipeline complet : ingestion → détection → context_generation → recommandations LLM.
    Utilisé par POST /generate_report pour produire le rapport final.
    """
    g = StateGraph(GraphState)
    g.add_node("ingestion",          ingestion_node)
    g.add_node("anomaly_detection",  anomaly_detection_node)
    g.add_node("context_generation", context_generation_node)
    g.add_node("llm_recommendation", llm_recommendation_node)

    g.set_entry_point("ingestion")
    g.add_edge("ingestion",          "anomaly_detection")
    g.add_edge("anomaly_detection",  "context_generation")
    g.add_edge("context_generation", "llm_recommendation")
    g.add_edge("llm_recommendation", END)
    graph = g.compile()
    # pour suavegarder une visualisation du graphe (optionnel)
    # with open("report_graph.png", "wb") as png:
    #     png.write(graph.get_graph().draw_mermaid_png())
    return graph
