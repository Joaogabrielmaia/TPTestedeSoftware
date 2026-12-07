# Desafio 3: Teste de Desempenho

**Ferramenta:** Locust 2.48.0, executado em container.

- Script de carga: [performance/locustfile.py](../performance/locustfile.py)
- Execução dos experimentos: [performance/run_experiments.py](../performance/run_experiments.py)
- Resultados e evidências: [performance/results/20261206_225317](../performance/results/20261206_225317) (para cada execução: relatório HTML, CSVs, log e amostras de CPU)
- Tabelas geradas pelos scripts: [resumo.md](../performance/results/20261206_225317/resumo.md), [diagnostico.md](../performance/results/20261206_225317/diagnostico.md) e [escrita.md](../performance/results/20261206_225317/escrita.md)

## Endpoint escolhido

`GET /appointments/availability` (RF05). Foi escolhido porque:

- é o endpoint que um cliente mais repete antes de agendar;
- faz trabalho real: busca o serviço, busca os agendamentos do dia e calcula os horários livres;
- é somente leitura, então os dados não mudam durante o teste e os experimentos A e B são comparáveis.

## Condições (iguais nos dois experimentos)

| Item | Valor |
|---|---|
| Processador e memória | Intel i7-10750H, 32 GB de RAM |
| Sistema operacional | Windows 11 (versão 10.0.26300) |
| Docker | 29.10.1, com 12 núcleos lógicos disponíveis |
| Energia | Na tomada, plano "Equilibrado" com o modo de energia em **Melhor desempenho** (a máquina não oferece o plano "Alto desempenho") |
| Container da API | limite de **1 CPU** e 512 MB, 1 processo Uvicorn |
| Log de acesso do Uvicorn | **desligado** (`--no-access-log`), para o tempo medido não incluir a escrita no terminal |
| Dados | 40 agendamentos (8 em cada um dos próximos 5 dias de atendimento) |
| Requisição | serviço e data sorteados a cada chamada |
| Pausa de cada usuário | entre 0,1 e 0,5 s |
| Entrada dos usuários | todos no primeiro segundo |
| Sessões | 3 separadas; em cada uma: banco recriado, 10 s de aquecimento descartados, A (1 min) e B (1 min) |
| Erro | resposta diferente de 200, sem horários ou com mais de 10 s |

As condições são lidas da máquina no início de cada sessão e salvas junto dos resultados ([exemplo](../performance/results/20261206_225317/sessao1_ambiente.txt)). A máquina que gera a carga é a mesma que executa a API.

## Resultados

### Experimento A: 10 usuários, 1 minuto

| Execução | Tempo médio (ms) | p95 (ms) | Requisições/s | Erros |
|---|---:|---:|---:|---:|
| Sessão 1 | 5,83 | 10 | 32,59 | 0% |
| Sessão 2 | 5,87 | 11 | 32,50 | 0% |
| Sessão 3 | 5,90 | 10 | 32,45 | 0% |
| **Mediana** | **5,87** | **10** | **32,50** | **0%** |
| Mínimo e máximo | 5,83 a 5,90 | 10 a 11 | 32,45 a 32,59 | 0% |

### Experimento B: 30 usuários, 1 minuto

| Execução | Tempo médio (ms) | p95 (ms) | Requisições/s | Erros |
|---|---:|---:|---:|---:|
| Sessão 1 | 24,80 | 180 | 92,21 | 0% |
| Sessão 2 | 16,28 | 100 | 94,91 | 0% |
| Sessão 3 | 11,99 | 43 | 95,56 | 0% |
| **Mediana** | **16,28** | **100** | **94,91** | **0%** |
| Mínimo e máximo | 11,99 a 24,80 | 43 a 180 | 92,21 a 95,56 | 0% |

### Comparação (medianas)

| Métrica | A: 10 usuários | B: 30 usuários | Variação |
|---|---:|---:|---:|
| Tempo médio de resposta | 5,87 ms | 16,28 ms | 2,8 vezes |
| Percentil 95 (p95) | 10 ms | 100 ms | 10 vezes |
| Requisições por segundo | 32,50 | 94,91 | 2,9 vezes |
| Taxa de erros | 0% | 0% | sem mudança |

### Evidências (sessão 2)

**Experimento A, 10 usuários**

![Relatório do Locust com 10 usuários](../evidence/prints/locust-experimento-A.png)

**Experimento B, 30 usuários**

![Relatório do Locust com 30 usuários](../evidence/prints/locust-experimento-B.png)

## Análise

### Comparação entre 10 e 30 usuários

- **Vazão:** cresceu quase na mesma proporção dos usuários (2,9 vezes para 3 vezes). Com a pausa média de 0,3 s, 30 usuários conseguem gerar no máximo cerca de 100 requisições por segundo, e ficamos entre 92 e 96. Quem definiu a vazão foi o ritmo dos usuários, então **este teste não mede a capacidade máxima da API**.
- **Erros:** nenhum nas seis execuções.
- **Tempo de resposta:** a requisição típica não mudou (a mediana foi de 5 ms em todas as execuções de A e de B), mas uma parte das requisições de B ficou muito mais lenta. Por isso o p95 cresceu bem mais que a média. Olhar só a média esconderia o problema.

### Variação entre execuções

O experimento A se repetiu quase igual: p95 de 10 ou 11 ms. **O experimento B não:** o p95 foi de 43 a 180 ms em três sessões seguidas, na mesma máquina e nas mesmas condições.

O que isso significa:

- com 30 usuários a API trabalha em rajadas perto do limite de CPU, e pequenas diferenças (quantas requisições chegam juntas, o que mais a máquina está fazendo) mudam bastante o p95;
- por isso um número isolado do B não serve como referência. Usamos a mediana de três sessões e mostramos o intervalo;
- **quem repetir o teste deve obter outros valores.** O que esperamos que se mantenha é o comportamento: nenhum erro, vazão perto de 3 vezes a do A e p95 bem maior que o do A. Em outra máquina, ou com outros programas abertos, o B pode sair fora do intervalo acima.

Não identificamos a causa exata da diferença entre uma sessão e outra.

### Houve limitação?

Sim, no **tempo de resposta das requisições mais lentas**, ligada ao limite de CPU.

Quando um container gasta sua cota de CPU antes do fim de um período (100 ms), o Linux o pausa até o período seguinte (*throttling*). Nas sessões do B isso aconteceu em 79 a 107 dos cerca de 609 períodos. No A também houve pausas (42 a 45), em menor número. As amostras de CPU do `docker stats` são médias de um intervalo e não mostram bem essas rajadas.

Para testar se o limite é a causa, repetimos a carga de 30 usuários alternando 1 e 2 CPUs, três vezes cada ([diagnose.py](../performance/diagnose.py)):

| CPUs | Média (ms) | p95 (ms) | p99 (ms) | Requisições/s | Erros | Períodos pausados |
|---:|---:|---:|---:|---:|---:|---:|
| 1 (mediana) | 13,14 | 39 | 210 | 96,09 | 0 | 75 de 617 |
| 2 (mediana) | 6,92 | 12 | 38 | 97,54 | 0 | 0 de 613 |
| 1 (intervalo) | 12,61 a 14,40 | 31 a 50 | 210 a 230 | 94,72 a 96,15 | 0 | 74 a 77 |
| 2 (intervalo) | 6,70 a 6,93 | 11 a 12 | 33 a 40 | 96,99 a 97,62 | 0 | 0 |

Nas três execuções com 2 CPUs não houve nenhum período pausado, e o p95 ficou em 11 ou 12 ms (no experimento A, com 1 CPU, foi de 10 ou 11 ms). Os intervalos de 1 e de 2 CPUs não se cruzam em média, p95 nem p99.

## Propostas de melhoria

Em ordem de prioridade. Apenas a primeira foi medida; as demais são propostas ainda não testadas.

1. **Dar mais CPU à API** (2 CPUs): no diagnóstico, o p95 mediano caiu de 39 para 12 ms.
2. **Cache da disponibilidade** por serviço e data, invalidado ao agendar ou cancelar, para não recalcular a cada consulta.
3. **Reutilizar conexões e dados fixos:** hoje cada requisição abre uma conexão e consulta o serviço, que quase nunca muda.
4. **Vários processos Uvicorn** quando houver mais de uma CPU.
5. **PostgreSQL**, para cargas com muitas escritas: o SQLite grava um pedido por vez, mesmo no modo WAL já ativado.

## Limites do teste

- Os experimentos obrigatórios medem um único endpoint, de leitura.
- Um minuto não revela problemas que aparecem com o tempo, como vazamento de memória.
- Poucos dados no banco (40 agendamentos).
- Não foi feito um teste de estresse para achar o ponto em que começam os erros.

## Experimento extra: gravação

Os experimentos **obrigatórios** são os do `GET` acima. Este é um complemento, para ver o comportamento ao criar agendamentos (`POST /appointments`, RF02), que bloqueia o banco para escrita.

- Mesmas condições de máquina e container; banco vazio no início de cada execução; 1 minuto; 3 execuções de cada.
- Cada pedido sorteia um dia dos próximos 364 e um horário de 15 em 15 minutos, no serviço de 15 minutos ([locustfile_write.py](../performance/locustfile_write.py)).
- **Horário ocupado (409) é resposta correta**, não erro.

| Mediana de 3 execuções | A: 10 usuários | B: 30 usuários |
|---|---:|---:|
| Tempo médio (ms) | 18,27 | 26,10 |
| p95 (ms) | 35 | 77 |
| p95, mínimo e máximo (ms) | 34 a 36 | 70 a 110 |
| Requisições por segundo | 31,32 | 91,87 |
| Agendamentos criados (201) | 1733 | 4418 |
| Horário ocupado (409) | 135 | 1048 |
| Erros | 0 | 0 |
| Horários sobrepostos no banco | 0 | 0 |

Depois de cada execução o banco é conferido. **Nenhuma das seis teve dois agendamentos confirmados no mesmo horário.** Em cinco, o número de registros foi igual ao de respostas 201; em uma ([sessão 2 com 30 usuários](../performance/results/20261206_225317/escrita.md)) houve um registro a mais, provavelmente um pedido que ainda estava em andamento quando o Locust parou.

## Gravação simultânea

Outra verificação à parte: 300 agendamentos diferentes, 30 ao mesmo tempo e sem pausa entre eles, 10 rodadas ([concurrency_check.py](../performance/concurrency_check.py)).

| Configuração | Confirmados (201) | Recusados com 503 | Resultado bruto |
|---|---:|---:|---|
| Antes do modo WAL | 2999 | 1 (`database is locked`) | [antes_do_wal](../performance/results/concorrencia_gravacao_antes_do_wal_20261206_213636.txt) |
| Com modo WAL | 3000 | 0 | [depois_do_wal](../performance/results/concorrencia_gravacao_depois_do_wal_20261206_214019.txt) |
| Código final | 3000 | 0 | [codigo_final](../performance/results/concorrencia_gravacao_codigo_final_20261206_231911.txt) |

A falha era rara, então pedidos sem erro não provam que ela acabou. O limite continua existindo: o SQLite grava um pedido por vez, e quem esperar mais de 5 s na fila recebe 503.

## Como reproduzir

```bash
python performance/run_experiments.py        # cerca de 9 minutos
python performance/diagnose.py               # cerca de 9 minutos
python performance/run_write_experiment.py   # cerca de 9 minutos
```

Cada script cria uma pasta com data e hora em `performance/results/`.

Para acompanhar ao vivo (usado no vídeo):

```bash
docker compose -f docker-compose.yml -f performance/docker-compose.load.yml --profile performance up --build
# abrir http://localhost:8089, informar 10 (ou 30) usuários, ramp up igual e tempo de 1m
```
