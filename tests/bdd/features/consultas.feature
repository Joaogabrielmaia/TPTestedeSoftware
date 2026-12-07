# language: pt
Funcionalidade: Consultar serviços, agendamentos e disponibilidade (RF01, RF03, RF05)

  @sucesso
  Cenário: C09 - Consultar os serviços disponíveis (RF01)
    Quando o cliente consulta os serviços
    Então o sistema deve listar 5 serviços
    E cada serviço deve apresentar nome, descrição, preço e duração

  @sucesso
  Cenário: C10 - Consultar os agendamentos cadastrados (RF03)
    Dado que existe o serviço "Corte e barba" cadastrado com duração de 60 minutos
    E que existe um agendamento ativo às "09:00"
    Quando o barbeiro consulta os agendamentos
    Então o sistema deve listar o agendamento de "Maria Silva" às "09:00"

  @sucesso @regra_de_negocio
  Cenário: C11 - Disponibilidade considera a duração dos serviços (RF05, RN04)
    Dado que existe o serviço "Corte e barba" cadastrado com duração de 60 minutos
    E que existe um agendamento ativo às "10:00"
    Quando o cliente consulta a disponibilidade para esse serviço
    Então o horário das "09:00" deve aparecer na lista
    E o horário das "11:00" deve aparecer na lista
    Mas o horário das "09:15" não deve aparecer na lista
    E o horário das "10:45" não deve aparecer na lista
