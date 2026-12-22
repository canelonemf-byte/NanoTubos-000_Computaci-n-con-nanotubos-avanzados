# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Lazaro Lopez Paz (El Prat de Llobregat, Barcelona, Espana)
"""
Proyecto: Canelone.mf Research Edition — Núcleo Cuántico y CAM-VQE
Autor: Lazaro Lopez Paz (El Prat de Llobregat, Barcelona, Espana)
Año: 2026
Licencia: MIT
Nota: Código propio construido sobre APIs públicas de Qiskit, Qiskit Aer, NumPy y SciPy.
"""

from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np
from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister, transpile
from qiskit.circuit.library import QFT, efficient_su2
from qiskit.primitives import StatevectorEstimator
from qiskit.quantum_info import SparsePauliOp
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error
from scipy.optimize import minimize

AUTHOR_ATTRIBUTION = "Lazaro Lopez Paz (El Prat de Llobregat, Barcelona, Espana)"
PROJECT_VERSION = "1.8.0"


def create_empty_circuit(n_qubits: int, n_clbits: int) -> QuantumCircuit:
    qr = QuantumRegister(n_qubits, "q")
    if n_clbits > 0:
        return QuantumCircuit(qr, ClassicalRegister(n_clbits, "c"))
    return QuantumCircuit(qr)


def apply_gate(
    qc: QuantumCircuit,
    gate_name: str,
    qubits: Sequence[int],
    params: Optional[Sequence[float]] = None,
) -> QuantumCircuit:
    g = gate_name.upper()
    params = list(params) if params is not None else []
    if g == "H":
        qc.h(qubits[0])
    elif g == "X":
        qc.x(qubits[0])
    elif g == "Y":
        qc.y(qubits[0])
    elif g == "Z":
        qc.z(qubits[0])
    elif g == "S":
        qc.s(qubits[0])
    elif g == "SDG":
        qc.sdg(qubits[0])
    elif g == "T":
        qc.t(qubits[0])
    elif g == "TDG":
        qc.tdg(qubits[0])
    elif g == "RX":
        qc.rx(params[0], qubits[0])
    elif g == "RY":
        qc.ry(params[0], qubits[0])
    elif g == "RZ":
        qc.rz(params[0], qubits[0])
    elif g in ("CNOT", "CX"):
        qc.cx(qubits[0], qubits[1])
    elif g == "CZ":
        qc.cz(qubits[0], qubits[1])
    elif g == "SWAP":
        qc.swap(qubits[0], qubits[1])
    elif g in ("CCX", "TOFFOLI"):
        qc.ccx(qubits[0], qubits[1], qubits[2])
    elif g == "MEASURE":
        if qc.num_clbits > qubits[0]:
            qc.measure(qubits[0], qubits[0])
    elif g == "BARRIER":
        qc.barrier()
    elif g == "RESET":
        qc.reset(qubits[0])
    elif g == "QFT":
        qc.append(QFT(len(qubits), do_swaps=True).to_instruction(), list(qubits))
    return qc


def build_readout_calibration_matrix(
    n_qubits: int, p1given0: float = 0.03, p0given1: float = 0.05
) -> np.ndarray:
    single = np.array(
        [[1.0 - p1given0, p0given1], [p1given0, 1.0 - p0given1]], dtype=float
    )
    conf = np.array([[1.0]], dtype=float)
    for _ in range(n_qubits):
        conf = np.kron(conf, single)
    return conf


def apply_readout_mitigation(
    counts: Dict[str, int],
    n_qubits: int,
    error_rate: float = 0.04,
    p1given0: Optional[float] = None,
    p0given1: Optional[float] = None,
    method: str = "tensored",
    conf_matrix: Optional[np.ndarray] = None,
) -> Dict[str, int]:
    if p1given0 is None:
        p1given0 = float(error_rate)
    if p0given1 is None:
        p0given1 = float(min(error_rate * 1.4, 0.49))

    dim = 2**n_qubits
    labels = [format(i, f"0{n_qubits}b") for i in range(dim)]
    total = sum(counts.values()) or 1
    p_meas = np.array([counts.get(lab, 0) / total for lab in labels], dtype=float)

    if conf_matrix is not None:
        conf = np.asarray(conf_matrix, dtype=float)
        if conf.shape != (dim, dim):
            conf = build_readout_calibration_matrix(n_qubits, p1given0, p0given1)
    elif method == "uniform":
        conf = np.eye(dim) * (1.0 - error_rate) + (
            error_rate / max(dim - 1, 1)
        ) * (1.0 - np.eye(dim))
    else:
        conf = build_readout_calibration_matrix(n_qubits, p1given0, p0given1)

    try:
        inv = np.linalg.pinv(conf)
    except Exception:
        return dict(counts)

    p_corr = np.clip(inv @ p_meas, 0.0, None)
    s = float(p_corr.sum())
    p_corr = (p_corr / s) if s > 0.0 else p_meas

    mitigated = {
        lab: int(round(float(p_corr[i]) * total)) for i, lab in enumerate(labels)
    }
    diff = total - sum(mitigated.values())
    if diff != 0 and labels:
        k = int(np.argmax(p_corr))
        mitigated[labels[k]] = mitigated.get(labels[k], 0) + int(diff)
    return mitigated


def run_automatic_readout_calibration(
    n_qubits: int,
    shots: int = 2048,
    p1given0_true: float = 0.03,
    p0given1_true: float = 0.05,
    method: str = "tensored",
    seed: Optional[int] = None,
) -> Tuple[np.ndarray, Dict]:
    re = ReadoutError(
        [[1.0 - p1given0_true, p1given0_true], [p0given1_true, 1.0 - p0given1_true]]
    )
    nm = NoiseModel()
    for q in range(n_qubits):
        nm.add_readout_error(re, [q])
    sim = AerSimulator(noise_model=nm, seed_simulator=seed)

    def measure_prep(bitstring: str) -> Dict[str, int]:
        qc = QuantumCircuit(n_qubits, n_qubits)
        for i, b in enumerate(bitstring):
            if b == "1":
                qc.x(i)
        qc.measure(range(n_qubits), range(n_qubits))
        return sim.run(transpile(qc, sim), shots=shots, seed_simulator=seed).result().get_counts()

    labels = [format(i, f"0{n_qubits}b") for i in range(2**n_qubits)]
    if method == "full" and n_qubits <= 4:
        conf = np.zeros((2**n_qubits, 2**n_qubits), dtype=float)
        for j, prep in enumerate(labels):
            counts = measure_prep(prep)
            total = sum(counts.values()) or 1
            for i, meas in enumerate(labels):
                conf[i, j] = counts.get(meas, 0) / total
        info = {
            "method": "full",
            "n_qubits": n_qubits,
            "shots_per_state": shots,
            "states_calibrated": len(labels),
            "author": AUTHOR_ATTRIBUTION,
        }
        return conf, info

    counts0 = measure_prep("0" * n_qubits)
    counts1 = measure_prep("1" + "0" * (n_qubits - 1))
    total0 = sum(counts0.values()) or 1
    total1 = sum(counts1.values()) or 1

    def bit0_prob(counts: Dict[str, int], bit_val: str, total: int) -> float:
        return sum(v for k, v in counts.items() if len(k) >= 1 and k[-1] == bit_val) / total

    p0_g0, p1_g0 = bit0_prob(counts0, "0", total0), bit0_prob(counts0, "1", total0)
    p0_g1, p1_g1 = bit0_prob(counts1, "0", total1), bit0_prob(counts1, "1", total1)
    s0 = p0_g0 + p1_g0
    s1 = p0_g1 + p1_g1
    if s0 > 0:
        p0_g0, p1_g0 = p0_g0 / s0, p1_g0 / s0
    if s1 > 0:
        p0_g1, p1_g1 = p0_g1 / s1, p1_g1 / s1

    conf = build_readout_calibration_matrix(n_qubits, p1given0=p1_g0, p0given1=p0_g1)
    info = {
        "method": "tensored",
        "n_qubits": n_qubits,
        "shots_per_state": shots,
        "P(0|0)": float(p0_g0),
        "P(1|0)": float(p1_g0),
        "P(0|1)": float(p0_g1),
        "P(1|1)": float(p1_g1),
        "author": AUTHOR_ATTRIBUTION,
    }
    return conf, info


def simple_zne_extrapolation(
    values: Sequence[float], factors: Sequence[float], method: str = "linear"
) -> float:
    vals = np.asarray(values, dtype=float)
    facs = np.asarray(factors, dtype=float)
    if len(vals) == 0:
        return 0.0
    if len(vals) < 2:
        return float(vals[0])
    if method == "richardson" and len(vals) >= 3:
        coeffs = np.polyfit(facs, vals, 2)
        return float(coeffs[-1])
    coeffs = np.polyfit(facs, vals, 1)
    return float(coeffs[-1])


def get_hamiltonian(n_qubits: int, ham_type: str = "ising") -> SparsePauliOp:
    research_map = {
        "ising": "ising",
        "heisenberg": "heisenberg",
        "molecular": "molecular",
        "metamaterial_spin": "heisenberg",
        "propulsion_opt": "ising",
        "he3_interaction": "heisenberg",
        "nanomedicine_mol": "molecular",
    }
    base = research_map.get(ham_type, "ising")
    if base == "ising":
        if n_qubits == 2:
            return SparsePauliOp.from_list([("ZZ", 1.0), ("XI", 0.5), ("IX", 0.5)])
        return SparsePauliOp.from_list(
            [("ZZ" + "I" * (n_qubits - 2), 1.0), ("X" + "I" * (n_qubits - 1), 0.4)]
        )
    if base == "heisenberg":
        ops = []
        for i in range(n_qubits - 1):
            for pauli, coeff in (("X", 0.5), ("Y", 0.5), ("Z", 0.8)):
                chars = ["I"] * n_qubits
                chars[i] = pauli
                chars[i + 1] = pauli
                ops.append(("".join(chars), coeff))
        return SparsePauliOp.from_list(ops)
    if n_qubits == 2:
        return SparsePauliOp.from_list([("II", -1.0), ("ZZ", 0.7), ("XX", 0.3), ("YY", 0.3)])
    return SparsePauliOp.from_list(
        [
            ("Z" + "I" * (n_qubits - 1), -0.8),
            ("ZZ" + "I" * (n_qubits - 2), 0.5),
            ("X" + "I" * (n_qubits - 1), 0.2),
        ]
    )


def _build_depolarizing_noise(factor: float = 1.0) -> NoiseModel:
    p1 = min(0.012 * factor, 0.45)
    p2 = min(0.025 * factor, 0.45)
    nm = NoiseModel()
    single = ["h", "x", "y", "z", "s", "t", "rx", "ry", "rz", "sdg", "tdg", "id"]
    double = ["cx", "cz", "swap", "rzz", "cp"]
    nm.add_all_qubit_quantum_error(depolarizing_error(p1, 1), single)
    nm.add_all_qubit_quantum_error(depolarizing_error(p2, 2), double)
    return nm


def energy_with_real_zne(
    params: Sequence[float],
    ansatz: QuantumCircuit,
    hamiltonian: SparsePauliOp,
    factors: Sequence[float] = (1.0, 3.0, 5.0),
    zne_method: str = "linear",
    seed: Optional[int] = None,
) -> Tuple[float, List[float]]:
    bound = ansatz.assign_parameters(params)
    qc = bound.copy()
    qc.save_density_matrix()
    obs_matrix = hamiltonian.to_matrix()
    values: List[float] = []
    for f in factors:
        nm = _build_depolarizing_noise(float(f))
        sim = AerSimulator(method="density_matrix", noise_model=nm, seed_simulator=seed)
        tqc = transpile(qc, sim)
        result = sim.run(tqc, seed_simulator=seed).result()
        rho = result.data(0)["density_matrix"]
        exp_val = float(np.real(np.trace(rho @ obs_matrix)))
        values.append(exp_val)
    mitigated = simple_zne_extrapolation(values, list(factors), method=zne_method)
    return float(mitigated), values


def cam_vqe(
    n_qubits: int = 2,
    total_budget: int = 70,
    ham_type: str = "ising",
    mitigation_mode: str = "standard",
    use_real_zne: bool = False,
    zne_method: str = "linear",
    seed: Optional[int] = None,
) -> Dict:
    rng = np.random.default_rng(seed)
    hamiltonian = get_hamiltonian(n_qubits, ham_type)
    ansatz = efficient_su2(n_qubits, reps=1, entanglement="linear")
    estimator = StatevectorEstimator()
    theta = rng.uniform(-np.pi, np.pi, ansatz.num_parameters)

    n_evals = 0
    history = []
    phase_log = []
    noise_history = []
    current_phase = "exploration"
    best_energy = float("inf")
    best_theta = theta.copy()
    stagnation = 0

    def energy_ideal(params: np.ndarray) -> float:
        nonlocal n_evals
        n_evals += 1
        bound = ansatz.assign_parameters(params)
        return float(estimator.run([(bound, hamiltonian)]).result()[0].data.evs)

    def energy(params: np.ndarray) -> float:
        nonlocal n_evals
        if not use_real_zne:
            return energy_ideal(params)
        factors = (1.0, 3.0, 5.0)
        n_evals += len(factors)
        mitigated, _ = energy_with_real_zne(
            params, ansatz, hamiltonian, factors=factors, zne_method=zne_method, seed=seed
        )
        return mitigated

    def estimate_noise_proxy(params: np.ndarray) -> float:
        nonlocal n_evals
        if use_real_zne:
            factors = (1.0, 3.0, 5.0)
            n_evals += len(factors)
            _, raw = energy_with_real_zne(
                params, ansatz, hamiltonian, factors=factors, zne_method=zne_method, seed=seed
            )
            slope = abs(raw[-1] - raw[0]) / 4.0
            variance = float(np.var(raw))
            proxy = 0.6 * min(slope * 2.0, 1.0) + 0.4 * min(variance * 5.0, 1.0)
            return float(np.clip(proxy, 0.0, 1.0))
        vals = []
        for scale in (1.0, 1.8, 2.6):
            pert = params + rng.normal(0.0, 0.04 * scale, size=params.shape)
            vals.append(energy_ideal(pert))
        slope = abs(vals[-1] - vals[0]) / 1.6
        variance = float(np.var(vals))
        proxy = 0.6 * min(slope, 1.0) + 0.4 * min(variance * 5.0, 1.0)
        return float(np.clip(proxy, 0.0, 1.0))

    while n_evals < total_budget:
        noise_est = estimate_noise_proxy(theta)
        noise_history.append(noise_est)

        if mitigation_mode == "zne_aware":
            th_high, th_mid, explore_bias = 0.18, 0.08, 0.45
        else:
            th_high, th_mid, explore_bias = 0.28, 0.12, 0.35

        if noise_est > th_high or (
            current_phase == "exploration" and n_evals < total_budget * explore_bias
        ):
            current_phase = "exploration"
            a, c = 0.22, 0.11
            delta = rng.choice([-1.0, 1.0], size=theta.shape)
            f_plus = energy(theta + c * delta)
            f_minus = energy(theta - c * delta)
            ghat = (f_plus - f_minus) / (2.0 * c * delta)
            theta = theta - a * ghat
            e = energy(theta)
        elif noise_est > th_mid:
            current_phase = "refinement"
            grad = np.zeros_like(theta)
            f0 = energy(theta)
            eps_fd = 1e-4
            for i in range(len(theta)):
                th = theta.copy()
                th[i] += eps_fd
                grad[i] = (energy(th) - f0) / eps_fd
            lr = 0.09 * (1.0 - 0.7 * noise_est)
            theta = theta - lr * grad
            e = energy(theta)
        else:
            current_phase = "polishing"
            res = minimize(
                energy, theta, method="L-BFGS-B", options={"maxiter": 6, "ftol": 1e-9}
            )
            theta = res.x
            e = float(res.fun)

        history.append(
            {
                "n_evals": n_evals,
                "energy": float(e),
                "phase": current_phase,
                "noise_est": float(noise_est),
            }
        )
        phase_log.append(current_phase)

        if e < best_energy - 1e-8:
            best_energy = float(e)
            best_theta = theta.copy()
            stagnation = 0
        else:
            stagnation += 1

        if n_evals > 20 and stagnation >= 8:
            break
        if n_evals > 25 and len(history) >= 6:
            recent = [h["energy"] for h in history[-6:]]
            if max(recent) - min(recent) < 5e-5:
                break

    return {
        "best_energy": float(best_energy),
        "best_params": best_theta.tolist(),
        "n_evals": n_evals,
        "history": history,
        "phase_log": phase_log,
        "noise_history": noise_history,
        "hamiltonian_type": ham_type,
        "n_qubits": n_qubits,
        "mitigation_mode": mitigation_mode,
        "use_real_zne": use_real_zne,
        "zne_method": zne_method if use_real_zne else None,
        "seed": seed,
        "author": AUTHOR_ATTRIBUTION,
        "version": PROJECT_VERSION,
    }
