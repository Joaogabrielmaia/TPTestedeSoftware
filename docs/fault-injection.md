# Desafio 2: Fault Injection

**Técnica:** o `monkeypatch` do pytest substitui, durante o teste, uma função da aplicação por outra que falha ou demora. No FI07 só o comando `COMMIT` da conexão falha. O FI05 não usa substituição: ele bloqueia o arquivo do banco de verdade.

- Testes: [tests/fault_injection/test_fault_injection.py](../tests/fault_injection/test_fault_injection.py)
- Evidências: [execucao_20261206_234342.txt](../evidence/fault-injection/execucao_20261206_234342.txt) (mostra a falha injetada, o log da aplicação, a resposta e o estado do banco) e [relatorio_20261206_234342.html](../evidence/fault-injection/relatorio_20261206_234342.html)
- Executar: `python -m pytest tests/fault_injection -v --log-cli-level=WARNING`

## Visão geral

| Cenário | Funcionalidade | Ponto de injeção | Falha | Resultado |
|---|---|---|---|---|
| FI01 | RF02 Agendar | `repository.insert_appointment` | Erro de disco ao gravar | 500, nada gravado |
| FI02 | RF02 Agendar | `repository.get_appointment` (após o INSERT) | Exceção antes do COMMIT | 500, INSERT desfeito |
| FI03 | RF04 Cancelar | `repository.mark_cancelled` (após o UPDATE) | Disco cheio antes do COMMIT | 500, continua confirmado |
| FI04 | RF05 / RN04 | `repository.find_active_between` | Banco corrompido na verificação de conflito | 500, não agenda |
| FI05 | RF01, RF02 | Arquivo do SQLite | Bloqueio exclusivo por outro processo | Escrita 503, consultas 200, recupera sozinho |
| FI06 | RF02 Agendar | `services.to_appointment` (após o COMMIT) | Exceção ao montar a resposta | 500; a repetição com a mesma chave devolve o agendamento |
| FI07 | RF02 Agendar | Comando `COMMIT` | Erro de disco ao confirmar | 500, nada gravado |
| FI08 | RF02 Agendar | `repository.find_active_between` (dentro da transação) | Lentidão acima do tempo limite | Quem espera recebe 503; sem agendamento duplo |

![Relatório dos cenários de Fault Injection aprovados](../evidence/prints/relatorio-fault-injection.png)

## Como a aplicação se protege

1. **Transação:** toda escrita acontece dentro de `database.transaction()`. Qualquer exceção provoca `ROLLBACK`.
2. **Banco ocupado** (`database is locked`): passa sozinho, então vira `503 DATABASE_UNAVAILABLE` com o cabeçalho `Retry-After: 5`.
3. **Qualquer outro erro**, do banco (disco, arquivo corrompido, integridade) ou da aplicação: vira `500 INTERNAL_ERROR`, sem sugerir nova tentativa.
4. Nos dois casos o detalhe técnico vai para o log do servidor, e não para o cliente.

### Por que o `rollback()` está escrito, se o SQLite já desfaria

O SQLite descarta a transação quando a conexão é fechada sem `COMMIT`, e `transaction()` sempre fecha a conexão. Por isso, apagar a linha `connection.rollback()` não muda o resultado de nenhum teste. Ela foi mantida de propósito: deixa a intenção explícita, libera a fila de escrita antes do fechamento e continua correta se um dia as conexões forem reaproveitadas (um *pool*), situação em que fechar deixaria de desfazer a transação.

## FI01: falha ao persistir o agendamento

1. **Funcionalidade e ponto:** RF02, no comando que insere o agendamento.
2. **Falha:** `sqlite3.OperationalError("disk I/O error")`.
3. **Esperado:** erro interno sem detalhe técnico, nenhum agendamento criado e horário ainda livre.
4. **Teste:** `test_fi01_excecao_ao_persistir_o_agendamento`.
5. **Observado:** HTTP 500, 0 registros no banco, 10:00 continua disponível. Removida a falha, o mesmo pedido é aceito (201). O texto do erro interno não aparece na resposta.
6. **Análise e melhorias:** comportamento adequado. Numa primeira versão qualquer erro do banco respondia 503 "tente novamente", inclusive os permanentes; agora só o banco ocupado sugere repetir. Faltam métricas e alerta para a quantidade de respostas 500 e 503.

## FI02: falha entre o INSERT e o COMMIT

1. **Funcionalidade e ponto:** RF02, na leitura do registro recém-inserido, ainda dentro da transação.
2. **Falha:** `RuntimeError`, um erro que não vem do banco (como um defeito de programação).
3. **Esperado:** a gravação parcial é desfeita (RN07: sem confirmação, não há agendamento).
4. **Teste:** `test_fi02_falha_depois_do_insert_e_antes_do_commit`.
5. **Observado:** no momento da falha havia 1 linha dentro da transação; depois da resposta 500 há 0. O horário continua livre.
6. **Análise e melhorias:** a atomicidade funciona também para erros que não são do SQLite. Melhoria: incluir um identificador da requisição na resposta e no log, para o suporte localizar o erro.

## FI03: falha ao cancelar

1. **Funcionalidade e ponto:** RF04, depois do `UPDATE` do status e antes do `COMMIT`.
2. **Falha:** `sqlite3.OperationalError("database or disk is full")`.
3. **Esperado:** o agendamento permanece ativo e o horário não é liberado (RN06 só vale para cancelamento concluído). O teste confere que o `UPDATE` valeu dentro da transação antes da falha.
4. **Teste:** `test_fi03_falha_ao_atualizar_o_status_no_cancelamento`.
5. **Observado:** dentro da transação o status era `CANCELLED`; depois da falha, HTTP 500; status `CONFIRMED`; `cancelled_at` vazio; 10:00 continua ocupado e um novo pedido recebe 409. Removida a falha, o cancelamento funciona.
6. **Análise e melhorias:** não há estado intermediário. O cliente precisa repetir o cancelamento; a interface que consumir a API deve deixar claro que ele não foi feito.

## FI04: falha na verificação de conflito

1. **Funcionalidade e ponto:** RF05 usado pelo RF02, na consulta de sobreposição (RN04).
2. **Falha:** `sqlite3.DatabaseError("database disk image is malformed")`.
3. **Esperado:** sem conseguir verificar, o sistema deve recusar. Confirmar "no escuro" poderia gerar dois clientes no mesmo horário.
4. **Teste:** `test_fi04_falha_na_verificacao_de_conflito`.
5. **Observado:** HTTP 500, sem `Retry-After`, e o banco continua com apenas o agendamento original.
6. **Análise e melhorias:** o sistema falha de forma segura e não convida o cliente a repetir, já que um banco corrompido não se resolve sozinho. Melhorias: gerar alerta e manter cópias de segurança.

## FI05: banco bloqueado por outro processo

1. **Funcionalidade e ponto:** acesso ao SQLite em leitura (`/services`, `/health`) e escrita (`/appointments`).
2. **Falha:** outra conexão executa `BEGIN EXCLUSIVE` e mantém o bloqueio (sem mock).
3. **Esperado:** a gravação desiste após o tempo limite com 503, sem travar; as consultas continuam respondendo; tudo volta ao normal quando o bloqueio termina.
4. **Teste:** `test_fi05_banco_bloqueado_por_outro_processo` (tempo limite reduzido para 0,5 s no teste; o padrão é 5 s).
5. **Observado:** a gravação responde 503 e nada é salvo; `/services` e `/health` respondem 200; após liberar o bloqueio, o agendamento funciona sem reiniciar.
6. **Análise e melhorias:** numa primeira versão, os três endpoints respondiam 503. Ativamos o modo WAL do SQLite e as consultas deixaram de depender da escrita. A gravação ainda fica presa por até 5 s, e muitas gravações presas ocupariam as threads de atendimento. Melhorias: tempo limite menor ou um banco servidor, como PostgreSQL.

## FI06: falha depois do COMMIT

1. **Funcionalidade e ponto:** RF02, na montagem da resposta, depois que a transação já foi confirmada.
2. **Falha:** `RuntimeError`.
3. **Esperado:** o cliente consegue repetir o pedido sem prejuízo e recupera o agendamento que já foi gravado, sem criar outro.
4. **Teste:** `test_fi06_falha_depois_do_commit_perde_a_resposta`.
5. **Observado:** o primeiro pedido recebe 500, embora o agendamento tenha sido gravado. A repetição com a mesma `Idempotency-Key` recebe 201 com esse mesmo agendamento, e há um único registro no banco.
6. **Análise e melhorias:** a primeira execução deste cenário revelou o problema: na repetição o cliente recebia 409, como se o horário fosse de outra pessoa. A correção foi a chave de idempotência (RN14). Ela só protege quem envia o cabeçalho; sem ele, a repetição continua recebendo 409. Melhorias: o cliente da API gerar sempre uma chave por pedido, e as chaves antigas passarem a expirar.

## FI07: falha no próprio COMMIT

1. **Funcionalidade e ponto:** RF02, no comando que confirma a transação, depois de todas as validações e do `INSERT`.
2. **Falha:** `sqlite3.OperationalError("disk I/O error")` apenas no `COMMIT`.
3. **Esperado:** nada fica gravado, nem o agendamento nem a chave de idempotência, e o mesmo pedido pode ser repetido (RN07).
4. **Teste:** `test_fi07_falha_no_proprio_commit`.
5. **Observado:** havia 1 linha dentro da transação no momento da falha; HTTP 500 e 0 registros depois. A repetição com a mesma chave recebe 201.
6. **Análise e melhorias:** o `rollback` cobre também a falha na confirmação. A falha é simulada: não reproduz um disco que grava parte dos dados. Melhorias: cópias de segurança e teste de queda de energia ou do processo.

## FI08: gravação lenta além do tempo limite

1. **Funcionalidade e ponto:** RF02, na consulta de conflito de um pedido, enquanto ele segura a fila de escrita.
2. **Falha:** o pedido fica parado dentro da transação por mais tempo que o limite de espera (0,5 s no teste; o padrão é 5 s). Um segundo pedido chega para o mesmo horário.
3. **Esperado:** o segundo pedido desiste com 503 no tempo limite, sem gravar; as consultas continuam; o primeiro termina normalmente; não há dois agendamentos no mesmo horário.
4. **Teste:** `test_fi08_gravacao_lenta_alem_do_tempo_limite`.
5. **Observado:** o segundo pedido recebe 503 com `Retry-After`; `/services` responde 200 durante a lentidão; o primeiro recebe 201; o banco tem só ele. Ao repetir, o segundo recebe 409.
6. **Análise e melhorias:** a espera é limitada para quem está na fila, mas o pedido lento em si não tem limite de duração. Melhorias: tempo máximo por requisição no servidor e alerta para transações demoradas.

## Limites desta avaliação

- A substituição de funções simula o erro no ponto escolhido, mas não reproduz todos os efeitos de uma falha física de disco.
- Não foi testada a queda do processo no meio de uma transação nem a falta de memória.
