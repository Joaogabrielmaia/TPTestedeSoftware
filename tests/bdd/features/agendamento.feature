# language: pt
Funcionalidade: Realizar agendamento (RF02)
  Como cliente da barbearia
  Quero reservar um horário para um serviço
  Para ser atendido sem esperar

  Contexto:
    Dado que existe o serviço "Corte e barba" cadastrado com duração de 60 minutos

  @sucesso
  Cenário: C01 - Agendamento realizado com sucesso
    Dado que o horário das "10:00" está disponível
    Quando o cliente "Maria Silva" solicita um agendamento para as "10:00"
    Então o sistema deve confirmar o agendamento
    E o agendamento de "Maria Silva" às "10:00" deve estar registrado como confirmado
    E deve existir apenas 1 agendamento registrado
    E o horário das "10:00" não deve mais aparecer como disponível

  @falha @regra_de_negocio
  Cenário: C02 - Impedir agendamento que se sobrepõe a outro ativo (RN04)
    Dado que existe um agendamento ativo às "10:00"
    Quando o cliente "João Souza" solicita um agendamento para as "10:30"
    Então o sistema deve recusar e informar que o horário não está disponível
    E deve existir apenas 1 agendamento registrado
    E o agendamento de "Maria Silva" às "10:00" deve estar registrado como confirmado

  @falha @regra_de_negocio
  Cenário: C03 - Impedir agendamento em data passada (RN03)
    Quando o cliente "Maria Silva" solicita um agendamento para uma data passada
    Então o sistema deve recusar e informar que esse horário já passou
    E não deve existir agendamento registrado

  @falha @regra_de_negocio
  Cenário: C04 - Impedir agendamento de serviço não cadastrado (RN02)
    Quando o cliente solicita um agendamento para um serviço que não existe
    Então o sistema deve recusar e informar que o serviço não está cadastrado
    E não deve existir agendamento registrado

  @falha @regra_de_negocio
  Esquema do Cenário: C05 - Exigir nome e contato válidos do cliente (RN01)
    Quando é solicitado um agendamento com nome "<nome>" e telefone "<telefone>"
    Então o sistema deve recusar e apontar um problema no <campo> do cliente
    E não deve existir agendamento registrado

    Exemplos:
      | nome        | telefone    | campo    |
      |             | 31999990000 | nome     |
      | ..          | 31999990000 | nome     |
      | Maria Silva |             | telefone |
      | Maria Silva | 0000000000  | telefone |

  @falha @regra_de_negocio
  Cenário: C12 - Impedir agendamento em horário de hoje que já passou (RN03)
    Dado que agora são "12:00" de um dia de atendimento
    Quando o cliente "Maria Silva" solicita um agendamento para hoje às "11:00"
    Então o sistema deve recusar e informar que esse horário já passou
    E o primeiro horário disponível para hoje deve ser "12:15"
    E não deve existir agendamento registrado

  @falha @regra_de_negocio
  Cenário: C14 - Impedir atendimento que terminaria depois do fechamento (RN08)
    Quando o cliente "Maria Silva" solicita um agendamento para as "17:30"
    Então o sistema deve recusar e informar que o atendimento precisa estar dentro do horário de funcionamento
    E não deve existir agendamento registrado

  @falha @regra_de_negocio
  Cenário: C15 - Impedir agendamento aos domingos (RN08)
    Quando o cliente "Maria Silva" solicita um agendamento para um domingo
    Então o sistema deve recusar e informar que a barbearia não abre aos domingos
    E não deve existir agendamento registrado

  @falha @regra_de_negocio
  Cenário: C16 - Impedir horário fora do intervalo de 15 minutos (RN09)
    Quando o cliente "Maria Silva" solicita um agendamento para as "10:10"
    Então o sistema deve recusar e informar que os horários começam de 15 em 15 minutos
    E não deve existir agendamento registrado
