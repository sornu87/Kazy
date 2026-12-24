# Contrato implementado — Sprint 3
Base /api/v1. Este documento substitui a autenticação provisória do Sprint 2; restantes APIs de negócio continuam. Authorization: Bearer <access>; antigos Token DRF não aceites. Conteúdo JSON, excepto upload multipart e download binário.
| Método | Caminho | Dados / resposta |
|---|---|---|
| POST | /auth/otp/request | phone, purpose register/login/recovery, password apenas para login; 202 challenge_id, expires_in, mensagem; development_code somente sandbox opt-in |
| POST | /auth/otp/verify | challenge_id, code; registo: name, role client/provider, consent, password; recuperação: password nova; 200/201 access, refresh, expires_in, user; recuperação retorna detalhe |
| POST | /auth/refresh | refresh → access, refresh novos, expires_in |
| POST | /auth/logout | Bearer; 204 |
| GET/PATCH | /me | perfil, verificação; PATCH name apenas |
| GET | /me/verification | provider_id, status, reason, lista de tipos de documento e data |
| POST | /me/documents | multipart kind BI/NUIT/ADDRESS, file até 2 MB (PDF, PNG, JPEG), estado PENDING/REJECTED |
| POST | /me/verification/submit | 3 documentos; transição SUBMITTED |
| GET | /operations/verifications | fila de revisão SUBMITTED, papel operations + permissão review_verification |
| GET | /operations/providers/{id}/documents/{kind} | descarga privada auditada (attachment, no-store) |
| POST | /operations/providers/{id}/approve | categories (lista de ids activos), reason opcional; SUBMITTED → APPROVED |
| POST | /operations/providers/{id}/reject | reason obrigatório; SUBMITTED → REJECTED |
| POST | /operations/providers/{id}/suspend | reason obrigatório; APPROVED → SUSPENDED |
HTTP 400 entrada/código inválido, 401 credenciais/sessão inválida, 403 papel/permissão, 404 recurso fora do escopo, 409 conflito, 429 limite, 503 SMS/armazenamento indisponível. API não devolve senha, digest, OTP real ou ficheiros a clientes/profissionais. Verificação humana, sem veredicto automático.
