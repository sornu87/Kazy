# PRD — Product Requirements Document
Versão 0.1 | Proprietário do produto: Nurdine Rajabo (proposto) | Estado: baseline para validação

## Visão
Uma casa, em boas mãos: contratar profissionais verificados de forma simples, com preço transparente, agendamento, acompanhamento e apoio. A plataforma também permite a profissionais independentes encontrar trabalho e acompanhar os ganhos.

## Problema e proposta de valor
Clientes têm dificuldade em encontrar profissionais de confiança, confirmar horários e comparar preços. Profissionais precisam de um canal de aquisição de trabalho e de previsibilidade. Kazy centraliza descoberta, reserva, pagamento, histórico, avaliação e suporte, sem prometer emprego ou rendimento garantido.

## Personas
- Cliente: pessoa ou agregado que procura limpeza/doméstica, lavandaria, jardinagem, canalização, electricidade ou pintura. Pode navegar, comparar e solicitar.
- Profissional: prestador independente candidato, verificado, com especialidades, disponibilidade e zona de trabalho.
- Operações: valida documentos, resolve reservas e disputas, modera avaliações.
- Finanças: reconcilia pagamentos, comissões, reembolsos e levantamentos.
- Administrador: gestão de acessos, catálogo, preços/configurações; sem acesso irrestrito por omissão.

## Escopo MVP e prioridades
| Prioridade | Capacidade | Resultado |
|---|---|---|
| P0 | Identidade/OTP, consentimentos, papéis | Sessão e acesso seguros |
| P0 | Catálogo, pesquisa, profissional, preços | Encontrar serviço |
| P0 | Morada, disponibilidade, orçamento e reserva | Pedido com preço e hora |
| P0 | Aceitação, início, conclusão, cancelamento | Ciclo completo auditável |
| P0 | Pagamento simulado e reconciliação | Validar fluxo sem dinheiro real |
| P0 | Verificação manual, suporte e administração | Controlar operação |
| P1 | Pagamentos M-Pesa/e-Mola reais | Só após contrato, sandbox e revisão |
| P1 | Inbox, notificações, avaliação, carteira | Confiança e retenção |
| P2 | Recorrência, promoções, múltiplas cidades | Expansão após piloto |

Hipótese: iniciar num subconjunto de zonas de Maputo com limpeza doméstica, lavandaria e jardinagem; outras categorias podem existir no catálogo mas ocultas quando não houver capacidade. A duração, preços, regras de cancelamento, comissões e limites do piloto precisam de aprovação.

## Jornada
Cliente: registar → verificar → navegar → perfil/serviço → escolher data/hora → morada → rever orçamento → escolher pagamento → pedido recebido → profissional aceita → serviço → conclusão → avaliação. Profissional: registar → submeter documentos → revisão manual → disponibilizar horários → receber pedidos → aceitar/recusar → realizar → consultar ganhos e solicitar levantamento. Operações acompanha exceções e incidentes.

## Fora do MVP
Matching por IA, GPS contínuo, carteira de valor armazenado própria, empréstimos, assinatura recorrente, marketplace empresarial, arbitragem automática, agentes autónomos e lançamento nacional.

## Indicadores propostos (não resultados)
Conversão: reservas criadas / sessões elegíveis. Aceitação: pedidos aceites / pedidos enviados elegíveis. Conclusão: concluídas / reservas confirmadas finalizadas. Cancelamento por ator, pontualidade, CSAT, tempo de resposta, retenção 30 dias, rendimento líquido por profissional, taxa de disputas; monitorizar semanalmente com segmentos e denominadores. Definir metas após piloto; sem promessas de volume.
## Critérios de lançamento
Todos P0 aceites; 0 defeitos críticos/altos por resolver; autorização financeira, jurídica e privacidade; testes Android/iOS em aparelhos reais; equipa de suporte e verificação operacional; recuperação testada; plano de rollback. Lançamento faseado, com opção de parar novas reservas.
