# Sprint 0 — preparação da plataforma
Estado: iniciado (24-12-2026). Objectivo: preparar base técnica reproduzível e aprovar requisitos P0 antes de escrever domínios de negócio.

| Tarefa | Estado | Critério |
|---|---|---|
| KZY-001 — Aprovar decisões P0 | Pendente do PO | Confirmar zonas/categorias, modelo comercial, pagamento, cancelamento e autenticação |
| KZY-002a — Baseline documental e rastreabilidade | Concluída localmente | validate.py passa |
| KZY-002b — Scaffold API e configuração local | Implementado; execução pendente | smoke tests passam, Docker Compose API/BD sobe |
| KZY-002c — Repositório privado / CI | Publicação da baseline concluída; CI a verificar | publicação e execução Actions verificadas |
| KZY-002d — Issue tracking e regras de main | Pendente | backlog importado, revisão/protecção conforme plano |
| KZY-002e — Ambiente mobile/admin | Planeado | versões Expo/React aprovadas, scaffold e lint em CI |

## Gate Sprint 1
CI verde, ambientes reproduzíveis, PO aprova decisões essenciais, segurança e acessos configurados, backlog Sprint 1 aceite. Não há cobrança, SMS, geolocalização, publicação ou dados reais nesta fase.

Repositório privado: https://github.com/sornu87/Kazy. Baseline em main, scaffold na branch feature/KZY-002-sprint-0 para revisão. O histórico local original mantém-se no bundle; os commits remotos foram reconstruídos através da API, com a árvore documental idêntica.

## CI de integração
A validação documental e os smoke tests Django passaram no primeiro push remoto. Foi acrescentado um job Compose para levantar a API e PostgreSQL, verificar HTTP, executar Django checks, validar uma consulta SELECT 1 e remover os volumes efémeros de CI; aguarda execução no novo commit.
