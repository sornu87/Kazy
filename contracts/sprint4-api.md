# API Financeira Kazy — v1 sandbox

Prefixo /api/v1, JSON, JWT Bearer excepto callback HMAC. Montantes em centavos MZN (100 = 1 MT). Todas as operações financeiras requerem sandbox e DEBUG. HTTP 400 entrada inválida, 401 sem autenticação, 403 autorização, 404 recurso invisível, 409 conflito de estado/valor.

| Método e caminho | Titular | Finalidade |
|---|---|---|
| POST /bookings | Client | Sprint 2 body, method mpesa/emola; Idempotency-Key; resposta inclui payment |
| GET /bookings/{id}/payments | Client titular | Histórico de tentativas |
| POST /bookings/{id}/payments | Client titular | Retentar falha; devolve pendência existente |
| POST /payments/{id}/simulate | Client titular | outcome SUCCESS ou FAILED |
| POST /sandbox/webhooks/{gateway} | HMAC sandbox | Callback sintético; não cria extracto |
| GET /me/wallet | Provider | currency, available_minor, held_minor, entries, payouts |
| GET /me/payouts | Provider | Histórico próprio |
| POST /me/payouts | Provider aprovado | amount_minor, gateway, Idempotency-Key |
| GET /finance/payouts | Operations + manage_finance | Fila pendente/aprovada |
| POST /finance/payouts/{id}/approve | Operations + manage_finance | Uma aprovação por operador |
| POST /finance/payouts/{id}/reject | Operations + manage_finance | Repor saldo reservado |
| POST /finance/payouts/{id}/dispatch | Operations + manage_finance | outcome SUCCESS ou FAILED; exige duas aprovações |
| GET /finance/reconciliation | Operations + manage_finance | Histórico de relatórios |
| POST /finance/reconciliation | Operations + manage_finance | Executar reconciliação |

Pagamento retorna id, gateway, reference, amount_minor, commission_bps, fee_minor, net_minor, currency, status, reconciled, released. Levantamento retorna id, gateway, reference, amount_minor, status, approvals, reconciled, created_at. Aprovações e dispatch idempotentes em resultados compatíveis.
Callback: JSON com event_id, reference, amount_minor (integer), currency MZN, outcome SUCCESS/FAILED; header X-Kazy-Sandbox-Signature com HMAC hexadecimal gerado por market.gateways.signature. Apenas emulador local, nunca assinar no cliente. Extracto sintético criado separadamente na simulação; reconciliação bloqueia aceitação se ausente. 
Exemplo, usando token exclusivamente de teste:
```sh
curl -X POST http://localhost:8080/api/v1/me/payouts \
 -H "Authorization: Bearer $PROVIDER_TOKEN" -H 'Content-Type: application/json' \
 -H 'Idempotency-Key: demo-payout-001' -d '{"amount_minor":50000,"gateway":"emola"}'
curl -X POST "http://localhost:8080/api/v1/finance/payouts/$PAYOUT_ID/approve" -H "Authorization: Bearer $OPERATOR_1_TOKEN"
curl -X POST "http://localhost:8080/api/v1/finance/payouts/$PAYOUT_ID/approve" -H "Authorization: Bearer $OPERATOR_2_TOKEN"
curl -X POST "http://localhost:8080/api/v1/finance/payouts/$PAYOUT_ID/dispatch" -H "Authorization: Bearer $OPERATOR_2_TOKEN" -H 'Content-Type: application/json' -d '{"outcome":"SUCCESS"}'
```
