# DevSecOps, operação e plano de entrega
## Ambientes
Local: Docker Compose Postgres + API dev e Expo; PSP/SMS mock. Staging: dados fictícios, infraestrutura separada, sandbox PSP autorizada. Produção: sem dados de staging, secret manager, acesso restrito, deploy aprovado, observabilidade. Definir provider AWS/Azure e região considerando latência, custo, requisitos legais, contratos e operação. Sem recursos cloud provisionados nesta fase.

## Roadmap proposto (estimativa a reavaliar)
| Fase | Semanas | Entregável e gate |
|---|---:|---|
| 0 | 1–2 | validar PRD/SRS, decisões P0, repo/CI |
| 1 | 3–5 | backend identity, catálogo, profissional, availability; testes |
| 2 | 6–8 | reserva completa, fluxo mobile cliente/profissional e portal base |
| 3 | 9–11 | pagamentos simulados, ledger, suporte e notificação; sandbox só se disponível |
| 4 | 12–14 | testes de integração, segurança, recuperação, dispositivos e UAT |
| 5 | 15–18 | PSP real aprovado, piloto limitado, observar e lançar progressivamente |
Dependências: disponibilidade de equipa, documentação PSP, contratação, verificação, aprovação jurídica. Não compromete datas de lançamento.

## Git workflow
main protegida, PR obrigatório, CI verde e revisão; branches feature/KZY-###-slug, fix/..., docs/...; conventional commits; tags v0.x; releases com notas, evidência e migração. CODEOWNERS a configurar depois de conhecer membros. Nunca force push main. Issues ligadas aos IDs FR/NFR e critérios.
## Operação
Runbooks: falha API (ver latência/erros; pausar mudanças; rollback); PSP indisponível (bloquear novas cobranças/retry seguro; reconciliar); incidente segurança (conter, preservar evidência, revogar, notificar conforme processo aprovado); incidente físico/assédio (parar serviço, apoio humano e encaminhamento adequado); restore (backup verificado, staging, validação de checksum e autorização). On-call, contactos e SLAs reais pendentes.
## Monitorização
API request rate/latência/erro, fila outbox, conflitos de reserva, pagamentos pendentes, discrepâncias de ledger, falhas OTP, taxa de aceitação e suporte. Alertas por impacto e tendência. Sem dados de cartão, OTP ou endereço nos logs. SLO e orçamento de erro aprovados antes de go-live.
