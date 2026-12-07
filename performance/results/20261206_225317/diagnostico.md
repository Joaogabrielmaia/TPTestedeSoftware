# Diagnóstico: limite de CPU com 30 usuários

3 execuções de 1 minuto para cada limite, alternando 1 e 2 CPUs.

| Limite | Média (ms) | p95 (ms) | p99 (ms) | Requisições/s | Falhas | Períodos pausados | Períodos |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 CPU, execução 1 | 12.61 | 31.0 | 210.0 | 96.15 | 0 | 75 | 616 |
| 1 CPU, execução 2 | 13.14 | 39.0 | 210.0 | 94.72 | 0 | 77 | 617 |
| 1 CPU, execução 3 | 14.4 | 50.0 | 230.0 | 96.09 | 0 | 74 | 617 |
| **1 CPU, mediana** | 13.14 | 39 | 210 | 96.09 | 0 | 75 | 617 |
| 2 CPU, execução 1 | 6.7 | 11.0 | 33.0 | 97.62 | 0 | 0 | 613 |
| 2 CPU, execução 2 | 6.92 | 12.0 | 40.0 | 96.99 | 0 | 0 | 614 |
| 2 CPU, execução 3 | 6.93 | 12.0 | 38.0 | 97.54 | 0 | 0 | 609 |
| **2 CPU, mediana** | 6.92 | 12 | 38 | 97.54 | 0 | 0 | 613 |
