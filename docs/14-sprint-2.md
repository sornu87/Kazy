# Sprint 2 — Integração API e dados (24/12/2026)
Estado: implementação de desenvolvimento, revisão pendente. Parte da branch mobile em revisão (#4). Não é lançamento comercial. 20 rotas e imagens preservadas.
## Escopo entregue
- Django REST Framework + PostgreSQL 16, migração inicial da app market: Profile, Category, Service, Provider, Address, Quote, Booking, BookingEvent, Message; utilizador Django e token DRF.
- Catálogo e perfis aprovados para teste, consulta por categoria, disponibilidade, morada própria, cotação MZN em unidades menores (15 min), reserva idempotente e histórico.
- Transições do lado servidor: REQUESTED → CONFIRMED/DECLINED/CANCELLED; CONFIRMED → IN_PROGRESS/CANCELLED; IN_PROGRESS → COMPLETED. Evento por transição; lock da linha do profissional e cliente; sem sobreposição de reservas activas. Morada ocultada do destinatário até aceitar. Mensagens apenas para participantes após confirmação.
- Expo em modo ligado através de EXPO_PUBLIC_API_URL, login com papéis atribuídos pelo servidor, saída revoga token, leitura/escrita real de dados de teste, sem fallback silencioso. Modo visual isolado permanece quando a variável é omitida. Carteira real desactivada; sem ledger ou transferência.
## Executar localmente (Docker Desktop + Node.js)
Na raiz:
```sh
docker compose up --build -d
docker compose exec -e KAZY_DEMO_PASSWORD=escolha-uma-senha-local api python manage.py seed_demo
docker compose exec api python manage.py test tests
```
A seed cria apenas contas fictícias: cliente +258840000001, Amélia +258840000002, Mateus +258840000003, Albertina +258840000004. Use a senha que escolheu; se já existirem, a seed não substitui as senhas.
No Windows PowerShell:
```powershell
cd mobile-app
npm ci
$env:EXPO_PUBLIC_API_URL="http://127.0.0.1:8000/api/v1"
npm run web
```
Android emulator requer endereço do host como 10.0.2.2 e configuração ALLOWED_HOSTS; dispositivo físico precisa de API alcançável numa rede privada, restrição de firewall, binding explícito e TLS para dados reais. Compose mantém a porta API no loopback por defeito. Não expor publicamente a configuração de desenvolvimento.
Registo fictício opt-in: KAZY_DEV_SIGNUP=1 no ambiente do compose (recriar API); código 123456 é apenas uma confirmação de demonstração, nunca verificou o telefone. Para testes principais use contas seed e logout/login para alternar entre cliente e profissional.
## Contrato
Base /api/v1, JSON, Authorization: Token <token> (excepto login, health e registo opt-in). Ver contracts/sprint2-api.md; contracts/openapi.json permanece o plano mais amplo (não afirmar que todos os endpoints estão implementados).
## Validação
10 testes backend passaram em SQLite e PostgreSQL 16.2 local; migrações e health PostgreSQL executados. Oito testes mobile passaram. Expo exportou Android, iOS e Web. Teste browser de ponta a ponta com Expo, DRF e PostgreSQL real passou: dois utilizadores independentes, cotação, reserva, aceite, início, conclusão e histórico após nova sessão. GitHub Actions inclui PostgreSQL e smoke browser; resultados remotos após execução.
## Limitações e decisões
- Desenvolvimento, não produção; token DRF sem expiração/refresh e mantido em memória, password login provisório; SMS, recuperação, aprovação documental, MFA, termos legais e armazenamento seguro a implementar. Registo não prova posse de telefone. Dados fictícios apenas.
- M-Pesa/e-Mola/cash apenas marcações de simulação; não há pagamento, comissão, payout, ledger ou reconciliação. Dashboard conectado mostra número de trabalhos concluídos (não ganhos).
- Listas limitadas a 100 sem paginação; pesquisa e geolocalização ainda básicas; disponibilidade validada ao reservar, sem calendário de slots em tempo real ou expiração automática de pedidos. Cancelamento confirmado permissivo de teste, política ainda por aprovar. Endpoints CRUD completo de perfil/moradas, avaliações, notificações e portal ficam pendentes.
- Idempotência no servidor por cliente/chave e cotação única; app mantém chave na sessão para retry, não em disco. Chat consultado ao abrir, sem push e polling contínuo. Sem testes físicos Android/iOS.
- Branch de trabalho nomeada feature/KZY-019-sprint-2-api; nome técnico, não significa conclusão do item KZY-019 (portal de operações) do backlog original. Sprint 2 técnico cobre parcialmente FR-01–05,07–13,16–17; itens do backlog não declarados concluídos sem critérios completos.
