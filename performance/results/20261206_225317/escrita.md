# Experimento extra: gravação (POST /appointments)

3 execuções de 1 minuto para cada quantidade de usuários.

## 10 usuários

|  | Média (ms) | p95 (ms) | Requisições/s | Criados (201) | Ocupado (409) | Erros | Sobrepostos no banco | Gravados no banco |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Execução 1 | 17.97 | 34.0 | 31.32 | 1733 | 135 | 0 | 0 | 1733 |
| Execução 2 | 18.27 | 35.0 | 31.38 | 1747 | 126 | 0 | 0 | 1747 |
| Execução 3 | 18.62 | 36.0 | 30.82 | 1696 | 142 | 0 | 0 | 1696 |
| Mediana | 18.27 | 35 | 31.32 | 1733 | 135 | 0 | 0 | 1733 |

## 30 usuários

|  | Média (ms) | p95 (ms) | Requisições/s | Criados (201) | Ocupado (409) | Erros | Sobrepostos no banco | Gravados no banco |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Execução 1 | 33.47 | 110.0 | 89.07 | 4328 | 989 | 0 | 0 | 4328 |
| Execução 2 | 26.1 | 77.0 | 91.87 | 4418 | 1061 | 0 | 0 | 4419 |
| Execução 3 | 25.48 | 70.0 | 92.27 | 4459 | 1048 | 0 | 0 | 4459 |
| Mediana | 26.1 | 77 | 91.87 | 4418 | 1048 | 0 | 0 | 4419 |
