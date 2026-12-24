# Sprint 4 — pagamentos e reconciliação (sandbox local)

## Objectivo e limites
Simular M-Pesa e e-Mola separadamente, da reserva ao levantamento, com persistência PostgreSQL. Não há integração remota, credenciais, SMS/PIN de pagamento, cobrança, transferência, nem conectividade aos sandboxes oficiais. O adaptador Kazy é um emulador local; o contrato de callback não é o contrato oficial de qualquer operador. Nunca usar números, fundos ou documentos reais. A API financeira só funciona com DEBUG e KAZY_FINANCE_SANDBOX activos; sem isso é recusada.

## Fluxo funcional
1. Cliente autenticado obtém cotação e reserva com M-Pesa ou e-Mola. O servidor fixa preço e comissão em centavos MZN e cria referência C2B pendente.
2. No ecrã de confirmação, simular sucesso ou falha. Falha permite nova tentativa; eventos repetidos não duplicam lançamentos. O profissional só pode aceitar após sucesso e reconciliação.
3. Enquanto o serviço não estiver concluído, o montante fica em conta de retenção contabilística de demonstração (não é escrow financeiro real). Cancelamento/recusa antes da libertação reverte a cobrança simulada.
4. Conclusão mais reconciliação creditam o saldo disponível do profissional líquido da comissão. Carteira mostra movimentos, disponíveis, reservados e pedidos.
5. Profissional aprovado solicita levantamento por M-Pesa/e-Mola; valor fica reservado. Dois operadores distintos com a permissão market.manage_finance aprovam. Operações simula envio B2C bem-sucedido ou falhado; rejeição ou falha repõe saldo. Não há destino bancário/MSISDN externo.
6. Reconciliação confronta referências, montantes, tipo/resultado de extracto sintético e lançamentos. Divergências e extractos órfãos ficam registados sem ajustes automáticos. Divergência detectada em crédito já libertado ou payout final bloqueia novos levantamentos/dispatch até investigação.

## Regra comercial provisória
Comissão sugerida: 10% (1000 pontos-base), configurável por KAZY_COMMISSION_BPS. Exemplo de serviço de 1.350 MT: 135 MT para Kazy, 1.215 MT para profissional. A regra é congelada por tentativa de pagamento; arredondamento half-up em inteiros. Taxas de operadores, IVA, impostos, limites e regras de dispute/refund após conclusão não definidos; não são assumidos como zero para produção.

## Segurança e dados
- OTP e autorização Sprint 3; isolamento por titular, permissão financeira explícita, validação do perfil aprovado, bloqueio de linhas por profissional em transacções e constraints SQL.
- Callback sandbox HMAC SHA-256, separado por gateway, valida referência, moeda, montante e ID do evento; replay idempotente. Chave derivada do segredo Django exclusivamente para execução local.
- Ledger dupla entrada: sinal positivo crédito, negativo débito; soma zero por journal, referência única, sem API de alteração de lançamentos. Não é imutabilidade física contra administradores da BD; auditoria adicional necessária para produção.
- Estados Payment: PENDING, SUCCEEDED, FAILED, REFUNDED. Payout: REQUESTED, APPROVED, REJECTED, PAID, FAILED. Pagamento antigo mock/cash não gera saldo.
- Modelos: Payment, GatewayEvent, StatementEntry, Journal, LedgerEntry, Payout, PayoutApproval, ReconciliationRun, FinanceAudit. Migração 0004.
- APIs administrativas, não portal web de finanças neste sprint.

## Operação local
Após actualizar para a branch Sprint 4 (guardar trabalho local primeiro):
```sh
git fetch origin
git switch feature/sprint-4-finance-sandbox
docker compose up -d --build --wait
docker compose exec api python manage.py migrate
docker compose exec api python manage.py reconcile_finance
```
A interface web mantém http://localhost:8080. Configure .env para desenvolvimento com KAZY_FINANCE_SANDBOX=1 e KAZY_COMMISSION_BPS=1000; consulte docs/16-local-docker-devops.md para seed e OTP de teste.
Criar dois operadores fictícios com palavras-passe fortes introduzidas interactivamente:
```sh
docker compose exec api python manage.py provision_finance +258840000091
docker compose exec api python manage.py provision_finance +258840000092
```
Entrar via contrato OTP Sprint 3, usar tokens diferentes nas chamadas approve, depois dispatch. O comando reconcile_finance executa uma reconciliação local; API permite consultar os resultados. Ver contracts/sprint4-api.md.

## Critérios e próximos passos
Testes automatizados: pagamento/falha/retry, acesso a reservas alheias, comissão, saldo retido, conclusão, reembolso, dupla aprovação, saldo insuficiente, replay, falha/rejeição de levantamento, assinatura inválida, divergência e sandbox desligado. O workflow Docker executa migrações, testes backend, percurso Expo web e valida persistência após restart.
Antes de piloto: obter credenciais e especificações oficiais M-Pesa e e-Mola; desenvolver adaptadores autorizados, verificação de destino, consulta de status, importação independente de extractos e mecanismos de retry/expiração; validar contratos, fraude e disputas, obrigações fiscais/regulatórias, monitorização, segurança e concorrência sob carga. Nunca promover o emulador para produção.
