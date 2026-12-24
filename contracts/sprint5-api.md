# API administrativa v1 — Sprint 5

Prefixo /api/v1. Bearer opaco emitido por /auth/otp/verify, com palavra-passe e OTP; role operations + permissão indicada. 401 sem token, 403 sem permissão, 404 inexistente, 400 input inválido, 409 estado incompatível. JSON salvo exportação CSV e documentos binários. Financeiro exige DEBUG + KAZY_FINANCE_SANDBOX.

| Método | Caminho | Permissão | Descrição |
|---|---|---|---|
| GET | /portal/session | Qualquer uma das três | Capabilities: operations, verification, finance; nome e sandbox |
| GET | /portal/customers | manage_portal | Clientes |
| POST | /portal/customers/{id}/suspend | manage_portal | reason 3–240 caracteres, revoga sessões |
| POST | /portal/customers/{id}/reactivate | manage_portal | reason 3–240 caracteres |
| GET | /portal/providers | manage_portal ou review_verification | Profissionais; motivos/documentos só para revisor |
| GET | /portal/categories | review_verification | Categorias activas |
| GET | /portal/bookings | manage_portal | Reservas |
| GET | /portal/bookings/{uuid} | manage_portal | Detalhe, eventos e pagamentos somente com manage_finance |
| POST | /portal/bookings/{uuid}/cancel | manage_portal | reason 3–240 caracteres, devolução elegível |
| GET | /portal/payments | manage_finance | Pagamentos e comissão por transação |
| GET | /portal/payouts | manage_finance | Levantamentos e approved_by_me |
| GET | /portal/report | qualquer uma das três | Indicadores só dos domínios autorizados |
| GET | /portal/audit | manage_portal | Decisões do portal |
| POST | /operations/providers/{id}/reinstate | review_verification | Reaprova profissional suspenso, reason obrigatório |

Listas: page (default 1), size (default 25, máximo 100), status, q (máximo 100 caracteres; auditoria usa apenas paginação). Resposta {count,page,size,results}. Estados conforme modelos. Identidade/telefone apenas para domínios com autorização; não retorna password ou documentos cifrados. Os UUIDs e IDs são identificadores internos.

Relatório: from/to YYYY-MM-DD por data local Maputo, inclusive, máximo 366 dias e sem data futura; download=csv devolve CSV com period_from, period_to, metric, value. Saldos e contagens de contas são actuais; demais movimentos no intervalo. Financeiro em centavos MZN.

Endpoints reutilizados:
- Sprint 3 /operations/providers/{id}/approve|reject|suspend e /documents/{kind}. Approve requer categorias; KYC review permission. Downloads attachment (sem inline).
- Sprint 4 /finance/payouts/{uuid}/approve|reject|dispatch (dispatch outcome SUCCESS/FAILED); /finance/reconciliation GET/POST. Duas operações approve de contas distintas para dispatch; nenhum dinheiro real.
