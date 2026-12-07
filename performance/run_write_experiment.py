"""Experimento extra de gravação: 10 e 30 usuários criando agendamentos, 3 vezes cada.

Cada execução começa com o banco vazio. No fim, o banco é conferido: um registro
para cada resposta 201 e nenhum horário sobreposto.

Uso: python performance/run_write_experiment.py [pasta de resultados]
"""

import re
import statistics

from run_experiments import (
    EXPERIMENTS,
    SESSIONS,
    command,
    compose,
    measure,
    results_folder,
    start_api,
    table,
)

CHECK_DATABASE = """
import sqlite3
c = sqlite3.connect("data/agendafacil.db")
total = c.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
overlaps = c.execute(
    "SELECT COUNT(*) FROM appointments a JOIN appointments b ON a.id < b.id "
    "AND a.starts_at < b.ends_at AND b.starts_at < a.ends_at "
    "WHERE a.status = 'CONFIRMED' AND b.status = 'CONFIRMED'"
).fetchone()[0]
print(total, overlaps)
"""
COLUMNS = [
    ("media_ms", "Média (ms)"),
    ("p95_ms", "p95 (ms)"),
    ("rps", "Requisições/s"),
    ("criados", "Criados (201)"),
    ("ocupados", "Ocupado (409)"),
    ("falhas", "Erros"),
    ("sobrepostos", "Sobrepostos no banco"),
]


def run(name: str, users: int, session: int, folder) -> dict:
    container = start_api()
    # O aquecimento é de consultas: o banco continua vazio antes da gravação.
    compose(
        "exec",
        "-T",
        "api",
        "python",
        "-c",
        "import sqlite3; c = sqlite3.connect('data/agendafacil.db'); "
        "c.execute('DELETE FROM appointments'); c.commit()",
    )
    path = folder / f"escrita{session}_{name}_{users}usuarios"
    row = measure(container, users, path, script="locustfile_write.py")
    log = path.with_name(f"{path.name}.log").read_text(encoding="utf-8")
    answers = dict(
        item.split("=")
        for item in re.search(r"Respostas por status: (.*)", log).group(1).split(", ")
    )
    stored, overlaps = map(
        int, command("docker", "exec", container, "python", "-c", CHECK_DATABASE).split()
    )
    created = int(answers.get("201", 0))
    return {
        "experimento": name,
        "sessao": session,
        **row,
        "criados": created,
        "ocupados": int(answers.get("409", 0)),
        "gravados_no_banco": stored,
        "sobrepostos": overlaps,
    }


def main() -> None:
    folder = results_folder()
    compose("build", "api")
    rows = []
    for session in range(1, SESSIONS + 1):
        for name, users in EXPERIMENTS.items():
            print(f"Gravação {session}: experimento {name} ({users} usuários)", flush=True)
            rows.append(run(name, users, session, folder))
            print(f"  {rows[-1]}", flush=True)
    compose("down", "--volumes")

    lines = [
        "# Experimento extra: gravação (POST /appointments)",
        "",
        f"{SESSIONS} execuções de 1 minuto para cada quantidade de usuários.",
    ]
    for name, users in EXPERIMENTS.items():
        chosen = [row for row in rows if row["experimento"] == name]
        keys = [*(key for key, _ in COLUMNS), "gravados_no_banco"]
        body = [[f"Execução {r['sessao']}", *(r[key] for key in keys)] for r in chosen]
        body.append(
            ["Mediana", *(f"{statistics.median(r[key] for r in chosen):g}" for key in keys)]
        )
        lines += ["", f"## {users} usuários", ""]
        lines += table(["", *(title for _, title in COLUMNS), "Gravados no banco"], body)
    (folder / "escrita.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
