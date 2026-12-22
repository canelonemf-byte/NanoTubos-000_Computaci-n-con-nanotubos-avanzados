"""Módulo [MODELO] WP2: Química cuántica ab initio real con PySCF."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

HARTREE_TO_EV = 27.211386245988


def _require_pyscf() -> tuple[Any, Any, Any, Any]:
    try:
        from pyscf import fci, gto, mp, scf  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "PySCF no está disponible en este entorno. Ejecuta este módulo desde .venv_wsl (Linux/WSL2)."
        ) from exc
    return gto, scf, fci, mp


def run_lih_calibration(distance_angstrom: float = 1.595, basis: str = "sto-3g") -> dict[str, Any]:
    """Calcula RHF y FCI exacto para LiH [MODELO] como calibración ab initio."""
    if distance_angstrom <= 0:
        raise ValueError("La distancia interatómica (Å) debe ser positiva.")

    gto, scf, fci, _ = _require_pyscf()
    atom = f"Li 0 0 0; H 0 0 {distance_angstrom:.6f}"
    mol = gto.M(atom=atom, basis=basis, charge=0, spin=0, verbose=0)

    mf = scf.RHF(mol).run()
    e_rhf = float(mf.e_tot)

    cisolver = fci.FCI(mf)
    e_fci_raw, _ = cisolver.kernel()
    e_fci = float(e_fci_raw)
    e_corr_ha = e_fci - e_rhf

    return {
        "system": "LiH",
        "basis": basis,
        "distance_angstrom": float(distance_angstrom),
        "n_electrons": int(mol.nelectron),
        "n_orbitals": int(mol.nao_nr()),
        "e_rhf_hartree": e_rhf,
        "e_fci_hartree": e_fci,
        "e_corr_hartree": e_corr_ha,
        "e_corr_ev": e_corr_ha * HARTREE_TO_EV,
        "evidence_level": "E3_ab_initio_cluster",
    }


def _benzene_li_geometry(z_angstrom: float) -> str:
    """Construye geometría 3D (Å) de C6H6 plano + ion Li+ sobre el centro del anillo."""
    r_cc = 1.397
    r_ch = 1.087
    lines: list[str] = []
    for k in range(6):
        angle = k * math.pi / 3.0
        cx, cy = r_cc * math.cos(angle), r_cc * math.sin(angle)
        hx, hy = (r_cc + r_ch) * math.cos(angle), (r_cc + r_ch) * math.sin(angle)
        lines.append(f"C {cx:.6f} {cy:.6f} 0.000000")
        lines.append(f"H {hx:.6f} {hy:.6f} 0.000000")
    lines.append(f"Li 0.000000 0.000000 {z_angstrom:.6f}")
    return "; ".join(lines)


def run_cnt_ring_li_scan(
    distances_angstrom: tuple[float, ...] = (1.8, 2.0, 2.3, 2.8, 3.5, 6.0),
    basis: str = "sto-3g",
) -> dict[str, Any]:
    """Escanea la adsorción Li+ sobre un anillo C6H6 (modelo mínimo sp2 CNT) con RHF+MP2 [MODELO]."""
    gto, scf, _, mp = _require_pyscf()

    # Referencias aisladas para calcular energía de interacción física (eV)
    ring_geom = "; ".join(_benzene_li_geometry(6.0).split("; ")[:-1])
    mol_ring = gto.M(atom=ring_geom, basis=basis, charge=0, spin=0, verbose=0)
    mf_ring = scf.RHF(mol_ring).run()
    mp_ring = mp.MP2(mf_ring).run()
    e_ring_mp2 = float(mp_ring.e_tot)

    mol_li = gto.M(atom="Li 0 0 0", basis=basis, charge=1, spin=0, verbose=0)
    mf_li = scf.RHF(mol_li).run()
    mp_li = mp.MP2(mf_li).run()
    e_li_mp2 = float(mp_li.e_tot)

    e_separated_mp2 = e_ring_mp2 + e_li_mp2

    points: list[dict[str, float]] = []
    for z in distances_angstrom:
        if z <= 0:
            raise ValueError("La distancia z (Å) debe ser positiva.")
        mol = gto.M(atom=_benzene_li_geometry(z), basis=basis, charge=1, spin=0, verbose=0)
        mf = scf.RHF(mol).run()
        pt2 = mp.MP2(mf).run()
        e_mp2 = float(pt2.e_tot)
        e_bind_ev = (e_mp2 - e_separated_mp2) * HARTREE_TO_EV
        points.append(
            {
                "z_angstrom": float(z),
                "e_rhf_hartree": float(mf.e_tot),
                "e_mp2_hartree": e_mp2,
                "e_interaction_ev": float(e_bind_ev),
            }
        )

    best = min(points, key=lambda p: p["e_interaction_ev"])
    return {
        "system": "C6H6_Li+",
        "note": "Modelo mínimo de anillo sp2 (no representa un cristal periódico Li6PS5Cl).",
        "basis": basis,
        "e_separated_mp2_hartree": e_separated_mp2,
        "optimal_z_angstrom": best["z_angstrom"],
        "min_interaction_ev": best["e_interaction_ev"],
        "scan": points,
        "evidence_level": "E3_ab_initio_cluster",
    }


def generate_wp2_ab_initio_report(output_path: Path) -> dict[str, Any]:
    """Ejecuta la calibración LiH y el escaneo C6H6+Li+ y guarda el resultado en JSON."""
    report = {
        "lih_calibration": run_lih_calibration(),
        "cnt_ring_li_scan": run_cnt_ring_li_scan(),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    out = Path("data/wp2_ab_initio_results.json")
    data = generate_wp2_ab_initio_report(out)
    lih = data["lih_calibration"]
    scan = data["cnt_ring_li_scan"]
    print(f"[LiH] E_RHF={lih['e_rhf_hartree']:.6f} Ha | E_FCI={lih['e_fci_hartree']:.6f} Ha")
    print(
        f"[C6H6+Li+] z_opt={scan['optimal_z_angstrom']:.2f} A | "
        f"E_int={scan['min_interaction_ev']:.3f} eV -> guardado en {out}"
    )


def export_lih_active_space(
    output_path: Path = Path("data/lih_active_space.json"),
    distance_angstrom: float = 1.595,
    basis: str = "sto-3g",
) -> dict[str, Any]:
    """Exporta integrales CASCI(2e, 2o) reales de LiH (4 qubits) para VQE en Qiskit [MODELO]."""
    from pyscf import ao2mo, mcscf  # type: ignore[import-not-found]

    gto, scf, _, _ = _require_pyscf()
    mol = gto.M(atom=f"Li 0 0 0; H 0 0 {distance_angstrom:.6f}", basis=basis, verbose=0)
    mf = scf.RHF(mol).run()

    mc = mcscf.CASCI(mf, ncas=2, nelecas=2)
    mc.kernel()
    h1_eff, e_core = mc.get_h1eff()
    eri_eff = ao2mo.restore(1, mc.get_h2eff(), 2)

    payload: dict[str, Any] = {
        "system": "LiH",
        "basis": basis,
        "distance_angstrom": float(distance_angstrom),
        "n_active_orbitals": 2,
        "n_active_electrons": 2,
        "n_qubits": 4,
        "e_core_hartree": float(e_core),
        "e_casci_hartree": float(mc.e_tot),
        "h1_hartree": h1_eff.tolist(),
        "eri_hartree": eri_eff.tolist(),
        "evidence_level": "E3_ab_initio_cluster",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
