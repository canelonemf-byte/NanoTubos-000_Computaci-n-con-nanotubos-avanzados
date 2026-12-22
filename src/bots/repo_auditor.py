"""Auditor pre-commit para BOT-GITHUB-05 y SUB-ORQ-AUDIT."""

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_SUFFIXES = {".tmp", ".temp", ".bak", ".swp", ".swo", ".log", ".orig"}
FORBIDDEN_NAMES = {".env", "Thumbs.db", ".DS_Store"}

# --- Continuación [MODELO] para completar auditoría pre-commit de 4 bloques ---
ALLOWED_EVIDENCE_STATES = {"HECHO", "MODELO", "HIPOTESIS", "NO_CONFIRMADO"}


def check_repo_cleanliness(root: Path = ROOT) -> list[str]:
    """Bloque LIMPIEZA_REPO: detecta archivos prohibidos y duplicados exactos por SHA-256."""
    issues: list[str] = []
    hashes: dict[str, Path] = {}

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        ignored = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
        if any(part in ignored for part in path.parts) or path.stat().st_size == 0:
            continue
        if path.name in FORBIDDEN_NAMES or path.suffix in FORBIDDEN_SUFFIXES:
            issues.append(f"Archivo prohibido detectado: {path.relative_to(root)}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in hashes:
            issues.append(
                f"Contenido duplicado: {path.relative_to(root)} == {hashes[digest].relative_to(root)}"
            )
        else:
            hashes[digest] = path
    return issues


def check_symbolic_parameters_csv(root: Path = ROOT) -> list[str]:
    """Bloques UNIDADES_SI y EVIDENCIA: valida el CSV canónico de parámetros simbólicos."""
    issues: list[str] = []
    csv_path = root / "data" / "parametros_simbolicos.csv"
    if not csv_path.exists():
        return ["Falta data/parametros_simbolicos.csv"]

    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        required_cols = {
            "variable",
            "simbolo_latex",
            "unidad_si_o_adim",
            "estado_evidencia",
            "valor_o_rango_simbolico",
            "notas",
        }
        if not required_cols.issubset(set(reader.fieldnames or [])):
            return ["Columnas incompletas en data/parametros_simbolicos.csv"]

        for idx, row in enumerate(reader, start=2):
            state = (row.get("estado_evidencia") or "").strip()
            unit = (row.get("unidad_si_o_adim") or "").strip()
            if state not in ALLOWED_EVIDENCE_STATES:
                issues.append(f"Fila {idx}: estado_evidencia inválido '{state}'")
            if not unit:
                issues.append(f"Fila {idx}: unidad_si_o_adim vacía")
    return issues


def check_latex_equations(root: Path = ROOT) -> list[str]:
    """Bloque ECUACIONES: verifica presencia y cierre de bloques $$...$$ en docs base."""
    issues: list[str] = []
    doc_path = root / "docs" / "documento_tecnico_base.md"
    if not doc_path.exists():
        return ["Falta docs/documento_tecnico_base.md"]

    text = doc_path.read_text(encoding="utf-8")
    delimiters = re.findall(r"\$\$", text)
    if len(delimiters) == 0 or len(delimiters) % 2 != 0:
        issues.append("Delimitadores LaTeX $$...$$ ausentes o desbalanceados en docs/documento_tecnico_base.md")
    return issues


def run_audit(root: Path = ROOT) -> tuple[str, dict[str, list[str]]]:
    """Ejecuta los 4 bloques de auditoría y devuelve veredicto PASS o BLOCK."""
    report = {
        "LIMPIEZA_REPO": check_repo_cleanliness(root),
        "UNIDADES_SI_Y_EVIDENCIA": check_symbolic_parameters_csv(root),
        "ECUACIONES": check_latex_equations(root),
    }
    verdict = "PASS" if all(len(v) == 0 for v in report.values()) else "BLOCK"
    return verdict, report


if __name__ == "__main__":
    verdict, details = run_audit()
    print(f"=== AUDITORÍA PRE-COMMIT (BOT-GITHUB-05 + SUB-ORQ-AUDIT): {verdict} ===")
    for block, errs in details.items():
        status = "OK" if not errs else f"FAIL ({len(errs)})"
        print(f" [{block}] -> {status}")
        for err in errs:
            print(f"   - {err}")
    raise SystemExit(0 if verdict == "PASS" else 1)
