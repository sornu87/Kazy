# Plano de QA e aceitação
Níveis: unitários para serviços de domínio; integração PostgreSQL real (locks/constraints); contract tests OpenAPI; E2E API e app; UAT cliente/profissional/operações; carga, segurança e recuperação. Dados apenas sintéticos; sandbox financeira isolada.

| ID | Cenário | Resultado esperado |
|---|---|---|
| T01 | Registo e OTP válido | conta verificada, sessão atribuída |
| T02 | OTP expirado, tentativa excessiva e replay | rejeitar sem revelar conta |
| T03 | Cliente A tenta ler reserva/morada B | 403/404, sem fuga |
| T04 | Profissional pendente aceita pedido | rejeitar |
| T05 | Cotação de 3×450 MT | 135000 centavos, expiração e moeda MZN |
| T06 | Alterar preço no payload | servidor ignora/rejeita alteração |
| T07 | Repetir chave de reserva | mesmo ID; payload divergente retorna 409 |
| T08 | Dois pedidos concorrentes para mesmo slot | somente um bloqueia |
| T09 | Aceite de destinatário, início e conclusão | eventos e estados válidos |
| T10 | Concluir sem iniciar / aceitar cancelado | 409 |
| T11 | Cancelar e expirar | slot libertado, evento e política aplicada |
| T12 | Webhook duplicado/fora de ordem | sem duplicate ledger; estado válido |
| T13 | Webhook inválido, montante discrepante | não marcar pago; reconciliação |
| T14 | Falha PSP e retry | referência única, estado pendente/falha |
| T15 | Levantar acima do saldo/duas solicitações simultâneas | rejeitar, sem negativo |
| T16 | Reembolso parcial e total | não exceder cobrança, auditável |
| T17 | Avaliar antes de concluir / duas vezes | rejeitar |
| T18 | Participante externo tenta ler mensagens | rejeitar |
| T19 | Operaçōes sem permissão financeira | negar payout; auditoria |
| T20 | Rede instável e timeout no mobile | feedback, retry sem duplicação |
| T21 | Android/iOS telas aprovadas | navegação, contraste, fonte dinâmica e alvos táctis |
| T22 | Restaurar backup staging | medir RPO/RTO e documentar |
| T23 | 100 utilizadores concorrentes | medir p95, erro e saturação |
| T24 | Upload inválido | bloquear/quarentena |
| T25 | Pedido de privacidade | fluxo de exportação/correção/eliminação escalado |
| T26 | Inbox, notificações, preferências | só participantes; sem PII no push |
| T27 | Caso de suporte/disputa | status, agente e evidência; bloquear payout quando aplicável |

## Gates
PR: lint, tipos, unitários, contratos e revisão; staging: integration/E2E, migrations, scans, segurança e UAT; produção: aprovação PO, QA, operações e segurança; release assinada, rollback e comunicação. T01–T27 são cenários definidos, ainda não executados contra produto (não existe backend funcional). Evidência de cada execução: commit, ambiente, data, cenário, esperado/observado, resultado e defeito.
