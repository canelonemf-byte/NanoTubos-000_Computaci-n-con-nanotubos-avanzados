"""
Unit tests for AGs-Core v3.6.1 FastAPI resilience layer (Circuit Breaker, Fallback, Metrics).
Compatible with both `unittest` and `pytest`.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.api_resilience import create_app
from app.resilience.circuit_breaker import CircuitBreakerConfig
from app.resilience.llm_fallback import LLMFallbackChain
from app.resilience.metrics import MetricsRegistry


class TestResiliencePipeline(unittest.TestCase):
    def test_health_and_agent_inventory(self) -> None:
        app = create_app()
        client = TestClient(app)
        resp = client.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["agents"]["version"], "3.6.1")
        self.assertEqual(body["agents"]["total_declared_agents"], 121)

    def test_fallback_chain_and_circuit_breaker_trip(self) -> None:
        metrics = MetricsRegistry()

        async def fail_openai(prompt: str, ctx: dict) -> str:
            raise RuntimeError("openai timeout")

        async def fail_anthropic(prompt: str, ctx: dict) -> str:
            raise RuntimeError("anthropic 503")

        async def ok_agsgpt_lora(prompt: str, ctx: dict) -> str:
            return f"AGsGPT_LORA_OK:{prompt}"

        chain = LLMFallbackChain(
            metrics=metrics,
            providers=[
                ("openai", fail_openai),
                ("anthropic", fail_anthropic),
                ("agsgpt_lora", ok_agsgpt_lora),
            ],
            cb_config=CircuitBreakerConfig(failure_threshold=2, recovery_timeout_s=60.0),
        )
        app = create_app(chain=chain, metrics=metrics)
        client = TestClient(app)

        # Call 1 & 2: both OpenAI and Anthropic fail -> fallback to agsgpt_lora
        for _ in range(2):
            r = client.post("/v1/orchestrate", json={"group_id": "project_agents", "prompt": "MEI-RIT check"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["provider_used"], "agsgpt_lora")

        # After 2 failures, openai and anthropic circuit breakers must be OPEN (state_code == 2)
        health = client.get("/health").json()
        self.assertEqual(health["status"], "degraded")
        self.assertEqual(health["circuit_breakers"]["openai"]["state"], "OPEN")
        self.assertEqual(health["circuit_breakers"]["anthropic"]["state"], "OPEN")
        self.assertEqual(health["circuit_breakers"]["agsgpt_lora"]["state"], "CLOSED")

        # Call 3: circuit_open skips openai/anthropic without calling them
        r3 = client.post("/v1/orchestrate", json={"group_id": "specialized_swarm", "prompt": "VQE check"})
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.json()["fallback_events"][0]["error"], "circuit_open")

        # Verify Prometheus metrics endpoint
        m = client.get("/metrics")
        self.assertEqual(m.status_code, 200)
        self.assertIn('ags_circuit_breaker_state{provider="openai"} 2', m.text)
        self.assertIn('ags_llm_requests_total{provider="agsgpt_lora",status="success"} 3', m.text)


if __name__ == "__main__":
    unittest.main()
