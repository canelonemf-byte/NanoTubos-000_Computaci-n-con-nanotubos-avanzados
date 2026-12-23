# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Lazaro Lopez Paz (El Prat de Llobregat, Barcelona, Espana)

import numpy as np
from qiskit.circuit.library import efficient_su2

from canelone_core import (
    apply_gate,
    apply_readout_mitigation,
    build_readout_calibration_matrix,
    cam_vqe,
    create_empty_circuit,
    energy_with_real_zne,
    get_hamiltonian,
    run_automatic_readout_calibration,
    simple_zne_extrapolation,
)


def test_circuit_and_hamiltonian():
    qc = create_empty_circuit(2, 2)
    apply_gate(qc, "H", [0])
    apply_gate(qc, "CNOT", [0, 1])
    apply_gate(qc, "MEASURE", [0])
    assert qc.num_qubits == 2
    assert qc.num_clbits == 2

    h = get_hamiltonian(2, "ising")
    assert len(h) > 0


def test_zne_and_readout():
    ext_lin = simple_zne_extrapolation([0.8, 1.0, 1.2], [1.0, 3.0, 5.0], method="linear")
    ext_rich = simple_zne_extrapolation([0.8, 1.0, 1.2], [1.0, 3.0, 5.0], method="richardson")
    assert np.isfinite(ext_lin)
    assert np.isfinite(ext_rich)
    assert simple_zne_extrapolation([], []) == 0.0
    assert np.isclose(simple_zne_extrapolation([-0.42], [1.0]), -0.42)

    mit = apply_readout_mitigation({"00": 900, "11": 100}, n_qubits=2, error_rate=0.03)
    assert sum(mit.values()) == 1000


def test_build_and_automatic_readout_calibration():
    mat = build_readout_calibration_matrix(2, p1given0=0.02, p0given1=0.04)
    assert mat.shape == (4, 4)

    conf, info = run_automatic_readout_calibration(
        n_qubits=2, shots=512, method="tensored", seed=42
    )
    assert conf.shape == (4, 4)
    assert info["method"] == "tensored"
    assert "author" in info


def test_energy_with_real_zne_reproducible():
    ansatz = efficient_su2(2, reps=1, entanglement="linear")
    params = np.zeros(ansatz.num_parameters)
    ham = get_hamiltonian(2, "ising")

    e1, vals1 = energy_with_real_zne(params, ansatz, ham, factors=(1.0, 3.0), seed=123)
    e2, vals2 = energy_with_real_zne(params, ansatz, ham, factors=(1.0, 3.0), seed=123)
    assert len(vals1) == 2
    assert np.isfinite(e1)
    assert np.isclose(e1, e2)
    assert np.allclose(vals1, vals2)


def test_cam_vqe_reproducible():
    r1 = cam_vqe(n_qubits=2, total_budget=30, ham_type="ising", seed=7)
    r2 = cam_vqe(n_qubits=2, total_budget=30, ham_type="ising", seed=7)
    assert r1["n_evals"] > 0
    assert np.isfinite(r1["best_energy"])
    assert np.isclose(r1["best_energy"], r2["best_energy"])
    assert r1["n_evals"] == r2["n_evals"]
