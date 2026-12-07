# Funcionalidades e regras de negócio

## Escopo

O AgendaFácil foi aplicado a uma **barbearia com um único profissional**. Todos os requisitos do catálogo foram implementados (RF01 a RF05), porque cada um é usado em pelo menos um dos três desafios.

| Requisito | Funcionalidade | Endpoint |
|---|---|---|
| RF01 | Consultar serviços (nome, descrição, preço e duração) | `GET /services` |
| RF02 | Realizar agendamento | `POST /appointments` |
| RF03 | Consultar agendamentos | `GET /appointments` e `GET /appointments/{id}` |
| RF04 | Cancelar agendamento | `PATCH /appointments/{id}/cancel` |
| RF05 | Verificar disponibilidade | `GET /appointments/availability` |

Há também o `GET /health`, usado pelo Docker para saber se a API está pronta.

## Serviços cadastrados

| id | Serviço | Preço | Duração |
|---|---|---:|---:|
| 1 | Corte masculino | R$ 40,00 | 30 min |
| 2 | Barba | R$ 30,00 | 30 min |
| 3 | Corte e barba | R$ 65,00 | 60 min |
| 4 | Sobrancelha | R$ 15,00 | 15 min |
| 5 | Coloração | R$ 90,00 | 90 min |

## Regras de negócio

| Regra | Descrição | Resposta quando violada | Onde está no código |
|---|---|---|---|
| RN01 | Todo agendamento tem nome e telefone. Nome: 2 a 100 caracteres, com pelo menos 2 letras; caracteres de controle e invisíveis são removidos. Telefone: somente números, 10 ou 11 dígitos, DDD de 11 a 99, sem repetir um único dígito | 422 `VALIDATION_ERROR` | `app/schemas.py` |
| RN02 | Só serviços cadastrados podem ser agendados | 404 `SERVICE_NOT_FOUND` | `app/services.py` |
| RN03 | Não há agendamento em data ou horário passado: o início precisa ser depois do momento atual (o horário exatamente igual ao atual é recusado, e a disponibilidade de hoje só mostra horários futuros). A consulta de disponibilidade para uma data passada também é recusada | 422 `PAST_DATE` | `app/services.py` |
| RN04 | Dois agendamentos ativos não se sobrepõem, considerando a duração | 409 `TIME_UNAVAILABLE` | `app/services.py` e `app/repository.py` |
| RN05 | Só agendamento existente e não cancelado pode ser cancelado | 404 `APPOINTMENT_NOT_FOUND` ou 409 `ALREADY_CANCELLED` | `app/services.py` |
| RN06 | Cancelar libera o horário | (efeito) | `app/repository.py` |
| RN07 | O agendamento só é confirmado após todas as validações | nada é gravado | `app/services.py` e `app/database.py` |
| RN08 (da equipe) | Atendimento de segunda a sábado, das 08:00 às 18:00; o serviço precisa terminar até as 18:00. Aos domingos, agendar e consultar a disponibilidade têm a mesma recusa | 422 `CLOSED_DAY` (domingo) ou `OUTSIDE_BUSINESS_HOURS` (fora do horário) | `app/services.py` |
| RN09 (da equipe) | O horário começa em múltiplos de 15 minutos | 422 `INVALID_TIME_STEP` | `app/services.py` |
| RN10 (da equipe) | Um agendamento só pode ser cancelado antes do início do atendimento; na hora marcada já não pode | 422 `CANCELLATION_TOO_LATE` | `app/services.py` |
| RN11 (da equipe) | Agendamento e consulta de disponibilidade com no máximo 365 dias de antecedência, contados pela data (o 365º dia ainda vale) | 422 `TOO_FAR_AHEAD` | `app/services.py` |
| RN12 (da equipe) | A entrada precisa ter os tipos e formatos documentados: `service_id` é número inteiro (não vale `"1"`, `1.0` nem `true`), `date` é texto `AAAA-MM-DD` (também nos filtros das consultas), `time` é texto `HH:MM` e não são aceitos campos além dos documentados | 422 `VALIDATION_ERROR`, informando o campo | `app/schemas.py` |
| RN13 (da equipe) | A listagem de agendamentos devolve até 100 itens por padrão, em ordem de horário; `limit` aceita de 1 a 500 e `offset` pula itens | 422 `VALIDATION_ERROR` fora desses limites | `app/main.py` |
| RN14 (da equipe) | O pedido de agendamento aceita o cabeçalho opcional `Idempotency-Key` (1 a 100 caracteres). Repetir o mesmo pedido com a mesma chave devolve 201 com o agendamento já criado (na situação atual dele), sem duplicar. Pedido recusado não gasta a chave. As chaves não expiram | 422 `IDEMPOTENCY_KEY_REUSED` se a chave vier com um pedido diferente | `app/services.py` e `app/database.py` |

## Decisões tomadas

- **Contato do cliente:** telefone, enviado somente com números (ex.: `31999990000`). A formatação `(31) 99999-0000` fica por conta de quem exibe o dado.
- **Status:** `CONFIRMED` (ativo) e `CANCELLED`. O cancelamento não apaga o registro, para manter o histórico.
- **Conflito:** os intervalos são `[início, fim)`. Um atendimento que termina às 10:00 não conflita com outro que começa às 10:00.
- **Concorrência:** a verificação de conflito e a gravação ficam na mesma transação, aberta com `BEGIN IMMEDIATE`. O teste `test_rn04_apenas_um_de_vinte_pedidos_simultaneos_e_confirmado` dispara 20 pedidos ao mesmo tempo e confirma exatamente um.
- **Banco:** SQLite em modo WAL (consultas não esperam a gravação em andamento). Só há uma gravação por vez; um pedido espera até 5 s na fila e depois recebe 503.
- **Fuso horário:** `America/Sao_Paulo`.
- **Formato de erro:** sempre `{"error": {"code": "...", "message": "..."}}`, inclusive nos erros que não são de negócio: rota inexistente (404 `ROUTE_NOT_FOUND`), método não permitido (405 `METHOD_NOT_ALLOWED`, com o cabeçalho `Allow`) e corpo que não pode ser lido (400 `INVALID_BODY`). Um JSON mal escrito responde 422 `VALIDATION_ERROR` com a mensagem "O corpo da requisição não é um JSON válido."
- **Falhas internas:** banco ocupado responde 503 `DATABASE_UNAVAILABLE` com `Retry-After`; qualquer outra falha responde 500 `INTERNAL_ERROR`. O detalhe técnico fica só no log.

## Fora do escopo

Autenticação, pagamento e notificações (não obrigatórios no enunciado). Como não há autenticação, qualquer pessoa pode consultar e cancelar agendamentos: a API não está pronta para uso público.

## Interface web (extra)

A interface gráfica não é obrigatória. Incluímos uma página em `/` (`app/static/`), em HTML, CSS e JavaScript sem bibliotecas, para RF01 a RF05. Ela só chama os endpoints da API e mostra as respostas: nenhuma regra de negócio é repetida no navegador. O nome do cliente é exibido sempre como texto, nunca como HTML. Ao repetir um pedido que ficou sem resposta, envia a mesma `Idempotency-Key` (RN14). Os testes dela estão em [tests/api/test_interface.py](../tests/api/test_interface.py).

## Arquitetura

```
app/main.py        rotas HTTP e tratamento de erros
app/services.py    regras de negócio
app/repository.py  comandos SQL
app/database.py    conexão, transações e esquema do SQLite
app/schemas.py     formatos de entrada e saída
app/errors.py      erros de negócio
app/config.py      horários de atendimento e configurações
```
