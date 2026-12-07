# Desafio 1: BDD

**Ferramenta:** pytest-bdd, com cenários em Gherkin em português (`Dado`, `Quando`, `Então`).

- Cenários: [tests/bdd/features](../tests/bdd/features)
- Automação dos passos: [tests/bdd/test_bdd.py](../tests/bdd/test_bdd.py)
- Evidências: [execucao_20261207_013518.txt](../evidence/bdd/execucao_20261207_013518.txt) e [relatorio_20261207_013518.html](../evidence/bdd/relatorio_20261207_013518.html)

## Cenários implementados

São 16 cenários (o C05 roda com quatro exemplos, totalizando 19 execuções). O enunciado pede no mínimo três.

| Cenário | Descrição | Sucesso | Falha | Regra de negócio |
|---|---|:---:|:---:|:---:|
| C01 | Agendamento realizado com sucesso | ✔ | | |
| C02 | Impedir sobreposição com agendamento ativo (RN04) | | ✔ | ✔ |
| C03 | Impedir data passada (RN03) | | ✔ | ✔ |
| C04 | Impedir serviço não cadastrado (RN02) | | ✔ | ✔ |
| C05 | Exigir nome e contato válidos (RN01) | | ✔ | ✔ |
| C06 | Cancelamento libera o horário (RN06) | ✔ | | ✔ |
| C07 | Impedir cancelamento repetido (RN05) | | ✔ | ✔ |
| C08 | Impedir cancelamento de inexistente (RN05) | | ✔ | ✔ |
| C09 | Consultar serviços (RF01) | ✔ | | |
| C10 | Consultar agendamentos (RF03) | ✔ | | |
| C11 | Disponibilidade considera a duração (RF05, RN04) | ✔ | | ✔ |
| C12 | Impedir horário de hoje que já passou (RN03) | | ✔ | ✔ |
| C13 | Impedir cancelamento de atendimento que já começou (RN10) | | ✔ | ✔ |
| C14 | Impedir atendimento que terminaria depois do fechamento (RN08) | | ✔ | ✔ |
| C15 | Impedir agendamento aos domingos (RN08) | | ✔ | ✔ |
| C16 | Impedir horário fora do intervalo de 15 minutos (RN09) | | ✔ | ✔ |

## Exemplo

```gherkin
Cenário: C02 - Impedir agendamento que se sobrepõe a outro ativo (RN04)
  Dado que existe o serviço "Corte e barba" cadastrado com duração de 60 minutos
  E que existe um agendamento ativo às "10:00"
  Quando o cliente "João Souza" solicita um agendamento para as "10:30"
  Então o sistema deve recusar e informar que o horário não está disponível
  E deve existir apenas 1 agendamento registrado
  E o agendamento de "Maria Silva" às "10:00" deve estar registrado como confirmado
```

O horário pedido (10:30) é diferente do já ocupado (10:00). O cenário só passa se o sistema considerar a duração do serviço, e não apenas comparar horários iguais.

## Evidência da execução

![Relatório dos cenários BDD aprovados](../evidence/prints/relatorio-bdd.png)

## Como os testes são isolados

- Cada cenário usa um banco SQLite novo, criado em pasta temporária.
- As datas são calculadas a partir do dia da execução (próximo dia útil daqui a uma semana), para os testes não deixarem de funcionar com o tempo.
- Os passos usam a API por HTTP. O estado final é conferido direto no banco.
- O Gherkin usa só a linguagem do negócio. Em [test_bdd.py](../tests/bdd/test_bdd.py), cada frase de recusa é ligada ao status HTTP, ao código e à mensagem exatos esperados.

## Como executar

```bash
python -m pytest tests/bdd -vv --gherkin-terminal-reporter
```

Para rodar só um tipo de cenário: `python -m pytest tests/bdd -m sucesso`, `-m falha` ou `-m regra_de_negocio`.
