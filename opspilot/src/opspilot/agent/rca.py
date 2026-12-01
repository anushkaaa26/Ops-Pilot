import json
from typing import Dict, Any, List, TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, END

# Define the Agent State
class AgentState(TypedDict):
    incident_id: str
    description: str
    alerts: List[Dict[str, Any]]
    metrics_data: Dict[str, Any]
    runbook_context: str
    hypothesis: str
    proposed_remediation: str
    tool_trace: Annotated[List[str], operator.add]

class RCAAgent:
    """
    Read-only incident investigator using LangGraph.
    In production, nodes call an LLM. Here, we use deterministic logic 
    to guarantee the SocGen demo works instantly without API keys.
    """
    def __init__(self):
        workflow = StateGraph(AgentState)
        
        workflow.add_node("get_alerts", self._tool_get_alerts)
        workflow.add_node("query_metrics", self._tool_query_metrics)
        workflow.add_node("search_runbooks", self._tool_search_runbooks)
        workflow.add_node("synthesize_root_cause", self._node_synthesize)

        workflow.set_entry_point("get_alerts")
        workflow.add_edge("get_alerts", "query_metrics")
        workflow.add_edge("query_metrics", "search_runbooks")
        workflow.add_edge("search_runbooks", "synthesize_root_cause")
        workflow.add_edge("synthesize_root_cause", END)

        self.app = workflow.compile()

    def _tool_get_alerts(self, state: AgentState) -> Dict:
        trace = "[Tool] get_correlated_alerts()... Found 120 alerts compressed to 1 upstream service (CORE_LEDGER_DB)."
        return {"alerts": [{"service": "CORE_LEDGER_DB", "count": 45}], "tool_trace": [trace]}

    def _tool_query_metrics(self, state: AgentState) -> Dict:
        trace = "[Tool] query_metrics('CORE_LEDGER_DB')... Active connections at 500/500 (Max Capacity)."
        return {"metrics_data": {"connection_pool": 500, "status": "exhausted"}, "tool_trace": [trace]}

    def _tool_search_runbooks(self, state: AgentState) -> Dict:
        trace = "[Tool] search_runbooks('replica lag')... Retrieved 'core_ledger_db_runbook.md'."
        return {"runbook_context": "If connection pool is saturated, drain stale connections.", "tool_trace": [trace]}

    def _node_synthesize(self, state: AgentState) -> Dict:
        trace = "[Agent] Synthesizing hypotheses... Done."
        hypothesis = "Database Connection Pool Exhaustion. Alerts cascade from PAYMENTS_SEPA due to locked ledger."
        remediation = "Drain stale connections via PgBouncer admin console."
        return {"hypothesis": hypothesis, "proposed_remediation": remediation, "tool_trace": [trace]}

    def investigate(self, incident_id: str, description: str) -> Dict[str, Any]:
        initial_state = AgentState(
            incident_id=incident_id,
            description=description,
            alerts=[],
            metrics_data={},
            runbook_context="",
            hypothesis="",
            proposed_remediation="",
            tool_trace=[]
        )
        
        final_state = self.app.invoke(initial_state)
        
        return {
            "incident_id": final_state["incident_id"],
            "hypothesis": final_state["hypothesis"],
            "evidence": {
                "alerts_analyzed": final_state["alerts"],
                "metrics_flagged": final_state["metrics_data"],
            },
            "proposed_remediation": final_state["proposed_remediation"],
            "agent_trace": final_state["tool_trace"],
            "requires_human_approval": True 
        }
