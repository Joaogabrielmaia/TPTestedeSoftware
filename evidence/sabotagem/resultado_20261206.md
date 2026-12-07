# Testes de sabotagem (06/12/2026)

Para conferir se os testes protegem as regras, o código foi alterado de propósito, uma mudança por vez, em uma cópia do projeto, e as três suítes foram executadas. Os números são os testes que falharam em cada suíte.

**43 de 44 alterações foram percebidas.** A S14 não muda o comportamento, porque o SQLite já desfaz a transação quando a conexão é fechada (ver [fault-injection.md](../../docs/fault-injection.md)).

| ID | Alteração | BDD | Fault Injection | API | Percebida? |
|---|---|---:|---:|---:|---|
| S01 | RN04 sem checagem de conflito | 1 | 3 | 7 | Sim |
| S02 | RN04 borda: encostar vira conflito | 0 | 0 | 2 | Sim |
| S03 | RN04 ignora duração (só mesmo início) | 3 | 1 | 5 | Sim |
| S04 | cancelados bloqueiam horário | 1 | 0 | 1 | Sim |
| S05 | RN03 removida | 2 | 0 | 3 | Sim |
| S06 | RN03 aceita horário passado de HOJE | 1 | 0 | 2 | Sim |
| S07 | RN02 removida | 1 | 0 | 3 | Sim |
| S08 | RN05 permite cancelar 2x | 1 | 0 | 2 | Sim |
| S09 | RN06 cancelar não muda status | 2 | 1 | 4 | Sim |
| S10 | RN08 não checa fim do expediente | 1 | 0 | 1 | Sim |
| S11 | RN09 removida | 1 | 0 | 1 | Sim |
| S12 | RF05 oferece horários passados de hoje | 1 | 0 | 1 | Sim |
| S13 | exceção faz COMMIT em vez de rollback | 0 | 3 | 0 | Sim |
| S14 | remove a linha do rollback | 0 | 0 | 0 | Não (justificada) |
| S15 | sem transação (autocommit) | 8 | 8 | 40 | Sim |
| S16 | BEGIN comum (sem IMMEDIATE) | 0 | 1 | 2 | Sim |
| S17 | sem tratador de erro do banco | 0 | 2 | 2 | Sim |
| S18 | sem tratador de erro genérico | 0 | 2 | 0 | Sim |
| S19 | erro 503 vaza detalhe interno | 0 | 2 | 2 | Sim |
| S20 | conflito responde 400 em vez de 409 | 1 | 2 | 7 | Sim |
| S21 | RN01 nome sem validação | 2 | 0 | 11 | Sim |
| S22 | RN01 telefone sem validação | 2 | 0 | 15 | Sim |
| S23 | RN10 cancela depois do início | 1 | 0 | 3 | Sim |
| S24 | RN10 borda: na hora marcada ainda cancela | 1 | 0 | 1 | Sim |
| S25 | RN11 sem limite de antecedência | 0 | 0 | 2 | Sim |
| S26 | RN11 borda: 365º dia recusado | 0 | 0 | 1 | Sim |
| S27 | RN14 chave ignorada na repetição | 0 | 1 | 4 | Sim |
| S28 | RN14 chave reaproveitada em outro pedido | 0 | 0 | 1 | Sim |
| S29 | RN12 aceita campo extra | 0 | 0 | 3 | Sim |
| S30 | RN12 service_id aceita texto | 0 | 0 | 4 | Sim |
| S31 | RN12 data aceita timestamp | 0 | 0 | 7 | Sim |
| S32 | RN08 aceita domingo | 1 | 0 | 1 | Sim |
| S33 | RN01 DDD sem checagem | 0 | 0 | 2 | Sim |
| S34 | RN01 telefone de um só dígito | 0 | 0 | 2 | Sim |
| S35 | RN01 telefone com formatação | 0 | 0 | 4 | Sim |
| S36 | RN01 invisíveis não removidos | 0 | 0 | 4 | Sim |
| S37 | RN13 sem limite máximo | 0 | 0 | 1 | Sim |
| S38 | sem tratador de erro HTTP | 0 | 0 | 4 | Sim |
| S39 | 500 fora do Swagger | 0 | 0 | 1 | Sim |
| S40 | JSON inválido sem mensagem própria | 0 | 0 | 3 | Sim |
| S41 | índice do filtro removido | 0 | 0 | 1 | Sim |
| S42 | todo erro do banco vira 503 | 0 | 4 | 3 | Sim |
| S43 | sem modo WAL | 0 | 1 | 1 | Sim |
| S45 | filtro inclui o dia seguinte | 0 | 0 | 1 | Sim |
