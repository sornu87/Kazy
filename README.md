# Kazy — Plataforma de serviços domésticos

**Baseline v0.1.0 | 24-12-2026 | proposta de desenvolvimento, não é uma aplicação operacional.**

Kazy liga clientes a profissionais de serviços domésticos em Moçambique. O piloto proposto cobre Maputo, com app Android/iOS, API central e portal operacional.

## Começar
1. Ler [PRD](docs/01-PRD.md), [SRS](docs/02-SRS.md) e [decisões pendentes](docs/10-decisoes.md).
2. Validar a [arquitectura](docs/03-arquitectura.md), [modelo de dados](docs/04-dados.md) e [API](contracts/openapi.json).
3. Rever [fluxo de reservas](docs/05-regras-negocio.md), [segurança](docs/06-seguranca.md), [testes](docs/07-testes.md) e [operação](docs/08-operacao.md).
4. Executar `python3 scripts/validate.py` (não necessita de dependências externas).
5. Priorizar [backlog](docs/backlog.csv) e começar pelo épico E00.

## Design aprovado
- [Figma — 20 telas](https://www.figma.com/design/htDkbCa75EnILVqFWuBaZy?node-id=27-130)
- [Fluxo cliente](https://www.figma.com/proto/htDkbCa75EnILVqFWuBaZy?node-id=25-130)
- [Fluxo profissional](https://www.figma.com/proto/htDkbCa75EnILVqFWuBaZy?node-id=25-178)
- [Matriz de rastreabilidade](docs/09-rastreabilidade.md)

## Organização
```
mobile-app/       React Native + Expo (a implementar)
backend/          Django REST Framework (a implementar)
admin-portal/     React (a implementar)
infrastructure/   IaC e ambientes (a implementar)
contracts/        OpenAPI e modelo lógico SQL
docs/             PRD, SRS, ADR, backlog, testes e operação
tests/            especificação de testes
scripts/          validação documental
.github/          CI e modelos de issues/PR
```

Nenhuma conta, credencial, dados pessoais reais, integração financeira ou publicação está configurada. O código funcional será implementado nos sprints seguintes. O repositório deverá ser privado; o responsável do produto aprova mudanças de escopo e decisões comerciais.

[Contribuir](CONTRIBUTING.md) · [Segurança](SECURITY.md) · [Changelog](CHANGELOG.md)

## Sprint 0 iniciado
[Estado e critérios de aceitação](docs/12-sprint-0.md) · [Scaffold local da API](backend/README.md). O endpoint de liveness é o único código funcional proposto nesta fase; dependências e execução Docker ainda devem ser verificadas.

## Incremento mobile — 20 telas
Consultar [Mobile Expo](mobile-app/README.md) e [documentação do incremento](docs/13-mobile.md). Aplicação de demonstração sem ligação ao backend de negócio.

## Sprint 2 — frontend ligado à API
Consulte [guia Sprint 2](docs/14-sprint-2.md) e [contrato implementado](contracts/sprint2-api.md) para configurar Expo, Django REST Framework e PostgreSQL localmente. Desenvolvimento com dados fictícios, sem pagamentos reais.

## Sprint 3 — identidade e segurança
[Guia Sprint 3](docs/15-sprint-3.md) e [contrato API](contracts/sprint3-api.md). OTP via adaptador SMS (Twilio configurável, demonstração opt-in), sessões rotativas, RBAC, verificação documental manual privada e auditoria. Não utilizar dados reais no ambiente de desenvolvimento.

## Run Kazy locally with Docker (Windows)
Install Docker Desktop (Linux containers) and Git. On the Docker development branch, run:
```powershell
powershell -NoProfile -File .\scripts\local.ps1 -Action Up -OpenBrowser
```
The full stack opens at **http://127.0.0.1:8080** (Expo Web, Nginx, Django, PostgreSQL). Local fictional OTP, generated secrets, one-time seed and persistent database. [Local operations and automated CI/CD guide](docs/16-local-docker-devops.md). No Node.js or Python required on the host.

## Sprint 4 — módulo financeiro sandbox

M-Pesa e e-Mola emulados localmente, comissão, carteira, levantamentos com dupla aprovação e reconciliação. Ver [guia Sprint 4](docs/17-sprint-4.md) e [contrato da API](contracts/sprint4-api.md). Sem movimentos reais; não ligado aos operadores.

## Sprint 5 — portal administrativo

Aceda a [http://localhost:8080/admin/](http://localhost:8080/admin/) após reconstrução via Docker Compose. Crie operadores explicitamente com o comando provision_operator. Consulte [guia Sprint 5](docs/18-sprint-5.md) e [contrato API](contracts/sprint5-api.md). Finanças exclusivamente sandbox.

## Sprint 6 — Fiabilidade e engagement

Notificações, avaliações, reclamações, monitorização, backups com restore de teste e staging local isolado. Ver [Sprint 6](docs/19-sprint-6.md) e [APIs](contracts/sprint6-api.md). Sem entrega push ou pagamentos reais por defeito.

## Sincronização Docker/GHCR

## Sincronização Docker/GHCR

O incidente Defender foi encerrado como falso positivo. Ver [registo do incidente](docs/incidents/defender-wacatac.md). A sincronização e o deployment continuam sujeitos às verificações pendentes em [Security Hardening](docs/22-security-hardening.md).

Consulte [20-ghcr-local-sync.md](docs/20-ghcr-local-sync.md) para canais, instalação Windows, backups e rollback.
