# GHCR local: retenção de segurança

O mecanismo de sincronização automática no Windows está suspenso após a detecção Defender associada ao ZIP. O código não regista tarefas, nem executa a actualização sem aprovação de um SHA completo. Não restaurar o ZIP nem desactivar protecções. Consultar [Security Hardening](22-security-hardening.md) antes de considerar uma instalação.

## Fluxo
- PRs testam sem publicar. A branch do PR #11 só pode publicar o canal de ensaio preview-pr11; o CLI local aceita apenas development e staging.
- O pipeline verifica integração, recuperação, ensaios sintéticos, análise estática de código, auditoria de dependências e análise de imagens. As imagens por digest e o manifesto requerem atestados privados de proveniência. Se o serviço de atestados não estiver disponível, nenhuma promoção do ponteiro ocorre.
- O lock Python com hashes SHA-256 das wheels Linux x86_64 / CPython 3.12 é obrigatório e testado em CI. O workflow não deve inferir autorização de deployment a partir de checks verdes.
- Development e Staging preservam a independência das bases de dados e dos volumes. Não se criam ou promovem branches neste sprint.

## Operação futura (não autorizada neste momento)
- Só após autorização explícita, incident clearance, revisão independente dos scripts e configuração segura da identidade de backup age (fora da árvore de código), a execução manual pode ser avaliada. O agente exige SHA completo aprovado, atestado do workflow esperado, branch esperada e runners GitHub-hosted. Sem execução automática.
- O estado e backups cifrados ficam em local-data/ghcr por projecto. Proteger a pasta com ACL no Windows e guardar uma cópia separada e protegida da identidade de recuperação; não transmitir nem publicar chaves. Não apagar backups antigos. Backups anteriormente não cifrados requerem uma migração de segurança individual, não são aceites para rollback automático.
- O agente não recria a base PostgreSQL durante actualizações, verifica o backup cifrado antes da alteração de dados, restaura num DB separado e preserva a base que falhou em quarentena. A reversão manual exige avaliação de impacto e aprovação. As escritas em quarentena não são mescladas automaticamente.
- Não executar scripts antigos de actualização em paralelo; não remover volumes nem alterar o .env. A adoção de instalações ZIP está descrita em [21-adopcao-zip.md](21-adopcao-zip.md), sujeita a este novo bloqueio.
