# Sprint 6 API v1 — autenticação Bearer obrigatória
Prefixo /api/v1. Titularidade validada no servidor. UTC na API. 401 sem sessão, 403 papel/permissão, 404 recurso fora de escopo, 409 conflito, 400 entrada inválida.

| Método | Caminho | Papel/contrato |
|---|---|---|
| GET/POST | /bookings/{uuid}/review | Participant lê; cliente titular cria após COMPLETED. rating 1–5, comment <=500. GET devolve reviewed:false quando não avaliada; repetição igual idempotente |
| GET | /providers/{id}/reviews | Utilizador autenticado; rating/data (não comentário ou identidade), últimos 50 |
| GET/POST | /bookings/{uuid}/complaints | Participante lê/cria a sua própria reclamação. category QUALITY/NO_SHOW/PAYMENT/CONDUCT/OTHER, description 5–1000 |
| GET | /me/complaints | Lista própria paginada |
| GET | /portal/complaints | manage_portal; page/size/status/q |
| GET/POST | /portal/complaints/{uuid} | manage_portal; detalhe/eventos; status IN_REVIEW/RESOLVED, note 3–1000 |
| GET | /me/notifications | Inbox própria paginada, unread total |
| POST | /me/notifications/{uuid}/read | Marca própria como lida, idempotente |
| POST | /me/notifications/read-all | Marca todas próprias, 204 |
| POST/DELETE | /me/push-devices | Regista token Expo (android/ios) na sessão autenticada; DELETE desactiva dispositivos da sessão |
| GET | /portal/monitoring | manage_portal; agregados, alertas e estado da fila push |

Push jamais retorna token na resposta. Ausência de credenciais externas não afecta caixa interna. Finanças Sprint 4 continuam sandbox. A resolução de reclamação não modifica saldo.
