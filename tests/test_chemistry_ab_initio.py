"""Pruebas ab initio reales para WP2 (PySCF)."""

from __future__ import annotations

import pytest

from src.quantum_core.chemistry_ab_initio import (
    run_cnt_ring_li_scan,
    run_lih_calibration,
)


def test_lih_variational_bound_and_correlation():
    pytest.importorskip("pyscf")
    res = run_lih_calibration()
    assert res["n_electrons"] == 4
    # Principio variacional: FCI exacto <= RHF
    assert res["e_fci_hartree"] <= res["e_rhf_hartree"]
    assert res["e_corr_hartree"] < 0.0


def test_cnt_ring_li_binding_is_attractive():
    pytest.importorskip("pyscf")
    res = run_cnt_ring_li_scan(distances_angstrom=(2.0, 6.0))
    assert res["min_interaction_ev"] < 0.0
    assert res["optimal_z_angstrom"] == 2.0
