"""Pruebas unitarias de coherencia dimensional, E/S y auditoría del repositorio [MODELO]."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from algorithms.hybrid_optimizer import (
    hybrid_cost_with_log_reg,
    optimize_variational_step,
)
from bots.repo_auditor import run_audit
from chem_bio_meta.coupled_models import (
    logarithmic_transduction,
    reaction_diffusion_step,
)
from quantum_core.ansatz_hamiltonian import (
    complex_permittivity,
    expectation_hamiltonian,
    squeezing_variance_ratio,
)


class TestDimensionalAndIO(unittest.TestCase):
    def test_repo_audit_passes(self) -> None:
        verdict, report = run_audit(ROOT)
        self.assertEqual(verdict, "PASS", f"Auditoría fallida: {report}")

    def test_quantum_core_models(self) -> None:
        theta = np.array([0.0, math.pi / 2, math.pi])
        couplings = np.array([1.0, 1.0, 1.0])
        self.assertAlmostEqual(expectation_hamiltonian(theta, couplings), 0.0, places=12)

        ratio = squeezing_variance_ratio(6.1)
        self.assertTrue(0.0 < ratio < 1.0)

        eps = complex_permittivity(omega=2.0, eps_inf=1.0, omega_p=1.0, gamma=0.05)
        self.assertIsInstance(eps, complex)
        self.assertGreater(eps.imag, 0.0)

    def test_chem_bio_models_and_si_guards(self) -> None:
        self.assertEqual(logarithmic_transduction(0.0, 1.0), 0.0)
        self.assertAlmostEqual(logarithmic_transduction(9.0, 1.0), 1.0, places=12)

        c_next = reaction_diffusion_step(
            c_center=1.0,
            c_neighbors_mean=2.0,
            diffusivity=1e-9,
            dx=1e-6,
            dt=1e-4,
            reaction_rate=0.0,
        )
        self.assertGreater(c_next, 1.0)

        with self.assertRaises(ValueError):
            logarithmic_transduction(-1.0, 1.0)

    def test_hybrid_optimizer_decreases_cost(self) -> None:
        theta = np.array([0.8, -0.6])
        couplings = np.array([1.0, 1.0])
        c0 = hybrid_cost_with_log_reg(
            expectation_hamiltonian(theta, couplings), theta, lambda_log=0.01
        )
        theta_next = optimize_variational_step(theta, couplings, lr=0.1, lambda_log=0.01)
        c1 = hybrid_cost_with_log_reg(
            expectation_hamiltonian(theta_next, couplings), theta_next, lambda_log=0.01
        )
        self.assertLess(c1, c0)


if __name__ == "__main__":
    unittest.main()
