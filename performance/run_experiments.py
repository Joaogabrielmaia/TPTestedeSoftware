"""Experimentos obrigatórios: A (10 usuários) e B (30 usuários), 1 minuto cada.

São 3 sessões separadas. Em cada uma: API recriada com banco vazio, aquecimento
descartado, experimento A e experimento B. Tudo é salvo em
performance/results/<data-hora>/.

Uso (na raiz do projeto, com o Docker aberto):
    python performance/run_experiments.py [pasta de resultados]
"""

import csv
import platform
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "performance" / "results"
EXPERIMENTS = {"A": 10, "B": 30}
DURATION = "1m"
SESSIONS = 3
REST_SECONDS = 30  # pausa entre sessões, para a máquina voltar ao repouso
COMPOSE_FILES = ["docker-compose.yml", "performance/docker-compose.load.yml"]
METRICS = [
    ("media_ms", "Tempo médio (ms)"),
    ("p95_ms", "p95 (ms)"),
    ("rps", "Requisições/s"),
    ("taxa_erros_pct", "Erros (%)"),
]


def command(*args: str, encoding: str = "utf-8") -> str:
    result = subprocess.run(
        args, cwd=ROOT, capture_output=True, text=True, encoding=encoding, errors="replace"
    )
    if result.returncode != 0:
        raise RuntimeError(f"Falhou: {' '.join(args)}\n{result.stdout}\n{result.stderr}")
    return (result.stdout + result.stderr).strip()


def compose(*args: str, overrides: tuple[str, ...] = ()) -> str:
    files = [part for name in (*COMPOSE_FILES, *overrides) for part in ("-f", name)]
    return command("docker", "compose", *files, "--profile", "performance", *args)


def start_api(overrides: tuple[str, ...] = ()) -> str:
    """Recria a API com banco vazio e faz o aquecimento. Devolve o id do container."""
    compose("down", "--volumes")
    compose("up", "--detach", "--wait", "api", overrides=overrides)
    locust(5, "10s", overrides=overrides)  # aquecimento, descartado
    return compose("ps", "--quiet", "api", overrides=overrides)


def locust(
    users: int,
    duration: str,
    *,
    script: str = "locustfile.py",
    output: Path | None = None,
    overrides: tuple[str, ...] = (),
) -> str:
    """Executa a carga. Com `output`, grava CSV e HTML nesse caminho (sem extensão)."""
    extra = []
    if output:
        inside = "/mnt/locust/" + output.relative_to(ROOT / "performance").as_posix()
        extra = ["--csv", inside, "--html", f"{inside}.html"]
    return compose(
        "run",
        "--rm",
        "--no-deps",
        "locust",
        "-f",
        f"/mnt/locust/{script}",
        "--host",
        "http://api:8000",
        "--headless",
        "-u",
        str(users),
        "-r",
        str(users),
        "-t",
        duration,
        "--only-summary",
        *extra,
        overrides=overrides,
    )


def cpu_stat(container: str) -> dict[str, int]:
    """Contadores do Linux: em quantos períodos o container foi pausado (throttling)."""
    output = command("docker", "exec", container, "cat", "/sys/fs/cgroup/cpu.stat")
    return {key: int(value) for key, value in (line.split() for line in output.splitlines())}


def sample_cpu(container: str, stop: threading.Event, samples: list[tuple]) -> None:
    """Registra o uso de CPU e memória da API durante a carga."""
    while not stop.is_set():
        output = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}};{{.MemUsage}}", container],
            capture_output=True,
            text=True,
        ).stdout.strip()
        if output:
            cpu, memory = output.split(";")
            moment = datetime.now().isoformat(timespec="seconds")
            samples.append((moment, float(cpu.rstrip("%")), memory.split("/")[0].strip()))


def write_csv(path: Path, header: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def measure(
    container: str,
    users: int,
    path: Path,
    *,
    script: str = "locustfile.py",
    overrides: tuple[str, ...] = (),
) -> dict:
    """Uma execução de carga com CSV, HTML, log e amostras de CPU. Devolve as métricas."""
    stop, samples = threading.Event(), []
    sampler = threading.Thread(target=sample_cpu, args=(container, stop, samples))
    before = cpu_stat(container)
    started = datetime.now()
    sampler.start()
    try:
        output = locust(users, DURATION, script=script, output=path, overrides=overrides)
    finally:
        stop.set()
        sampler.join()
    after = cpu_stat(container)

    path.with_name(f"{path.name}.log").write_text(
        f"Início: {started:%d/%m/%Y %H:%M:%S}\n"
        f"Usuários virtuais: {users} | Duração: {DURATION}\n\n{output}\n",
        encoding="utf-8",
    )
    write_csv(path.with_name(f"{path.name}_cpu.csv"), ["hora", "cpu_pct", "memoria"], samples)

    with open(path.with_name(f"{path.name}_stats.csv"), newline="", encoding="utf-8") as file:
        total = next(row for row in csv.DictReader(file) if row["Name"] == "Aggregated")
    requests_total, failures = int(total["Request Count"]), int(total["Failure Count"])
    cpu = [sample[1] for sample in samples]
    return {
        "usuarios": users,
        "requisicoes": requests_total,
        "falhas": failures,
        "media_ms": round(float(total["Average Response Time"]), 2),
        "mediana_ms": float(total["50%"]),
        "p95_ms": float(total["95%"]),
        "p99_ms": float(total["99%"]),
        "max_ms": round(float(total["Max Response Time"]), 2),
        "rps": round(float(total["Requests/s"]), 2),
        "taxa_erros_pct": round(100 * failures / requests_total, 2),
        "cpu_api_media_pct": round(statistics.mean(cpu), 1),
        "cpu_api_max_pct": round(max(cpu), 1),
        "periodos": after["nr_periods"] - before["nr_periods"],
        "periodos_pausados": after["nr_throttled"] - before["nr_throttled"],
    }


# Controle "Modo de energia" do Windows, que vale por cima do plano
POWER_MODES = {
    "ded574b5-45a0-4f42-8737-46345c09c238": "Melhor desempenho",
    "961cc777-2547-4f9d-8174-7d86181b8a7a": "Melhor eficiência de energia",
    "00000000-0000-0000-0000-000000000000": "Equilibrado",
}


def powershell(script: str) -> str:
    return command("powershell", "-NoProfile", "-Command", script, encoding="oem")


def power_mode() -> str:
    key = r"HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes"
    mode = powershell(f"(Get-ItemProperty '{key}').ActiveOverlayAcPowerScheme")
    return POWER_MODES.get(mode, mode or "padrão (Equilibrado)")


def environment(container: str) -> str:
    """Condições da máquina e do container, lidas no momento da execução."""
    items = [("Sistema operacional", f"{platform.system()} {platform.version()}")]
    if platform.system() == "Windows":
        items += [
            ("Processador", powershell("(Get-CimInstance Win32_Processor).Name")),
            (
                "Memória RAM (GB)",
                powershell(
                    "[math]::Round((Get-CimInstance Win32_ComputerSystem)"
                    ".TotalPhysicalMemory / 1GB)"
                ),
            ),
            ("Plano de energia", command("powercfg", "/getactivescheme", encoding="oem")),
            ("Modo de energia na tomada", power_mode()),
            (
                "Estado da bateria (2 = na tomada)",
                powershell("(Get-CimInstance Win32_Battery).BatteryStatus") or "sem bateria",
            ),
            (
                "Uso do processador antes da carga (%)",
                powershell("(Get-CimInstance Win32_Processor).LoadPercentage"),
            ),
        ]
    nano_cpus, memory = command(
        "docker",
        "inspect",
        "--format",
        "{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}",
        container,
    ).split()
    items += [
        ("Docker", command("docker", "version", "--format", "{{.Server.Version}}")),
        ("Núcleos disponíveis ao Docker", command("docker", "info", "--format", "{{.NCPU}}")),
        ("Limite de CPU do container da API", f"{int(nano_cpus) / 1e9:g}"),
        ("Limite de memória do container da API (MB)", f"{int(memory) // 1024**2}"),
        (
            "Comando da API",
            command("docker", "inspect", "--format", '{{join .Config.Cmd " "}}', container),
        ),
    ]
    return "\n".join(f"{name}: {value}" for name, value in items) + "\n"


def results_folder() -> Path:
    if len(sys.argv) > 1:
        folder = RESULTS / sys.argv[1]
    else:
        folder = RESULTS / f"{datetime.now():%Y%m%d_%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def table(header: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|---|" + "---:|" * (len(header) - 1)]
    return lines + ["| " + " | ".join(str(value) for value in row) + " |" for row in rows]


def summary(rows: list[dict]) -> str:
    """Sessões, mediana, mínimo e máximo de cada experimento."""
    lines = [
        "# Experimentos A e B",
        "",
        f"Gerado em {datetime.now():%d/%m/%Y %H:%M} por `run_experiments.py`: "
        f"{SESSIONS} sessões, {DURATION} por experimento.",
    ]
    for name, users in EXPERIMENTS.items():
        chosen = [row for row in rows if row["experimento"] == name]
        body = [[f"Sessão {row['sessao']}", *(row[key] for key, _ in METRICS)] for row in chosen]
        for title, function in (("Mediana", statistics.median), ("Mínimo", min), ("Máximo", max)):
            body.append([title, *(f"{function(r[key] for r in chosen):g}" for key, _ in METRICS)])
        lines += ["", f"## Experimento {name}: {users} usuários", ""]
        lines += table(["Execução", *(title for _, title in METRICS)], body)

    lines += ["", "## Todas as métricas", ""]
    lines += table(list(rows[0].keys()), [list(row.values()) for row in rows])
    return "\n".join(lines) + "\n"


def main() -> None:
    folder = results_folder()
    log = open(folder / "execucao.log", "a", encoding="utf-8")

    def report(text: str) -> None:
        line = f"{datetime.now():%H:%M:%S} {text}"
        print(line, flush=True)
        log.write(line + "\n")
        log.flush()

    compose("build", "api")
    rows = []
    for session in range(1, SESSIONS + 1):
        if session > 1:
            time.sleep(REST_SECONDS)
        report(f"Sessão {session}: recriando o banco e aquecendo")
        container = start_api()
        (folder / f"sessao{session}_ambiente.txt").write_text(
            environment(container), encoding="utf-8"
        )
        for name, users in EXPERIMENTS.items():
            report(f"Sessão {session}: experimento {name} ({users} usuários)")
            path = folder / f"sessao{session}_experimento_{name}_{users}usuarios"
            rows.append({"experimento": name, "sessao": session, **measure(container, users, path)})
            report(f"  {rows[-1]}")
        api_log = compose("logs", "api")
        access_lines = sum('"GET /appointments' in line for line in api_log.splitlines())
        report(f"Sessão {session}: linhas de log de acesso na API = {access_lines}")
        (folder / f"sessao{session}_api.log").write_text(api_log + "\n", encoding="utf-8")
    compose("down", "--volumes")

    write_csv(folder / "experimentos.csv", list(rows[0].keys()), [list(r.values()) for r in rows])
    (folder / "resumo.md").write_text(summary(rows), encoding="utf-8")
    report(f"Resultados em {folder.relative_to(ROOT)}")
    log.close()


if __name__ == "__main__":
    main()
