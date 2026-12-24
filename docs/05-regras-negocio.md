# Regras de negócio, estados e dinheiro
## Reserva
```mermaid
stateDiagram-v2
 [*] --> REQUESTED
 REQUESTED --> CONFIRMED: aceitar
 REQUESTED --> DECLINED: recusar
 REQUESTED --> EXPIRED: prazo excedido
 REQUESTED --> CANCELLED: cancelar
 CONFIRMED --> IN_PROGRESS: iniciar
 CONFIRMED --> CANCELLED: cancelar
 IN_PROGRESS --> COMPLETED: concluir
 IN_PROGRESS --> DISPUTED: abrir exceção
 COMPLETED --> DISPUTED: reclamação elegível
 DISPUTED --> COMPLETED: resolução
 DISPUTED --> CANCELLED: resolução autorizada
```
REQUESTED significa pedido submetido, não promessa de profissional. A tela Figma 13 deve apresentar texto adequado ao estado real (pedido recebido vs reserva confirmada). Cliente pode cancelar pedido antes de aceite; cancelamento confirmado depende da política; operações resolve exceção. Serviço em progresso não é cancelável pelo fluxo normal. Profissional aceita apenas pedido atribuído; prazo configurável proposto 15 min, sujeito à validação. A recusa/expiração liberta slot. Nova atribuição cria nova tentativa e lock; reservar slot alternativo exige consentimento se preço/horário muda. Nenhuma alteração silenciosa.
## Pagamento
Estados independentes: NOT_REQUIRED (simulação/cash), PENDING, AUTHORIZED quando suportado, SUCCEEDED, FAILED, REFUND_PENDING, PARTIALLY_REFUNDED, REFUNDED. Não confiar em callback do cliente. Cash (se aprovado): pagamento confirmado de forma operacional, reconciliação e regras de comissão próprias; sem marcar pago automaticamente. Pagamento real só após integração verificada. Em dev usar referências fictícias e adaptador local.
## Valores
Exemplo ilustrativo: 450 MT/h × 3 h = 1.350 MT (135000 unidades menores). Quote inclui subtotal, taxa, desconto, imposto quando aplicável, total; comissão proposta mas não definida. Não misturar receita bruta/ganho líquido. Ledger regista crédito elegível após serviço concluído e pagamento conciliado, débitos de payout/reembolso/ajuste com referência e revisão. Saldo disponível = créditos elegíveis − débitos e montantes bloqueados. Uma reserva pode ter pagamentos/tentativas múltiplos; uma cobrança efectiva elegível e reembolsos não superiores ao cobrado. Levantamento: REQUESTED → APPROVED → PROCESSING → PAID ou FAILED; rejeitar por motivo. Bloqueio atómico de saldo; dupla aprovação financeira; PSP confirmação/reconciliação.
## Situações de exceção
Falta de rede: repetir com mesma chave; evitar criação duplicada. Aprovação concorrente: lock e 409. Webhook duplicado: resposta 2xx sem repetir ledger. Expiração de quote: nova cotação. Confirmação PSP tardia para pedido cancelado: abrir reconciliação e reembolso conforme política. Disputa: bloquear payout elegível até resolução. Prestador suspenso: impedir novos pedidos; operações gere pendentes e informa clientes.
