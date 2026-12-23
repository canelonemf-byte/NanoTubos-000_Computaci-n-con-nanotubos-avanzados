"""Módulo [MODELO] WP2: VQE en Qiskit conectado a integrales ab initio reales de LiH."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from qiskit import QuantumCircuit  # type: ignore[import-untyped]
from qiskit.quantum_info import SparsePauliOp, Statevector  # type: ignore[import-untyped]
from scipy.optimize import minimize  # type: ignore[import-untyped]


def _fermionic_creation_op(orbital_idx: int, n_qubits: int) -> SparsePauliOp:
    """Construye a_p^dagger en mapeo de Jordan-Wigner sobre n_qubits."""
    z_indices = list(range(orbital_idx))
    pauli_x = ("Z" * orbital_idx) + "X"
    pauli_y = ("Z" * orbital_idx) + "Y"
    return SparsePauliOp.from_sparse_list(
        [
            (pauli_x, z_indices + [orbital_idx], 0.5),
            (pauli_y, z_indices + [orbital_idx], -0.5j),
        ],
        num_qubits=n_qubits,
    )


def build_qubit_hamiltonian_from_integrals(data: dict[str, Any]) -> SparsePauliOp:
    """Mapea h1 y eri de PySCF (notación química) a un SparsePauliOp de Qiskit [MODELO]."""
    n_mo = int(data["n_active_orbitals"])
    n_qubits = 2 * n_mo
    e_core = float(data["e_core_hartree"])
    h1 = np.asarray(data["h1_hartree"], dtype=float)
    eri = np.asarray(data["eri_hartree"], dtype=float)

    cre = [_fermionic_creation_op(q, n_qubits) for q in range(n_qubits)]
    ann = [op.adjoint() for op in cre]

    hamiltonian = SparsePauliOp.from_sparse_list([("", [], e_core)], num_qubits=n_qubits)

    for p in range(n_mo):
        for q in range(n_mo):
            val = float(h1[p, q])
            if abs(val) < 1e-12:
                continue
            for spin in (0, 1):
                P = 2 * p + spin
                Q = 2 * q + spin
                hamiltonian = hamiltonian + val * (cre[P] @ ann[Q])

    for p in range(n_mo):
        for q in range(n_mo):
            for r in range(n_mo):
                for s in range(n_mo):
                    g = float(eri[p, q, r, s])
                    if abs(g) < 1e-12:
                        continue
                    for s1 in (0, 1):
                        for s2 in (0, 1):
                            P = 2 * p + s1
                            Q = 2 * q + s1
                            R = 2 * r + s2
                            S = 2 * s + s2
                            if P == R or S == Q:
                                continue
                            term = 0.5 * g * (cre[P] @ cre[R] @ ann[S] @ ann[Q])
                            hamiltonian = hamiltonian + term

    return hamiltonian.simplify()


def _givens_rotation(qc: QuantumCircuit, q_a: int, q_b: int, phi: float) -> None:
    """Rotación de Givens conservadora de partículas entre q_a y q_b."""
    qc.cx(q_b, q_a)
    qc.cry(2.0 * phi, q_a, q_b)
    qc.cx(q_b, q_a)


def _ansatz_lih(params: np.ndarray, n_qubits: int = 4) -> QuantumCircuit:
    """Ansatz conservador de número de electrones (N=2, Sz=0) desde Hartree-Fock |0011>."""
    qc = QuantumCircuit(n_qubits)
    qc.x(0)
    qc.x(1)

    # Excitación doble emparejada |0011> <-> |1100>
    qc.cx(0, 1)
    qc.cx(2, 3)
    qc.cry(2.0 * float(params[0]), 0, 2)
    qc.cx(2, 0)
    qc.cx(2, 3)
    qc.cx(0, 1)

    # Excitaciones simples conservadoras de espín
    _givens_rotation(qc, 0, 2, float(params[1]))
    _givens_rotation(qc, 1, 3, float(params[2]))
    return qc


def run_lih_vqe_qiskit(
    integrals_path: Path = Path("data/lih_active_space.json"),
    maxiter: int = 120,
) -> dict[str, Any]:
    """Ejecuta VQE en Qiskit sobre integrales reales de LiH y compara contra CASCI exacto."""
    data = json.loads(integrals_path.read_text(encoding="utf-8"))
    hamiltonian = build_qubit_hamiltonian_from_integrals(data)
    n_qubits = int(data["n_qubits"])
    e_exact = float(data["e_casci_hartree"])

    def cost(theta: np.ndarray) -> float:
        qc = _ansatz_lih(theta, n_qubits=n_qubits)
        sv = Statevector.from_instruction(qc)
        return float(np.real(sv.expectation_value(hamiltonian)))

    x0 = np.zeros(3, dtype=float)
    res = minimize(cost, x0, method="SLSQP", options={"maxiter": maxiter, "ftol": 1e-9})
    e_vqe = float(res.fun)
    error_ha = abs(e_vqe - e_exact)

    return {
        "system": data["system"],
        "basis": data["basis"],
        "n_qubits": n_qubits,
        "e_casci_hartree": e_exact,
        "e_vqe_hartree": e_vqe,
        "abs_error_hartree": error_ha,
        "converged": bool(res.success),
        "evidence_level": "E3_ab_initio_vqe_qiskit",
    }


if __name__ == "__main__":
    out = run_lih_vqe_qiskit()
    print(
        f"[LiH VQE Qiskit] E_CASCI={out['e_casci_hartree']:.6f} Ha | "
        f"E_VQE={out['e_vqe_hartree']:.6f} Ha | error={out['abs_error_hartree']:.6e} Ha"
    )
