"""Módulo [MODELO] ALGMATH-04: Optimización híbrida con regularización logarítmica."""

from __future__ import annotations

import numpy as np


def hybrid_cost_with_log_reg(
    expectation_val: float,
    theta: np.ndarray,
    lambda_log: float = 0.01,
) -> float:
    """Función objetivo L(theta) = <H(theta)> + lambda_log * sum(log(1 + theta^2)) [MODELO]."""
    if lambda_log < 0:
        raise ValueError("lambda_log (adimensional) debe ser >= 0.")
    theta_arr = np.asarray(theta, dtype=float)
    reg_term = float(np.sum(np.log1p(theta_arr**2)))
    return float(expectation_val + lambda_log * reg_term)


def optimize_variational_step(
    theta: np.ndarray,
    couplings: np.ndarray,
    lr: float = 0.05,
    lambda_log: float = 0.01,
) -> np.ndarray:
    """Paso de descenso de gradiente analítico sobre el ansatz híbrido [MODELO]."""
    theta_arr = np.asarray(theta, dtype=float)
    couplings_arr = np.asarray(couplings, dtype=float)
    grad_h = -couplings_arr * np.sin(theta_arr)
    grad_reg = lambda_log * (2.0 * theta_arr) / (1.0 + theta_arr**2)
    return theta_arr - lr * (grad_h + grad_reg)
