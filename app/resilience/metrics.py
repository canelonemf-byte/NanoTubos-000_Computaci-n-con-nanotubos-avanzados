"""
Registro de métricas en formato texto Prometheus (0.0.4) para AGs-Core v3.6.1.
Autoría: Lázaro López Paz (El Prat de Llobregat, Barcelona, España) e Inteligencia Artificial.
Sin dependencias externas obligatorias; compatible con Prometheus y Alertmanager.
"""
from __future__ import annotations

import threading
from collections import defaultdict


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.llm_requests_total: dict[tuple[str, str], int] = defaultdict(int)
        self.llm_fallback_total: dict[tuple[str, str], int] = defaultdict(int)
        self.agent_tasks_total: dict[tuple[str, str], int] = defaultdict(int)
        self.llm_latency_sum: dict[str, float] = defaultdict(float)
        self.llm_latency_count: dict[str, int] = defaultdict(int)
        self.circuit_state_gauge: dict[str, int] = {}

    def inc_llm_request(self, provider: str, status: str) -> None:
        with self._lock:
            self.llm_requests_total[(provider, status)] += 1

    def inc_fallback(self, from_provider: str, to_provider: str) -> None:
        with self._lock:
            self.llm_fallback_total[(from_provider, to_provider)] += 1

    def inc_agent_task(self, group: str, status: str) -> None:
        with self._lock:
            self.agent_tasks_total[(group, status)] += 1

    def observe_latency(self, provider: str, duration_s: float) -> None:
        with self._lock:
            self.llm_latency_sum[provider] += max(duration_s, 0.0)
            self.llm_latency_count[provider] += 1

    def set_circuit_state(self, provider: str, state_code: int) -> None:
        with self._lock:
            self.circuit_state_gauge[provider] = state_code

    def render_prometheus(self) -> str:
        lines = [
            "# HELP ags_llm_requests_total Total de llamadas a proveedores LLM por estado",
            "# TYPE ags_llm_requests_total counter",
        ]
        with self._lock:
            for (prov, status), val in sorted(self.llm_requests_total.items()):
                lines.append(f'ags_llm_requests_total{{provider="{prov}",status="{status}"}} {val}')

            lines.extend([
                "# HELP ags_llm_fallback_total Total de transiciones de respaldo entre proveedores",
                "# TYPE ags_llm_fallback_total counter",
            ])
            for (src, dst), val in sorted(self.llm_fallback_total.items()):
                lines.append(f'ags_llm_fallback_total{{from="{src}",to="{dst}"}} {val}')

            lines.extend([
                "# HELP ags_circuit_breaker_state Estado del disyuntor (0=CLOSED, 1=HALF_OPEN, 2=OPEN)",
                "# TYPE ags_circuit_breaker_state gauge",
            ])
            for prov, code in sorted(self.circuit_state_gauge.items()):
                lines.append(f'ags_circuit_breaker_state{{provider="{prov}"}} {code}')

            lines.extend([
                "# HELP ags_agent_tasks_total Total de tareas ejecutadas por grupo de agentes",
                "# TYPE ags_agent_tasks_total counter",
            ])
            for (grp, status), val in sorted(self.agent_tasks_total.items()):
                lines.append(f'ags_agent_tasks_total{{group="{grp}",status="{status}"}} {val}')

            lines.extend([
                "# HELP ags_llm_request_duration_seconds_sum Suma de duraciones de peticiones LLM en segundos",
                "# TYPE ags_llm_request_duration_seconds_sum counter",
            ])
            for prov, val in sorted(self.llm_latency_sum.items()):
                lines.append(f'ags_llm_request_duration_seconds_sum{{provider="{prov}"}} {val:.6f}')

            lines.extend([
                "# HELP ags_llm_request_duration_seconds_count Conteo de duraciones de peticiones LLM",
                "# TYPE ags_llm_request_duration_seconds_count counter",
            ])
            for prov, val in sorted(self.llm_latency_count.items()):
                lines.append(f'ags_llm_request_duration_seconds_count{{provider="{prov}"}} {val}')

        return "\n".join(lines) + "\n"
