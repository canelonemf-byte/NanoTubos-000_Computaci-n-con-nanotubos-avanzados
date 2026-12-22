"""
Disyuntor (Circuit Breaker) por proveedor para AGs-Core v3.6.1.
Autoría: Lázaro López Paz (El Prat de Llobregat, Barcelona, España) e Inteligencia Artificial.
Implementación original bajo licencia MIT; sin código con derechos de autor de terceros.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from enum import IntEnum


class CircuitState(IntEnum):
    CLOSED = 0
    HALF_OPEN = 1
    OPEN = 2


@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 3
    recovery_timeout_s: float = 30.0
    half_open_max_calls: int = 1


class CircuitBreaker:
    def __init__(self, provider_name: str, config: CircuitBreakerConfig | None = None) -> None:
        self.provider_name = provider_name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at = 0.0
        self._half_open_calls = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            if (time.monotonic() - self._opened_at) >= self.config.recovery_timeout_s:
                return CircuitState.HALF_OPEN
        return self._state

    async def allow_request(self) -> bool:
        async with self._lock:
            current = self.state
            if current == CircuitState.CLOSED:
                return True
            if current == CircuitState.HALF_OPEN:
                if self._state == CircuitState.OPEN:
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
                if self._half_open_calls < self.config.half_open_max_calls:
                    self._half_open_calls += 1
                    return True
                return False
            return False

    async def record_success(self) -> None:
        async with self._lock:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._half_open_calls = 0

    async def record_failure(self) -> None:
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                self._opened_at = time.monotonic()
                self._half_open_calls = 0
                return
            self._failure_count += 1
            if self._failure_count >= self.config.failure_threshold:
                self._state = CircuitState.OPEN
                self._opened_at = time.monotonic()

    def snapshot(self) -> dict:
        return {
            "provider": self.provider_name,
            "state": self.state.name,
            "state_code": int(self.state),
            "failure_count": self._failure_count,
        }
