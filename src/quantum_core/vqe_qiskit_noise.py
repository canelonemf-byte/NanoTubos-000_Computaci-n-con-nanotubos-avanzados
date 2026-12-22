"""Módulo [MODELO] WP2: Simulación de ruido cuántico realista (T1/T2 y 300 mK) sobre LiH en Qiskit."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from qiskit.quantum_info import DensityMatrix, Operator, Statevector, SuperOp  # type: ignore[import-untyped]
from scipy.optimize import minimize  # type: ignore[import-untyped]

from src.quantum_core.vqe_qiskit_lih import (
    _ansatz_lih,
    build_qubit_hamiltonian_from_integrals,
)


def _amplitude_phase_thermal_superop(
    p_relax: float, p_dephase: float, excited_pop: float
) -> SuperOp:
    """Canal cuántico de relajación térmica + desfasaje puro de 1 qubit."""
    p_01 = p_relax * excited_pop
    p_10 = p_relax * (1.0 - excited_pop)

    k0 = np.array([[np.sqrt(max(0.0, 1.0 - p_01)), 0.0], [0.0, np.sqrt(max(0.0, 1.0 - p_10))]])
    k1 = np.array([[0.0, np.sqrt(max(0.0, p_10))], [0.0, 0.0]])
    k2 = np.array([[0.0, 0.0], [np.sqrt(max(0.0, p_01)), 0.0]])
    k_phase = np.array([[np.sqrt(max(0.0, 1.0 - p_dephase)), 0.0], [0.0, np.sqrt(max(0.0, 1.0 - p_dephase))]])
    k_z = np.array([[np.sqrt(max(0.0, p_dephase)), 0.0], [0.0, -np.sqrt(max(0.0, p_dephase))]])

    dm_ops = [Operator(k) for k in (k0, k1, k2)]
    sup_therm = sum(SuperOp(op) for op in dm_ops)
    sup_phase = SuperOp(Operator(k_phase)) + SuperOp(Operator(k_z))
    return sup_phase.compose(sup_therm)


def _thermal_excited_population(temp_k: float, freq_ghz: float = 4.0) -> float:
    """Población térmica excitada de Boltzmann P1 para un qubit de frecuencia freq_ghz."""
    h = 6.62607015e-34
    kb = 1.380649e-23
    return float(1.0 / (1.0 + np.exp((h * freq_ghz * 1e9) / (kb * temp_k))))


def simulate_lih_noisy_regimes(
    integrals_path: Path = Path("data/lih_active_space.json"),
) -> dict[str, Any]:
    """Evalúa el estado óptimo VQE de LiH bajo ruido realista a 15 mK (200 ns) vs 300 mK."""
    data = json.loads(integrals_path.read_text(encoding="utf-8"))
    hamiltonian = build_qubit_hamiltonian_from_integrals(data)
    n_qubits = int(data["n_qubits"])
    e_exact = float(data["e_casci_hartree"])

    # 1. Obtener parámetros óptimos sin ruido
    def ideal_cost(theta: np.ndarray) -> float:
        sv = Statevector.from_instruction(_ansatz_lih(theta, n_qubits=n_qubits))
        return float(np.real(sv.expectation_value(hamiltonian)))

    opt = minimize(ideal_cost, np.zeros(3), method="SLSQP", options={"maxiter": 120, "ftol": 1e-9})
    qc_opt = _ansatz_lih(opt.x, n_qubits=n_qubits)

    # Profundidad efectiva: ~10 pasos de puerta de ~20 ns = 200 ns totales de circuito
    t_circuit_ns = 200.0
    t2_gatemon_ns = 200.0  # Hito gatemon sobre hBN (Riechert et al. 2025)
    p_dephase_15mk = 1.0 - float(np.exp(-t_circuit_ns / t2_gatemon_ns))

    results: dict[str, Any] = {
        "e_casci_hartree": e_exact,
        "e_ideal_vqe_hartree": float(opt.fun),
        "regimes": {},
    }

    for label, temp_k, p_relax, p_dephase in [
        ("15mK_hBN_gatemon_200ns", 0.015, 0.05, p_dephase_15mk),
        ("300mK_F4_thermal_limit", 0.300, 0.35, min(0.95, p_dephase_15mk * 1.5)),
    ]:
        p1 = _thermal_excited_population(temp_k, freq_ghz=4.0)
        dm = DensityMatrix.from_instruction(qc_opt)
        noise_1q = _amplitude_phase_thermal_superop(p_relax, p_dephase, p1)
        for q in range(n_qubits):
            dm = dm.evolve(noise_1q, qargs=[q])
        e_noisy = float(np.real(dm.expectation_value(hamiltonian)))
        results["regimes"][label] = {
            "temp_mk": temp_k * 1000.0,
            "p1_thermal": p1,
            "energy_hartree": e_noisy,
            "error_vs_casci_ha": abs(e_noisy - e_exact),
        }

    return results


if __name__ == "__main__":
    res = simulate_lih_noisy_regimes()
    print(f"[Ideal]  E={res['e_ideal_vqe_hartree']:.6f} Ha (ref={res['e_casci_hartree']:.6f} Ha)")
    for name, r in res["regimes"].items():
        print(
            f"[{name}] P1={r['p1_thermal']*100:.4f}% | "
            f"E={r['energy_hartree']:.6f} Ha | error={r['error_vs_casci_ha']:.4f} Ha"
        )
