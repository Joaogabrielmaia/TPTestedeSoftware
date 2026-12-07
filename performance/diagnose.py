"""Diagnóstico complementar: o limite de CPU explica a cauda de latência do experimento B?

Repete a carga de 30 usuários com limites de 1 e de 2 CPUs, 3 vezes cada, e conta
em quantos períodos o Linux pausou a API por esgotar a cota (throttling).

Uso: python performance/diagnose.py [pasta de resultados]
"""

import statistics

from run_experiments import SESSIONS, compose, measure, results_folder, start_api, table

TWO_CPUS = ("performance/docker-compose.2cpus.yml",)
COLUMNS = [
    ("media_ms", "Média (ms)"),
    ("p95_ms", "p95 (ms)"),
    ("p99_ms", "p99 (ms)"),
    ("rps", "Requisições/s"),
    ("falhas", "Falhas"),
    ("periodos_pausados", "Períodos pausados"),
    ("periodos", "Períodos"),
]


def main() -> None:
    folder = results_folder()
    compose("build", "api")
    results: dict[int, list[dict]] = {1: [], 2: []}
    for session in range(1, SESSIONS + 1):
        for cpus in results:
            overrides = TWO_CPUS if cpus == 2 else ()
            print(f"Diagnóstico {session}: {cpus} CPU(s)", flush=True)
            container = start_api(overrides)
            path = folder / f"diagnostico{session}_30usuarios_{cpus}cpu"
            results[cpus].append(measure(container, 30, path, overrides=overrides))
    compose("down", "--volumes")

    body = []
    for cpus, rows in results.items():
        body += [
            [f"{cpus} CPU, execução {number}", *(row[key] for key, _ in COLUMNS)]
            for number, row in enumerate(rows, 1)
        ]
        body.append(
            [
                f"**{cpus} CPU, mediana**",
                *(f"{statistics.median(r[key] for r in rows):g}" for key, _ in COLUMNS),
            ]
        )
    lines = [
        "# Diagnóstico: limite de CPU com 30 usuários",
        "",
        f"{SESSIONS} execuções de 1 minuto para cada limite, alternando 1 e 2 CPUs.",
        "",
        *table(["Limite", *(title for _, title in COLUMNS)], body),
    ]
    (folder / "diagnostico.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
