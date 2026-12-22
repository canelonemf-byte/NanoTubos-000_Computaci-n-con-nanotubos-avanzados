"""
FastAPI service for AGs-Core v3.6.1 with LLM fallback, circuit breakers, Prometheus & health-check.
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from app.resilience.agent_swarm import SwarmOrchestrator
from app.resilience.circuit_breaker import CircuitState
from app.resilience.llm_fallback import AllProvidersFailedError, LLMFallbackChain
from app.resilience.metrics import MetricsRegistry


class OrchestrateRequest(BaseModel):
    group_id: str = Field(default="specialized_swarm")
    prompt: str = Field(..., min_length=1, max_length=8000)
    context: dict = Field(default_factory=dict)


def create_app(chain: LLMFallbackChain | None = None, metrics: MetricsRegistry | None = None) -> FastAPI:
    reg = metrics or MetricsRegistry()
    llm_chain = chain or LLMFallbackChain(metrics=reg)
    orchestrator = SwarmOrchestrator(chain=llm_chain, metrics=reg)

    app = FastAPI(title="AGs-Core v3.6.1 Resilient API", version="3.6.1")
    app.state.metrics = reg
    app.state.chain = llm_chain
    app.state.orchestrator = orchestrator

    @app.get("/health")
    async def health() -> dict:
        cb_states = llm_chain.health_snapshot()
        all_open = all(v["state_code"] == int(CircuitState.OPEN) for v in cb_states.values())
        any_open = any(v["state_code"] == int(CircuitState.OPEN) for v in cb_states.values())
        status = "unhealthy" if all_open else ("degraded" if any_open else "ok")
        return {
            "status": status,
            "agents": orchestrator.agent_inventory(),
            "circuit_breakers": cb_states,
        }

    @app.get("/metrics")
    async def metrics_endpoint() -> Response:
        return Response(
            content=reg.render_prometheus(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.post("/v1/orchestrate")
    async def orchestrate(req: OrchestrateRequest) -> dict:
        try:
            return await orchestrator.dispatch(req.group_id, req.prompt, req.context)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except AllProvidersFailedError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return app


app = create_app()
