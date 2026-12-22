"""Módulo [MODELO] QMETA-02: Hamiltonianos parametrizados y respuesta de metamaterial."""

from __future__ import annotations

import numpy as np


def expectation_hamiltonian(theta: np.ndarray, couplings: np.ndarray) -> float:
    """Calcula <H(theta)> en modelo variacional simbólico [MODELO]."""
    theta_arr = np.asarray(theta, dtype=float)
    couplings_arr = np.asarray(couplings, dtype=float)
    if theta_arr.shape != couplings_arr.shape:
        raise ValueError("theta y couplings deben tener la misma dimensión.")
    return float(np.sum(couplings_arr * np.cos(theta_arr)))


def squeezing_variance_ratio(squeezing_db: float) -> float:
    """Convierte compresión en dB a razón de varianza respecto al vacío [MODELO]."""
    if squeezing_db < 0:
        raise ValueError("squeezing_db debe ser >= 0.")
    return float(10.0 ** (-squeezing_db / 10.0))


def complex_permittivity(
    omega: float,
    eps_inf: float = 1.0,
    omega_p: float = 1.0,
    gamma: float = 0.05,
) -> complex:
    """Modelo de Drude-Lorentz para permitividad compleja relativa (adimensional) [MODELO]."""
    if omega <= 0:
        raise ValueError("La frecuencia angular omega (rad/s) debe ser positiva.")
    return complex(eps_inf - (omega_p**2) / (omega**2 + 1j * gamma * omega))
