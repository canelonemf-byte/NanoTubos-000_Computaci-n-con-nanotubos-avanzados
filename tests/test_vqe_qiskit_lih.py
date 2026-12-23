"""Prueba de integración VQE en Qiskit sobre integrales reales de LiH."""

from __future__ import annotations

from pathlib import Path

from src.quantum_core.vqe_qiskit_lih import run_lih_vqe_qiskit


def test_lih_vqe_qiskit_converges_to_casci_exact():
    integrals = Path("data/lih_active_space.json")
    assert integrals.exists(), "Falta data/lih_active_space.json generado por PySCF"
    res = run_lih_vqe_qiskit(integrals)
    assert res["n_qubits"] == 4
    assert res["abs_error_hartree"] < 2e-3
