# Sprint 3 — Identidade, autenticação, verificação e segurança
24/12/2026 | Versão de desenvolvimento; PR empilhada sobre Sprint 2 (#5).
## Entregue
- Registo de clientes ou profissionais via OTP; login palavra-passe + OTP; recuperação por OTP; perfil próprio; alteração de nome; logout. O servidor atribui o papel, sem auto-promoção para operações.
- OTP aleatório de 6 dígitos, HMAC associado a UUID, expiração 5 min, máximo 5 tentativas, uso único, cooldown 60 s e até cinco envios por telefone/hora persistidos em PostgreSQL. O código não é devolvido ou registado em funcionamento real. OTP de demonstração aleatório revelado apenas com DEBUG + KAZY_DEV_OTP=1 + backend development.
- SMS adapter Twilio Messaging REST (API key SID/secret, Messaging Service SID). HTTPS, timeout e falha fechada; sem envio real neste sprint. A escolha Twilio é provisória e depende de cobertura/condições/autorizações para Moçambique. Não há confirmação de entrega; apenas aceitação do pedido pela API. O teste usa HTTP mock.
- Access token opaco aleatório (15 min), refresh rotativo (sessão absoluta 7 dias), digest SHA-256 em repouso, bloqueio de sessão no replay, revogação no logout/recuperação, sem tokens persistidos no dispositivo. App chama refresh uma vez por lote de pedidos concorrentes. Não utiliza JWT nem depende de um serviço de identidade externo.
- RBAC cliente/profissional/operations + permissão Django específica de revisor; escopo de reserva/morada/mensagem herdado do Sprint 2. Utilizadores desactivados não autenticam. Profissional não aprovado/telefone não verificado não aparece no catálogo, não recebe novas reservas.
- KYC manual: PENDING → SUBMITTED → APPROVED/REJECTED; APPROVED → SUSPENDED. Upload de BI, NUIT, comprovativo de morada (PDF/JPEG/PNG, até 2 MB cada); cifrado Fernet no PostgreSQL, sem URL pública, apenas revisor autorizado pode descarregar anexos. Revisão exige categorias aprovadas pelo operador e permite rejeição/suspensão com motivo; auditoria de acesso, decisões, registo/login/logout/recuperação/refresh replay. Profissional controla disponibilidade após aprovação; conta de operações usa API/CLI, ainda não há portal visual.
- Cabeçalhos API no-store, CORS allowlist, limites de pedidos DRF e de payload, autenticação Bearer por defeito. Configuração não DEBUG rejeita secret de desenvolvimento e SMS de desenvolvimento, exige HTTPS. Não constitui certificação ou configuração completa de produção.
## Migração
A migração 0003 remove tokens DRF antigos, marca telefones e antigos prestadores como não verificados, indisponíveis até nova revisão. Acção deliberada: não confiar em verificações fictícias anteriores. Irreversível no que toca a tokens/aprovações; tirar backup e preparar janela antes de qualquer migração real. Seed apenas para ambiente de desenvolvimento reconstitui quatro contas fictícias, sem substituir senhas existentes. Não executar seed em dados de produção.
## Executar a simulação com dados fictícios
Na raiz, copiar .env.example para .env, mantendo acesso local. Definir:
```env
KAZY_SMS_BACKEND=development
KAZY_DEV_OTP=1
KAZY_DEV_OTP_COOLDOWN=60
KAZY_SIGNUP_ENABLED=1
```
Preparar o stack:
```sh
docker compose up --build -d
docker compose exec -e KAZY_DEMO_PASSWORD=escolha-uma-senha-local api python manage.py seed_demo
docker compose exec api python manage.py test tests
docker compose exec api python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
Guardar a chave gerada em KAZY_DOCUMENT_KEY no .env privado, recriar API (docker compose up -d --force-recreate api), nunca publicar a chave; perda da chave impede recuperar documentos. Usar apenas PDFs/imagens fictícias no sandbox. Não reutilizar chave de demo para dados reais.
Expo: em mobile-app, npm ci e EXPO_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1, npx expo start --clear --web. Login de teste +258840000001 cliente, +258840000002/3/4 profissionais (ver Sprint 2), senha escolhida, clicar «Usar código de demonstração». Registo de profissional novo → Perfil profissional → Documentos, após configurar a chave → enviar os três ficheiros → submeter para revisão.
Para provisionar revisor fictício (senha solicitada via terminal, sem eco):
```sh
docker compose exec api python manage.py provision_reviewer +258840000099
```
Usar API com a conta de operações; login OTP obrigatório. Consultar contracts/sprint3-api.md. A aprovação é humana; a aplicação não certifica autenticidade dos documentos. Não usar conta/telefone de terceiros.
## Configurar SMS real (não executado)
Obter conta Twilio apropriada, confirmar cobertura e requisitos locais, configurar Messaging Service/sender autorizado, guardar credenciais no secret manager. Definir KAZY_SMS_BACKEND=twilio e KAZY_DEV_OTP=0; TWILIO_ACCOUNT_SID, TWILIO_API_KEY_SID, TWILIO_API_KEY_SECRET, TWILIO_MESSAGING_SERVICE_SID. Usar TLS, segredo DJANGO_SECRET_KEY forte, configuração de produção revista. Ver documentação oficial https://www.twilio.com/docs/messaging/api/message-resource. Testar sandbox com número autorizado e aprovação de custos; não usar SMS como único controlo para administração sensível em produção.
## Limitações e requisitos pendentes
- Twilio externo não foi contactado: sem credenciais/fornecedor aprovado; não afirmar entrega SMS real. Registo/OTP no modo visual offline continua demonstração local, não autenticação.
- Cache DRF por processo em dev, rate limit distribuído e controlo de tentativas de palavra-passe por origem/conta, observabilidade de abuso e testes de carga concorrentes pendentes. Password reset via SMS e SIM swap exigem avaliação de risco; MFA mais forte para operadores e MFA de recuperação pendentes. Sessões em memória: reiniciar app exige novo login. Logout offline limpa tokens locais; revogação remota depende de ligação.
- Documentos têm validação de formato/tamanho, não antivírus ou verificação biométrica/identidade automatizada; faltam controlo de malware/quarentena, KMS/rotação, retenção/eliminação, consentimento legal e revisão de privacidade. Não introduzir BI, NUIT ou PII reais no ambiente dev. Estado SUSPENDED não tem reactivação automática; operações deve gerir reservas pendentes.
- Ainda não há portal de operações, recuperação assistida, gestão de permissões via UI, verificação externa de documentos, produção alojada, testes físicos Android/iOS ou teste de penetração independente. Sem cobrança, pagamentos ou operações financeiras reais.

## Evidência de validação local
- 20/20 testes Django em SQLite e PostgreSQL 16.2 (incluindo OTP, expiracão, tentativas, replay, recuperação, permissões, verificação e cifragem; Twilio mock).
- 10/10 testes JavaScript (incluindo refresh concorrente single-flight e 403 sem refresh); Expo install --check passou.
- Bundles Expo Android, iOS e Web gerados. Playwright com Expo → Django → PostgreSQL passou login OTP dos dois papéis, pedido, aceite, início, conclusão e histórico persistido.
- Migrações aplicadas em PostgreSQL. Validação remota por GitHub Actions configurada; não se infere sucesso remoto antes da execução.
