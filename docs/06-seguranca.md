# Segurança, privacidade e prevenção de fraude
## Ameaças prioritárias
| Ameaça | Controlo de desenho | Teste |
|---|---|---|
| Takeover de conta/OTP | OTP hash, expiração curta, limite por conta/IP/dispositivo, revogação de sessões; MFA portal | brute-force e replay |
| Acesso indevido a reservas/documentos | RBAC + filtro por proprietário no servidor; URL temporária; registo de acesso a documento | IDOR cross-account |
| Fraude de preços | preços e totais calculados no servidor, quote expira e vincula condições | alterar payload |
| Double booking | constraint de sobreposição / lock transaccional | requests paralelos |
| Webhook/replay fraudulento | validação de assinatura conforme PSP, timestamp/replay, montante e referência, idempotência e reconciliação | duplicados, inválidos, fora de ordem |
| Fraude de saldo/reembolso | ledger imutável, dupla aprovação, separação de papéis | saldo insuficiente e dupla liquidação |
| Upload malicioso | allowlist, MIME real, limites, quarentena e scanner; sem acesso público | ficheiro disfarçado |
| Abuso/assédio | denúncia, bloqueio, moderação, suporte, protocolo de emergência operacional | teste de denúncia |
| Fuga de segredos | .env ignorado, secret manager, secret scanning, rotação, menor privilégio | revisão e scan |
| Dependências vulneráveis | lockfiles, SCA, patches, revisões e SBOM para produção | CI e release gate |
## Segurança operacional
TLS em trânsito, cifragem em repouso, autenticação administrativa MFA e sessão curta. Logs sem OTP/token, documento ou mensagem bruta; auditoria append-only com ator, ação, recurso, timestamp e correlation ID. Definir acesso temporário de suporte com motivo e aprovação. Backup restaurável e restrito. Testes antes de lançar: revisão de autorização, validação de input, segurança de apps, API e infra; pentest proporcional ao risco.
## Privacidade e confiança
Consentimento versão/data/finalidade; termos separados de marketing; opção de gerir preferências. Minimizar geolocalização (morada manual, nada de rastreio contínuo), ocultar endereço até atribuição confirmada, limitar contactos públicos; armazenar só dados necessários. Definir procedimento de incidentes e pedidos de pessoas. Validação jurídica local de termos, proteção de dados, retenção, licenças, estatuto dos prestadores, seguros e obrigações fiscais/financeiras antes de operações reais. Esta especificação não afirma conformidade jurídica.
