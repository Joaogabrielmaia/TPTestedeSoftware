# language: pt
Funcionalidade: Cancelar agendamento (RF04)
  Como cliente da barbearia
  Quero cancelar um horário que não vou usar
  Para que outra pessoa possa reservá-lo

  Contexto:
    Dado que existe o serviço "Corte e barba" cadastrado com duração de 60 minutos
    E que existe um agendamento ativo às "14:00"

  @sucesso @regra_de_negocio
  Cenário: C06 - Cancelamento libera o horário (RN06)
    Quando o cliente solicita o cancelamento do agendamento
    Então o sistema deve confirmar o cancelamento
    E o agendamento de "Maria Silva" às "14:00" deve estar registrado como cancelado
    E o horário das "14:00" deve voltar a aparecer como disponível
    E o cliente "João Souza" deve conseguir agendar às "14:00"
    E o agendamento de "João Souza" às "14:00" deve estar registrado como confirmado

  @falha @regra_de_negocio
  Cenário: C07 - Impedir o cancelamento repetido (RN05)
    Dado que o agendamento já foi cancelado
    Quando o cliente solicita o cancelamento do agendamento
    Então o sistema deve recusar e informar que o agendamento já foi cancelado
    E o agendamento de "Maria Silva" às "14:00" deve estar registrado como cancelado
    E a data do primeiro cancelamento não deve mudar

  @falha @regra_de_negocio
  Cenário: C08 - Impedir o cancelamento de agendamento inexistente (RN05)
    Quando o cliente solicita o cancelamento de um agendamento que não existe
    Então o sistema deve recusar e informar que o agendamento não foi encontrado
    E o agendamento de "Maria Silva" às "14:00" deve estar registrado como confirmado

  @falha @regra_de_negocio
  Cenário: C13 - Impedir o cancelamento depois que o atendimento começou (RN10)
    Dado que o atendimento já começou
    Quando o cliente solicita o cancelamento do agendamento
    Então o sistema deve recusar e informar que não é mais possível cancelar
    E o agendamento de "Maria Silva" às "14:00" deve estar registrado como confirmado
