# Checklist do enunciado

Cada item exigido e onde ele está no repositório.

## Sistema

| Exigência | Situação | Onde |
|---|---|---|
| API REST | Feito | [app/main.py](../app/main.py) |
| Persistência dos dados | Feito (SQLite em volume Docker) | [app/database.py](../app/database.py), [docker-compose.yml](../docker-compose.yml) |
| Funcionalidades escolhidas | RF01 a RF05 | [requisitos-e-regras.md](requisitos-e-regras.md), [app/services.py](../app/services.py) |
| Regras adaptadas ou complementadas documentadas | RN01 a RN14 | [requisitos-e-regras.md](requisitos-e-regras.md) |
| Demonstração por Swagger ou Postman | Swagger em `/docs` | [print](../evidence/prints/swagger.png) |
| Interface gráfica (não exigida) | Feito, em `/` | [app/static](../app/static), [print](../evidence/prints/interface-agendamento.png) |
| Docker (recomendado) | Feito | [Dockerfile](../Dockerfile), [docker-compose.yml](../docker-compose.yml) |

## Desafio 1: BDD

| Exigência | Situação | Onde |
|---|---|---|
| Pelo menos 3 cenários automatizados | 16 cenários (19 execuções) | [tests/bdd/features](../tests/bdd/features) |
| Cenário de sucesso | C01, C06, C09, C10, C11 | [agendamento](../tests/bdd/features/agendamento.feature), [cancelamento](../tests/bdd/features/cancelamento.feature), [consultas](../tests/bdd/features/consultas.feature) |
| Cenário de falha | C02 a C05, C07, C08 e C12 a C16 | idem |
| Cenário com regra de negócio | C02 a C08 e C11 a C16 | idem |
| Estrutura Dado, Quando, Então | Feito | arquivos `.feature` |
| Descrição dos cenários | Feito | [bdd.md](bdd.md) |
| Código dos testes | Feito | [tests/bdd/test_bdd.py](../tests/bdd/test_bdd.py) |
| Evidências | Feito | [execução](../evidence/bdd/execucao_20261207_013518.txt), [relatório](../evidence/bdd/relatorio_20261207_013518.html), [print](../evidence/prints/relatorio-bdd.png) |

## Desafio 2: Fault Injection

| Exigência | Situação | Onde |
|---|---|---|
| Pelo menos 2 cenários, com falhas distintas | 8 (FI01 a FI08) | [test_fault_injection.py](../tests/fault_injection/test_fault_injection.py) |
| Funcionalidade e ponto identificados | Feito | [fault-injection.md](fault-injection.md) |
| Falha definida | Feito | idem |
| Comportamento esperado descrito | Feito | idem |
| Teste implementado e executado | Feito | [execução](../evidence/fault-injection/execucao_20261207_013518.txt), [relatório](../evidence/fault-injection/relatorio_20261207_013518.html), [print](../evidence/prints/relatorio-fault-injection.png) |
| Resposta e consistência dos dados verificadas | Feito em todos | testes |
| Análise e melhorias | Feito por cenário | [fault-injection.md](fault-injection.md) |

## Desafio 3: Desempenho

| Exigência | Situação | Onde |
|---|---|---|
| Endpoint implementado | `GET /appointments/availability` | [desempenho.md](desempenho.md) |
| Experimento A: 10 usuários, 1 minuto | Feito (3 sessões) | [resumo.md](../performance/results/20261206_225317/resumo.md) |
| Experimento B: 30 usuários, 1 minuto | Feito (3 sessões) | idem |
| Mesmo endpoint e condições equivalentes | Feito | [desempenho.md](desempenho.md), [ambiente](../performance/results/20261206_225317/sessao1_ambiente.txt) |
| Tempo médio, p95, RPS e taxa de erros | Feito | [resumo.md](../performance/results/20261206_225317/resumo.md) |
| Apresentação dos resultados | Feito | [desempenho.md](desempenho.md) |
| Comparação 10 x 30 | Feito | idem |
| Aumento de tempo e de erros identificado | Feito | idem |
| Análise de limitações | Feito, com diagnóstico de CPU | [diagnostico.md](../performance/results/20261206_225317/diagnostico.md) |
| Propostas de melhoria | Feito | [desempenho.md](desempenho.md) |
| Scripts | Feito | [locustfile.py](../performance/locustfile.py), [run_experiments.py](../performance/run_experiments.py) |
| Evidências | Relatórios HTML, CSVs, logs e prints | [performance/results/20261206_225317](../performance/results/20261206_225317), [evidence/prints](../evidence/prints) |
| Experimento extra de gravação (opcional) | Feito | [escrita.md](../performance/results/20261206_225317/escrita.md) |

## Entrega

| Exigência | Situação | Onde |
|---|---|---|
| Código-fonte, documentação, regras, testes, scripts, resultados e evidências no repositório | Feito | |
| Instruções de instalação, configuração e execução | Feito | [README.md](../README.md) |
| Vídeo demonstrativo | Feito | [Google Drive](https://drive.google.com/file/d/1d1hsiABUx-CqfpDExufizGxrHI63xf6V/view?usp=sharing), [cópia no repositório](video-apresentacao.mp4) |
| Relatório em PDF (não exigido) | Feito | [relatorio-final.pdf](relatorio-final.pdf) |
| Slides do vídeo (não exigido) | Feito | [slides-apresentacao.pdf](slides-apresentacao.pdf) |
| Nomes da equipe | Feito | seção "Equipe" do [README.md](../README.md) |
| Commit e push | Feito | |
