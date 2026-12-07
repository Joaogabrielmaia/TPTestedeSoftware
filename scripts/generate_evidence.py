"""Executa as três suítes de teste e salva as evidências em evidence/.

Cada execução cria arquivos novos, com data e hora (de Brasília) no nome.

Uso: python scripts/generate_evidence.py
"""

import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent

SUITES = {
    # -vv faz o relatório mostrar cada passo Dado/Quando/Então
    "bdd": ["tests/bdd", "-vv", "--gherkin-terminal-reporter"],
    "fault-injection": ["tests/fault_injection", "-v", "--log-cli-level=WARNING"],
    "api": ["tests/api", "-v"],
}


def run(name: str, args: list[str], started: datetime) -> int:
    folder = ROOT / "evidence" / name
    folder.mkdir(parents=True, exist_ok=True)
    stamp = f"{started:%Y%m%d_%H%M%S}"
    command = [
        sys.executable,
        "-m",
        "pytest",
        *args,
        "--color=no",
        f"--html=evidence/{name}/relatorio_{stamp}.html",
        "--self-contained-html",
    ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=os.environ | {"PYTHONIOENCODING": "utf-8", "COLUMNS": "110"},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    header = (
        f"Execução: {started:%d/%m/%Y %H:%M:%S} (Brasília)\n"
        f"Ambiente: Python {platform.python_version()} em {platform.system()}\n"
        f"Comando: python -m pytest {' '.join(args)}\n\n"
    )
    output = header + result.stdout + result.stderr
    (folder / f"execucao_{stamp}.txt").write_text(output, encoding="utf-8")
    print(f"{name}: {result.stdout.strip().splitlines()[-1]}")
    return result.returncode


if __name__ == "__main__":
    now = datetime.now(ZoneInfo("America/Sao_Paulo"))
    sys.exit(max([run(name, args, now) for name, args in SUITES.items()]))
