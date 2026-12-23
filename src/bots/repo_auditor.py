"""Auditor pre-commit multiescala canónico para el repositorio NT-000."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

ALLOWED_EVIDENCE_STATES = {"HECHO", "MODELO", "HIPOTESIS", "NO_CONFIRMADO"}
FORBIDDEN_NAMES = {".env", ".DS_Store", "Thumbs.db"}
FORBIDDEN_SUFFIXES = {".bak", ".tmp", ".swp", ".pyc"}
IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "csv_parametros": "data/parametros_simbolicos.csv",
    "doc_base": "docs/documento_tecnico_base.md",
    "ignored_dirs": sorted(IGNORED_DIRS),
}


def load_config(root: Path = ROOT) -> dict[str, Any]:
    """Carga data/auditor_config.json si existe y lo combina con DEFAULT_CONFIG."""
    cfg = dict(DEFAULT_CONFIG)
    cfg_path = root / "data" / "auditor_config.json"
    if cfg_path.exists():
        loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            cfg.update(loaded)
    return cfg


def iter_repo_files(root: Path = ROOT, config: dict[str, Any] | None = None) -> list[Path]:
    """Lista archivos rastreados por Git (si hay .git) o del árbol excluyendo entornos/cachés."""
    cfg = config or dict(DEFAULT_CONFIG)
    ignored = set(cfg.get("ignored_dirs", IGNORED_DIRS))

    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            check=False,
        )
        if proc.returncode == 0:
            files: list[Path] = []
            for raw in proc.stdout.split(b"\x00"):
                if not raw:
                    continue
                p = root / raw.decode("utf-8", errors="replace")
                if p.is_file() and not any(part in ignored for part in p.relative_to(root).parts):
                    files.append(p)
            return files

    return [
        p
        for p in root.rglob("*")
        if p.is_file() and not any(part in ignored for part in p.relative_to(root).parts)
    ]


def check_forbidden_files(files: list[Path], root: Path = ROOT) -> list[str]:
    """Detecta archivos prohibidos o temporales (.bak, .env, etc.) en la lista dada."""
    issues: list[str] = []
    for path in files:
        if (
            path.name in FORBIDDEN_NAMES
            or path.suffix in FORBIDDEN_SUFFIXES
            or ".bak_" in path.name
            or path.name.endswith(".bak")
        ):
            issues.append(f"Archivo prohibido detectado: {path.relative_to(root)}")
    return issues


def check_exact_duplicates(files: list[Path], root: Path = ROOT) -> list[str]:
    """Detecta duplicados exactos por SHA-256 (ignorando archivos vacíos de 0 bytes)."""
    issues: list[str] = []
    hashes: dict[str, Path] = {}
    for path in files:
        if not path.is_file() or path.stat().st_size == 0:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in hashes:
            issues.append(
                f"Duplicado exacto: {path.relative_to(root)} == {hashes[digest].relative_to(root)}"
            )
        else:
            hashes[digest] = path
    return issues


def check_parameters_csv(csv_path: Path) -> list[str]:
    """Valida columnas, unidades SI, etiquetas de evidencia, nulos y duplicados en el CSV."""
    issues: list[str] = []
    if not csv_path.exists():
        return [f"Falta {csv_path}"]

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
            return [f"Columnas incompletas en {csv_path}"]

        seen_vars: set[str] = set()
        for idx, row in enumerate(reader, start=2):
            var = (row.get("variable") or "").strip()
            unit = (row.get("unidad_si_o_adim") or "").strip()
            state = (row.get("estado_evidencia") or "").strip()
            val = (row.get("valor_o_rango_simbolico") or "").strip()

            if var in seen_vars:
                issues.append(f"Fila {idx}: variable duplicada '{var}'")
            elif var:
                seen_vars.add(var)

            if not unit:
                issues.append(f"Fila {idx}: variable '{var}' sin unidad SI o adimensional")

            if state not in ALLOWED_EVIDENCE_STATES:
                issues.append(f"Fila {idx}: Etiqueta invalida '{state}'")

            if val.lower() in {"", "null", "none", "nan", "na"}:
                issues.append(f"Fila {idx}: Valor nulo en '{var}'")
            elif val == "NO_CONFIRMADO" and state != "NO_CONFIRMADO":
                issues.append(
                    f"Fila {idx}: valor NO_CONFIRMADO pero estado_evidencia='{state}'"
                )
    return issues


def check_latex_equations(root: Path = ROOT, doc_rel: str = "docs/documento_tecnico_base.md") -> list[str]:
    """Verifica presencia y cierre de bloques $$...$$ en el documento técnico base."""
    doc_path = root / doc_rel
    if not doc_path.exists():
        return [f"Falta {doc_rel}"]

    text = doc_path.read_text(encoding="utf-8")
    delimiters = re.findall(r"\$\$", text)
    if len(delimiters) == 0 or len(delimiters) % 2 != 0:
        return [f"Delimitadores LaTeX $$...$$ ausentes o desbalanceados en {doc_rel}"]
    return []


def run_audit_detallado(root: Path = ROOT) -> dict[str, Any]:
    """Ejecuta la auditoría completa y devuelve veredicto, bloques e incidencias."""
    cfg = load_config(root)
    files = iter_repo_files(root, cfg)

    limpieza = check_forbidden_files(files, root) + check_exact_duplicates(files, root)
    unidades = check_parameters_csv(root / str(cfg["csv_parametros"]))
    ecuaciones = check_latex_equations(root, str(cfg.get("doc_base", "docs/documento_tecnico_base.md")))

    blocks = {
        "LIMPIEZA_REPO": limpieza,
        "UNIDADES_SI_Y_EVIDENCIA": unidades,
        "ECUACIONES": ecuaciones,
    }
    issues = limpieza + unidades + ecuaciones
    verdict = "PASS" if not issues else "BLOCK"
    return {"verdict": verdict, "blocks": blocks, "issues": issues}


def run_audit(root: Path = ROOT) -> tuple[str, dict[str, list[str]]]:
    """Interfaz compatible con versiones previas: devuelve (verdict, report_por_bloques)."""
    det = run_audit_detallado(root)
    return str(det["verdict"]), dict(det["blocks"])


if __name__ == "__main__":
    verdict, details = run_audit()
    print(f"VEREDICTO_PRECOMMIT: {verdict}")
    for block, errs in details.items():
        status = "OK" if not errs else f"FAIL ({len(errs)})"
        print(f" [{block}] -> {status}")
        for err in errs:
            print(f"   - {err}")
    raise SystemExit(0 if verdict == "PASS" else 1)
