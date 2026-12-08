# AgendaFácil

API REST de agendamentos para uma barbearia, desenvolvida como Trabalho Final da disciplina de Teste de Software. O foco é avaliar a aplicação com **BDD**, **Fault Injection** e **Teste de Desempenho**.

## 🎥 Vídeo demonstrativo

**[Assistir ao vídeo (13 min)](https://drive.google.com/file/d/1d1hsiABUx-CqfpDExufizGxrHI63xf6V/view?usp=sharing)**, com a aplicação e os testes em execução. Há também uma cópia em [docs/video-apresentacao.mp4](docs/video-apresentacao.mp4).

| Parte | Começa em |
|---|---|
| Sistema, regras, tecnologias e demonstração | 0:00 |
| BDD | 3:16 |
| Fault Injection | 5:28 |
| Teste de desempenho | 8:22 |
| Conclusão: aprendizados, limitações e melhorias | 12:36 |

## Resultados em resumo

- **Testes automatizados:** 176 aprovados (19 execuções de BDD, 8 de Fault Injection e 149 de API).
- **Desempenho**, em `GET /appointments/availability` (mediana de 3 sessões de 1 minuto):

| Experimento | Tempo médio | p95 | Requisições por segundo | Erros |
|---|---|---|---|---|
| A: 10 usuários | 5,87 ms | 10 ms | 32,50 | 0% |
| B: 30 usuários | 16,28 ms | 100 ms | 94,91 | 0% |

Para rodar, com o Docker Desktop aberto: veja [Executar com Docker](#executar-com-docker-recomendado).

## O que o sistema faz

Barbearia com um profissional, de segunda a sábado, das 08:00 às 18:00. O uso é pela interface web ou pelo Swagger.

| Funcionalidade | Endpoint |
|---|---|
| RF01: consultar serviços | `GET /services` |
| RF02: realizar agendamento | `POST /appointments` |
| RF03: consultar agendamentos | `GET /appointments` e `GET /appointments/{appointment_id}` |
| RF04: cancelar agendamento | `PATCH /appointments/{appointment_id}/cancel` |
| RF05: verificar horários livres | `GET /appointments/availability` |

Há também `GET /health`, para saber se a API está no ar. As 14 regras de negócio estão em [docs/requisitos-e-regras.md](docs/requisitos-e-regras.md).

## Interface web

Em http://localhost:8000 há uma página para escolher o serviço, ver os horários livres, agendar, consultar e cancelar. Ela usa os mesmos endpoints do Swagger e mostra, embaixo, o que enviou e recebeu. As regras de negócio ficam só na API. O enunciado não exige interface gráfica: é um extra.

**Agendamento confirmado**

<img src="evidence/prints/interface-agendamento.png" alt="Interface com um agendamento confirmado e a agenda do dia" width="800">

**Horário em conflito é recusado**

<img src="evidence/prints/interface-conflito.png" alt="Interface mostrando a recusa de um horário já ocupado" width="800">

## Tecnologias

| Camada | Tecnologia |
|---|---|
| API | Python 3.13 e FastAPI |
| Persistência | SQLite |
| Documentação da API | Swagger (gerado pelo FastAPI) |
| Interface web | HTML, CSS e JavaScript, sem bibliotecas |
| BDD | pytest-bdd |
| Fault Injection | pytest (`monkeypatch`) e bloqueio real do SQLite |
| Desempenho | Locust |
| Ambiente | Docker e Docker Compose |

## Equipe

| Nome | GitHub |
|---|---|
| João Gabriel Maia | [@Joaogabrielmaia](https://github.com/Joaogabrielmaia) |
| João Vitor Santana Lopes | [@JoaoSantanaLopes](https://github.com/JoaoSantanaLopes) |
| João Vitor Tolentino | [@tolentino77](https://github.com/tolentino77) |
| Lucas Resende | [@lucasrsnd](https://github.com/lucasrsnd) |
| Pedro Maia | [@PedroMaia312](https://github.com/PedroMaia312) |

## Documentação

| Assunto | Arquivo |
|---|---|
| **Relatório final (PDF, modelo SBC)** | [docs/relatorio-final.pdf](docs/relatorio-final.pdf) |
| **Vídeo demonstrativo** (13 min) | [Google Drive](https://drive.google.com/file/d/1d1hsiABUx-CqfpDExufizGxrHI63xf6V/view?usp=sharing) e [docs/video-apresentacao.mp4](docs/video-apresentacao.mp4) |
| Slides da apresentação em vídeo (PDF) | [docs/slides-apresentacao.pdf](docs/slides-apresentacao.pdf) |
| Checklist do enunciado (onde está cada item) | [docs/checklist.md](docs/checklist.md) |
| Funcionalidades, regras de negócio e decisões | [docs/requisitos-e-regras.md](docs/requisitos-e-regras.md) |
| Desafio 1: BDD | [docs/bdd.md](docs/bdd.md) |
| Desafio 2: Fault Injection | [docs/fault-injection.md](docs/fault-injection.md) |
| Desafio 3: Desempenho | [docs/desempenho.md](docs/desempenho.md) |
| Evidências de execução | [evidence](evidence) e [performance/results](performance/results) |

Os relatórios `.html` precisam ser baixados e abertos no navegador (o GitHub mostra apenas o código deles).

![Swagger da API AgendaFácil](evidence/prints/swagger.png)

## Testes em execução

**BDD:** 16 cenários, 19 execuções.

<img src="evidence/prints/relatorio-bdd.png" alt="Relatório com os 19 testes BDD aprovados" width="800">

**Fault Injection:** 8 cenários.

<img src="evidence/prints/relatorio-fault-injection.png" alt="Relatório com os 8 testes de Fault Injection aprovados" width="800">

**Desempenho:** relatório do Locust de uma das execuções com 30 usuários. Os números comparados nos documentos são a mediana de 3 sessões.

<img src="evidence/prints/locust-experimento-B.png" alt="Relatório do Locust com 30 usuários, sem falhas" width="800">

## Executar com Docker (recomendado)

Pré-requisito: Docker Desktop aberto.

```bash
git clone https://github.com/Joaogabrielmaia/TPTestedeSoftware.git
cd TPTestedeSoftware
docker compose up --build
```

- Interface web: http://localhost:8000
- Swagger: http://localhost:8000/docs (a página do Swagger baixa os arquivos visuais de um CDN, então **precisa de internet**; a API em si funciona sem)
- Parar: `Ctrl+C`. Os dados ficam salvos no volume; para apagá-los, `docker compose down --volumes`.

### Testes automatizados

```bash
docker compose --profile tests run --rm --build tests
```

Executa BDD, Fault Injection e testes de API e grava em `evidence/` arquivos novos, com data e hora no nome. Os entregues e citados nos documentos são os de `20261207_013518`.

### Testes de desempenho

Precisam também de Python instalado na máquina (os scripts usam só a biblioteca padrão) e da porta 8000 livre.

| Script | O que faz | Duração |
|---|---|---|
| `python performance/run_experiments.py` | Experimentos obrigatórios A (10 usuários) e B (30), em 3 sessões | cerca de 9 minutos |
| `python performance/diagnose.py` | Repete o B com 1 e com 2 CPUs, para ver se o limite de CPU explica a lentidão | cerca de 9 minutos |
| `python performance/run_write_experiment.py` | Experimento extra: criação de agendamentos com 10 e 30 usuários | cerca de 9 minutos |
| `python performance/concurrency_check.py <rotulo>` | 3000 gravações simultâneas, para procurar erros de banco ocupado | cerca de 3 minutos |

Os resultados vão para `performance/results/`. Atenção: os scripts apagam o volume do banco antes de cada execução.

## Executar sem Docker

Pré-requisito: Python 3.13 ou mais recente.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux e macOS
python -m pip install -r requirements-dev.lock
python -m uvicorn app.main:app --reload
```

Testes:

```bash
python -m pytest                                            # todos
python -m pytest tests/bdd -vv --gherkin-terminal-reporter  # BDD
python -m pytest tests/fault_injection -v --log-cli-level=WARNING
python scripts/generate_evidence.py                 # gera as evidências
```

Estilo do código ([ruff](https://docs.astral.sh/ruff/), configurado em [ruff.toml](ruff.toml)):

```bash
python -m ruff check .            # aponta problemas
python -m ruff format --check .   # confere a formatação
```

## Exemplo de uso

No Swagger, em `POST /appointments`, clique em *Try it out*. O exemplo já vem preenchido com uma data válida (calculada pela API: uma semana à frente, de segunda a sábado). **Use a data que o Swagger preencher** e não copie a daqui, que só mostra o formato:

```json
{
  "client_name": "Maria Silva",
  "client_phone": "31999990000",
  "service_id": 1,
  "date": "AAAA-MM-DD",
  "time": "10:00"
}
```

Enviar o mesmo pedido de novo retorna `409 TIME_UNAVAILABLE`.

## Variáveis de ambiente

| Variável | Padrão | Uso |
|---|---|---|
| `DATABASE_PATH` | `data/agendafacil.db` | Arquivo do SQLite |
| `DATABASE_TIMEOUT` | `5` | Segundos de espera por um bloqueio |
| `APP_TIMEZONE` | `America/Sao_Paulo` | Fuso da barbearia |

No Docker, os três containers também recebem `TZ=America/Sao_Paulo`, para que logs e relatórios saiam no mesmo fuso.

## Estrutura

```
requirements*.txt   dependências diretas
requirements*.lock  versões exatas de tudo (usadas na instalação)
app/            código da API
app/static/     interface web
tests/bdd/      cenários Gherkin e passos
tests/fault_injection/
tests/api/      testes complementares das regras e de concorrência
performance/    scripts e resultados do Locust
scripts/        geração das evidências
evidence/       saídas das execuções
docs/           documentação
```

## Principais conclusões

- As regras de negócio se mantiveram nos cenários testados, inclusive com 20 pedidos simultâneos para o mesmo horário.
- Falhas antes do `COMMIT` não deixam dados parciais. Uma falha **depois** dele grava o agendamento e responde erro; para o cliente poder repetir sem prejuízo, implementamos a chave de idempotência (`Idempotency-Key`).
- Com 10 e 30 usuários não houve erros. O p95 (mediana de 3 sessões) subiu de 10 para 100 ms. Com 30 usuários ele variou de 43 a 180 ms entre as sessões; repetindo a carga com 2 CPUs, ficou em 11 ou 12 ms. Detalhes em [docs/desempenho.md](docs/desempenho.md).

## Limitações e próximos passos

- **Limitações:** não há login; o SQLite grava um pedido de cada vez; as cargas foram curtas, com poucos dados e sem teste de estresse; a variação do p95 no experimento B não teve a causa identificada.
- **Próximos passos:** autenticação, PostgreSQL, monitoramento, backups e testes mais longos até achar o limite da aplicação.
