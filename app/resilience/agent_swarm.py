"""
Registry & orchestration routing for AGs-Core v3.6.1 (121 declared agents) + MEI-RIT v2.0.
"""
from __future__ import annotations

from dataclasses import dataclass
from .llm_fallback import LLMFallbackChain
from .metrics import MetricsRegistry


@dataclass(frozen=True)
class AgentGroupSpec:
    group_id: str
    declared_count: int
    role: str


AGSCORE_V361_GROUPS = [
    AgentGroupSpec("project_agents", 53, "53 agentes de proyecto (projects.json, incluye MEI-RIT)"),
    AgentGroupSpec("base_llm_agents", 31, "31 agentes base por LLM (vía LiteLLM / Fallback Chain)"),
    AgentGroupSpec("physics_tools", 6, "6 herramientas físicas deterministas tool_<proyecto>"),
    AgentGroupSpec("agsgpt_local", 1, "1 agente local AGsGPT PyTorch + adaptadores LoRA"),
    AgentGroupSpec("local_subagents", 7, "7 sub-agentes locales (app/agents/subagents.py)"),
    AgentGroupSpec("specialized_swarm", 23, "23 agentes adicionales: matriz_el_prat, gemini_reviewer, maestro_cuantico"),
]


class SwarmOrchestrator:
    def __init__(self, chain: LLMFallbackChain, metrics: MetricsRegistry) -> None:
        self.chain = chain
        self.metrics = metrics
        self.groups = {g.group_id: g for g in AGSCORE_V361_GROUPS}

    def agent_inventory(self) -> dict:
        total = sum(g.declared_count for g in self.groups.values())
        return {
            "version": "3.6.1",
            "total_declared_agents": total,
            "breakdown": {g.group_id: g.declared_count for g in self.groups.values()},
        }

    async def dispatch(self, group_id: str, task_prompt: str, context: dict | None = None) -> dict:
        if group_id not in self.groups:
            self.metrics.inc_agent_task(group_id, "invalid_group")
            raise ValueError(f"Unknown agent group: {group_id}")
        try:
            result = await self.chain.generate(task_prompt, context=context)
            self.metrics.inc_agent_task(group_id, "success")
            return {
                "group": group_id,
                "declared_agents_in_group": self.groups[group_id].declared_count,
                **result,
            }
        except Exception:
            self.metrics.inc_agent_task(group_id, "failed")
            raise
