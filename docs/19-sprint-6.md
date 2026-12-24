# Sprint 6 — Engagement, segurança e fiabilidade

## Entregas funcionais
- Caixa persistente de notificações e leitura individual/global; eventos de reservas, pagamentos, levantamentos, mensagens, avaliações e reclamações. Registo de dispositivo com opt-in, sessão activa e token Expo válido. Sem PII no payload remoto; outbox na mesma transacção do evento, trabalhador assíncrono separado, lease, tentativas limitadas e consulta de receipts. Modo sandbox simula envio por defeito; modo disabled mantém apenas inbox. Logout/expiração impede envios novos; registar novamente por sessão. Um envio externo já em curso pode terminar após logout; payload genérico protege contexto. Timeouts podem duplicar push, o inbox não duplica a operação de negócio.
- Expo Android/iOS: registo explícito, permissões, abertura de inbox ao tocar numa notificação; Web oferece inbox, não Web Push. A activação nativa requer build de desenvolvimento, dispositivo físico, EAS project ID e credenciais FCM/APNs. Sem credenciais oficiais no repositório. O Expo receipt confirma aceitação pelo serviço de plataforma, não entrega física.
- Avaliações: cliente titular, uma por reserva concluída, 1–5 estrelas, comentário até 500 caracteres, agregação real após primeira avaliação. Não mostra nomes/comentários a outros clientes; profissional titular consulta avaliação nos trabalhos concluídos. Dados históricos de demonstração não representam avaliações reais.
- Reclamações: uma por participante/reserva, categorias, estado OPEN → IN_REVIEW → RESOLVED, decisão com nota e auditoria, aviso ao autor. Portal de operações com filtros e gestão. Não altera automaticamente pagamentos ou decide disputas financeiras.
- Monitorização: painel do operador com contagem HTTP, 5xx, média e limite superior estimado do p95 por rota sem identificadores, fila push e reclamações. Alertas no painel para erro HTTP >=1% após 20 pedidos, push pendente em atraso >5 min e falhas push. Métricas HTTP são locais ao processo e reiniciam no restart; não são um colector distribuído, SIEM nem alertas externos. Prontidão/liveness permanecem públicos e mínimos.
- Backup PostgreSQL em formato custom + SHA-256, catalogação e drill de restore para base temporária de nome aleatório. Não restaura sobre BD activa nem exporta segredos. Preserve chave de documentos e configuração em backup separado, protegido. Arquivo contém dados sensíveis; guardar em armazenamento cifrado, com retenção/ACL e cópia externa, não publicar em GitHub. Agendamento operacional a definir (ex. Windows Task Scheduler ou cron, com conta autorizada). CI executa drill apenas com dados fictícios.

## Staging isolado no Docker
O staging é uma **simulação local**, DEBUG=0, sem TLS público, SMS/OTP, finanças e push fictícios. Não expor à Internet. O projecto e volume separados não usam dados de desenvolvimento. Não há deployment cloud nem ambiente público. Não utilizar dados reais.
```sh
python scripts/init-staging.py
docker compose -p kazy-staging --env-file .env.staging -f compose.yaml -f compose.staging.yaml up -d --build --wait
```
Web: http://localhost:8082/, administração: http://localhost:8082/admin/, API: http://localhost:8002/api/v1/ready. Portas de desenvolvimento 8080/8000 permanecem separadas. .env.staging criado uma única vez com segredos independentes, não partilhar. A palavra-passe de demonstração está no ficheiro .env.staging local; provisionar operador por comando Sprint 5 com a mesma selecção de Compose. A conta de cliente/profissional fictícia é criada apenas numa BD vazia. Para parar, usar o mesmo projecto e ficheiros com down (não -v, salvo CI descartável). No staging a configuração falha se DEBUG activo, segredo fraco, SMS não simulado ou host fora de loopback. Manter portas 8082/8002 na configuração gerada. Não reutilizar --project-name de desenvolvimento.

## Push autorizado (não necessário para sandbox)
Por defeito KAZY_PUSH_MODE=sandbox, trabalhador processa registros sintéticos sem rede. Para testar serviço Expo real **num ambiente de desenvolvimento separado, com dispositivos autorizados**, configurar EAS, credenciais APNs/FCM, EXPO_PUBLIC_EAS_PROJECT_ID no build Expo e KAZY_PUSH_MODE=expo com KAZY_EXPO_ACCESS_TOKEN secreto no servidor. Opt-in na app; nunca usar em staging, nunca fazer commit dos tokens. O adapter usa send/getReceipts do serviço Expo; ver https://docs.expo.dev/push-notifications/sending-notifications/ e https://docs.expo.dev/push-notifications/push-notifications-setup/. Não se verificou entrega real por falta de projecto/credenciais/dispositivos. O trabalhador corre no Compose; execução manual `docker compose exec api python manage.py dispatch_push`.

## Backups e validação
```sh
python scripts/backup.py --verify
python scripts/backup.py --staging --verify
```
O comando gera arquivo e manifesto em local-data/development ou local-data/staging, verifica pg_restore --list, cria BD temporária, restaura com --exit-on-error, consulta migrações/reservas/notificações, elimina apenas a BD temporária criada. A execução local do drill foi feita com PostgreSQL 16 e ferramentas nativas, não Docker. Não define RPO/RTO empresarial ou retenção: testar com volume representativo, medir restore e acordar objectivos. Nenhum backup de produção foi realizado.

## Testes
- 38 testes Django/DRF em SQLite e PostgreSQL 16, incluindo BOLA/IDOR, permissão, validação, idempotência, transições, dispositivo associado à sessão, ticket/receipt simulado e revogação.
- Mobile unit tests e export de bundles Web, Android e iOS (não são builds assinadas); workflow integrado testa percurso cliente/profissional e portal (avaliação e reclamação incluídas).
- Bounded load-smoke.py: 80 pedidos de leitura autenticada, concorrência 8, limite p95 1500 ms provisório. Execução local contra staging Django/PG: 0 erros, p95 58.27 ms. Resultado depende de ambiente; não mede carga de produção, writes concorrentes, stress ou p99.
- Workflow reliability.yml constrói staging, verifica prontidão, executa carga e backup/restore, pip-audit e npm audit. Resultados do GitHub Actions devem ser revistos antes de merge; vulnerabilidades podem exigir remediação. Nenhum pentest independente, SAST completo, DAST completo, UAT, deploy cloud ou entrega push em dispositivo físico realizados.

## Operação e próximos passos
Configurar monitorização central durable (Prometheus/Grafana/SIEM), alertas externos, agendamento de backup encriptado offsite, RPO/RTO, staging privado TLS com secrets manager, testes de carga e pentest, gestão de conflitos e consentimento, e integração oficial de pagamentos antes de piloto.
