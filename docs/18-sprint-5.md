# Sprint 5 — Portal de administração

## Objectivo
Portal web de administração, ligado a Django REST Framework e PostgreSQL, acessível no Docker local em http://localhost:8080/admin/. O frontend Expo continua no endereço anterior. O portal não é acessível com conta de cliente/profissional.

## Áreas funcionais
- Dashboard: clientes activos, profissionais aprovados, reservas por estado e dia, fila de verificação; valores financeiros apenas para operadores financeiros.
- Clientes: pesquisa, filtro de estado e paginação; suspensão/reactivação com motivo, revogação das sessões e OTPs pendentes. Não se suspendem clientes com reservas activas.
- Profissionais: pesquisa e filtros, estado de verificação, categorias e disponibilidade; revisores autorizados podem descarregar documentos protegidos, aprovar, rejeitar, suspender e reactivar profissional anteriormente aprovado. Suspensão exige resolução das reservas activas; reactivação não activa automaticamente disponibilidade.
- Reservas: pesquisa e filtros de estado, consulta de histórico de transições e motivos, cancelamento apenas de pedidos REQUESTED/CONFIRMED; reutiliza as regras financeiras para reembolso elegível.
- Pagamentos: consulta de transações sandbox, referência, gateway, estado, comissão prevista e conciliação. Não altera registros financeiros directamente.
- Levantamentos: todos os estados, duas aprovações distintas, rejeição, simulação de envio/falha. Reutiliza endpoints Sprint 4. O saldo é reservado/repõe-se conforme as regras existentes.
- Reconciliação: executar, consultar histórico e divergências do extracto sintético contra ledger; sem conectividade aos operadores reais.
- Relatórios: intervalo inclusivo por data local em Maputo até 366 dias e exportação CSV agregado. Contagem de reservas por data de criação e estado actual; movimentos financeiros pela data do journal; saldos e contagens de contas são valores actuais, não históricos. Montantes exportados em centavos MZN.
- Auditoria: motivos e operador de decisões de clientes, reservas e verificação. Eventos financeiros continuam no FinanceAudit do Sprint 4.

## Permissões e provisionamento
A conta deve ter role operations, telefone verificado pelo OTP e uma ou mais permissões explícitas:
| Permissão | Acesso |
|---|---|
| market.manage_portal | Clientes, reservas, leitura operacional de profissionais, auditoria e relatórios operacionais |
| market.review_verification | Profissionais, documentos autorizados, categorias, decisão KYC e contagem pendente |
| market.manage_finance | Pagamentos, levantamentos, reconciliação e relatório financeiro, apenas sandbox activo |

O portal não expõe funções de alteração das próprias permissões, criação de administradores via web, exclusão de contas, edição directa de saldo, alteração de preço ou conclusão forçada de serviços. As contas existentes finance-only mantêm acesso só financeiro; não recebem promoção automática. O mesmo operador não pode contar duas vezes para aprovação.

Para desenvolvimento local, guardar alterações/backup da BD antes de mudar de branch. Em PowerShell ou terminal:
```sh
git fetch origin
git switch feature/sprint-5-admin-portal
docker compose up -d --build --wait
docker compose exec api python manage.py provision_operator +258840000091 --name "Operador Kazy" --permission operations --permission verification --permission finance
docker compose exec api python manage.py provision_operator +258840000092 --name "Financeiro Kazy" --permission finance
```
Usar números fictícios livres, não contas reais ou já existentes. Palavra-passe escolhida interactivamente, não publicada no repositório. A primeira conta tem todas as permissões apenas por conveniência de demonstração. Em operação efectiva recomenda-se segregação de funções e contas separadas. OTP de desenvolvimento aparece no ecrã só se KAZY_SMS_BACKEND=development, KAZY_DEV_OTP=1 e DEBUG activo. Se o serviço SMS estiver desactivado, configurar sandbox explicitamente no .env e reconstruir. Não alterar segredo/chave de uma BD existente. Consultar docs/16-local-docker-devops.md.

## Arquitectura
- Nginx same-origin: /admin/ estático, /api/v1/ proxy, / aplicação Expo. Cabeçalhos no-store, CSP restritiva, proteção contra framing para portal. Build Docker usa contexto raiz e .dockerignore de allowlist.
- DRF em backend/market/portal.py. APIs paginadas com max 100, status e pesquisa validados, permissões no servidor, sem divulgação de PII fora do domínio autorizado. Dados de identidade existentes sob os controlos Sprint 3.
- Migração 0005_portalevent: eventos de decisões com timestamps e motivo, sem APIs de edição.
- Tokens opacos rotativos guardados em memória, sem localStorage/sessionStorage; logout revoga sessão. Acesso às APIs de finanças dependente do flag sandbox e DEBUG.
- Operações críticas com locks por utilizador ou profissional/reserva, transacções e reuso do serviço de ledger. O CSV exporta só agregados, sem campos textuais fornecidos pelo utilizador.

## Testes e CI/CD
Testes backend incluem separação de funções, suspensão e revogação, cancelamento com reembolso, bloqueio de suspensão em reservas activas, reactivações, filtros, dupla aprovação, CSV e finanças desligadas. Workflow integration.yml realiza migrações, testes backend, percurso Expo, criação de dois operadores fictícios apenas na BD descartável de CI, percurso web portal (OTP, listas, aprovação distinta, envio, reconciliação, CSV) e persistência após restart Docker. Não são geradas credenciais reais.

## Limitações e decisões
O portal ainda é ambiente local de desenvolvimento, sem autorização oficial M-Pesa/e-Mola ou dinheiro real. Não inclui gestão de reclamações, contas de contabilidade externas, chargebacks, relatórios fiscais, alteração de comissões via UI, nem gestão de permissões pelo browser. CSV de agregados e dashboard reflectem estado actual, não uma contabilidade certificada. Não há testes de carga, pentest, UAT ou certificação de produção. Os controlos de autorização não substituem revisão independente. Aprovação de duas contas foi herdada do Sprint 4; comissão provisória permanece configurada no servidor.
