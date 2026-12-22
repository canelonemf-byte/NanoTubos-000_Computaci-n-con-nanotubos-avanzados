"""Módulo [MODELO] CHEMBIO-03: Modelos acoplados de reacción-difusión y transducción."""

from __future__ import annotations

import math


def logarithmic_transduction(c_a: float, c_ref: float = 1.0) -> float:
    """Señal normalizada en escala log10 (adimensional) [MODELO]."""
    if c_a < 0 or c_ref <= 0:
        raise ValueError("c_a >= 0 y c_ref > 0 requeridos en mol*m^-3.")
    return math.log10(1.0 + (c_a / c_ref))


def reaction_diffusion_step(
    c_center: float,
    c_neighbors_mean: float,
    diffusivity: float,
    dx: float,
    dt: float,
    reaction_rate: float = 0.0,
) -> float:
    """Paso explícito 1D de reacción-difusión con unidades SI consistentes [MODELO]."""
    if diffusivity < 0 or dx <= 0 or dt <= 0:
        raise ValueError("Parámetros físicos SI inválidos (D >= 0, dx > 0, dt > 0).")
    laplacian = (c_neighbors_mean - c_center) / (dx**2)
    return float(c_center + dt * (diffusivity * laplacian + reaction_rate))
