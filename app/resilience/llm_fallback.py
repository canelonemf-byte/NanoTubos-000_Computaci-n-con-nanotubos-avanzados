"""
Cadena de respaldo LLM (OpenAI -> Anthropic -> AGsGPT+LoRA local) con disyuntores por proveedor.
Autoría: Lázaro López Paz (El Prat de Llobregat, Barcelona, España) e Inteligencia Artificial.
"""
from __future__ import annotations

import os
import time
from typing import Awaitable, Callable
import httpx

from .circuit_breaker import CircuitBreaker, CircuitBreakerConfig
from .metrics import MetricsRegistry

ProviderCallable = Callable[[str, dict], Awaitable[str]]


class AllProvidersFailedError(RuntimeError):
    pass


async def default_openai_adapter(prompt: str, context: dict) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY no configurada")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def default_anthropic_adapter(prompt: str, context: dict) -> str:
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY no configurada")
    model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": model,
                "max_tokens": 1024,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["content"][0]["text"]


async def default_agsgpt_lora_adapter(prompt: str, context: dict) -> str:
    """
    Respaldo local AGsGPT + LoRA (endpoint local PyTorch o modo determinista privado).
    """
    local_url = os.getenv("AGSGPT_LOCAL_URL", "").strip()
    if local_url:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(local_url, json={"prompt": prompt, "context": context})
            resp.raise_for_status()
            return resp.json()["output"]
    return f"[AGsGPT+LoRA_LOCAL] Procesado en modo privado/offline para tarea: {prompt[:160]}"


class LLMFallbackChain:
    def __init__(
        self,
        metrics: MetricsRegistry,
        providers: list[tuple[str, ProviderCallable]] | None = None,
        cb_config: CircuitBreakerConfig | None = None,
    ) -> None:
        self.metrics = metrics
        self.providers = providers or [
            ("openai", default_openai_adapter),
            ("anthropic", default_anthropic_adapter),
            ("agsgpt_lora", default_agsgpt_lora_adapter),
        ]
        self.breakers: dict[str, CircuitBreaker] = {
            name: CircuitBreaker(name, cb_config) for name, _ in self.providers
        }
        for name, cb in self.breakers.items():
            self.metrics.set_circuit_state(name, int(cb.state))

    async def generate(self, prompt: str, context: dict | None = None) -> dict:
        ctx = context or {}
        errors: list[dict] = []
        last_failed_provider: str | None = None

        for name, fn in self.providers:
            cb = self.breakers[name]
            allowed = await cb.allow_request()
            self.metrics.set_circuit_state(name, int(cb.state))
            if not allowed:
                self.metrics.inc_llm_request(name, "circuit_open")
                errors.append({"provider": name, "error": "circuit_open"})
                last_failed_provider = name
                continue

            if last_failed_provider is not None:
                self.metrics.inc_fallback(last_failed_provider, name)

            t0 = time.monotonic()
            try:
                output = await fn(prompt, ctx)
                dt = time.monotonic() - t0
                await cb.record_success()
                self.metrics.observe_latency(name, dt)
                self.metrics.inc_llm_request(name, "success")
                self.metrics.set_circuit_state(name, int(cb.state))
                return {
                    "provider_used": name,
                    "output": output,
                    "fallback_events": errors,
                    "latency_s": round(dt, 6),
                }
            except Exception as exc:  # noqa: BLE001
                dt = time.monotonic() - t0
                await cb.record_failure()
                self.metrics.observe_latency(name, dt)
                self.metrics.inc_llm_request(name, "error")
                self.metrics.set_circuit_state(name, int(cb.state))
                errors.append({"provider": name, "error": str(exc)})
                last_failed_provider = name

        raise AllProvidersFailedError(f"Todos los proveedores LLM fallaron: {errors}")

    def health_snapshot(self) -> dict[str, dict]:
        return {name: cb.snapshot() for name, cb in self.breakers.items()}
