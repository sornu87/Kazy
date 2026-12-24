# GitHub → GHCR → Docker Desktop (Development e Staging)

## Fluxo

- Push em `develop` testa a integração, a recuperação, o desempenho e a auditoria de dependências antes de publicar Development.
- Push em `staging` exige os mesmos controlos; ambos os canais falham fechados. A auditoria do Sprint 6 identificou vulnerabilidades; o PR #11 actualiza as dependências e mantém a auditoria Python e npm, além de auditar as versões realmente instaladas na imagem API antes de actualizar o ponteiro.
- As imagens Linux amd64 da API/worker e do frontend/admin são publicadas em `ghcr.io/sornu87/kazy-api` e `ghcr.io/sornu87/kazy-web`, etiquetadas por commit. O workflow testa as imagens por digest, depois publica `kazy-release:development` ou `kazy-release:staging` com ambos os digests. O agente nunca executa a imagem do manifesto, apenas lê o JSON.
- Não há runner privilegiado, webhook público ou porta Docker exposta. O Windows consulta o GHCR a cada 5 minutos se o utilizador estiver autenticado e o Docker Desktop estiver activo. Os canais não são produção.

## Configuração inicial (Windows)

1. Obter a branch publicada no checkout local (guardar alterações próprias antes). Não sobrescrever `.env` ou `.env.staging`; manter as chaves originais. Confirmar o nome do projecto com `docker compose ls`; por defeito `kazy` e `kazy-staging`. Não criar outro projecto com as mesmas portas.
2. Instalar Docker Desktop (Linux containers), Compose v2 actualizado, Git e Python 3.11+ no PATH. Iniciar e verificar os *stacks existentes* antes de instalar: o agente recusa adoptar ambientes parados, incompletos ou sem configuração original. Se ainda não existe Staging, seguir a inicialização do Sprint 6 em docs/19-sprint-6.md. Nunca executar `down -v` nos ambientes locais.
3. Aguardar workflow GHCR verde. Em GitHub Packages confirmar que os 3 packages estão privados e que a conta tem acesso de leitura. Criar PAT **classic** com apenas `read:packages` e expiração adequada. No PowerShell, executar `docker login ghcr.io -u sornu87` e inserir o PAT na prompt de password (não na linha de comando, não no chat). O Docker Desktop deve guardar credenciais no credential helper do utilizador. Sem PAT de escrita.
4. Na raiz do checkout, testar manualmente:

```powershell
python scripts/sync-ghcr.py --channel development --status
python scripts/sync-ghcr.py --channel staging --status
python scripts/sync-ghcr.py --channel development
powershell -File scripts/install-ghcr-sync.ps1
```

Se a política de execução Windows bloquear o script, usar a política de scripts aprovada pelo administrador; não alterar política global. Para nome Development diferente, acrescentar `--project NOME` ao agente e `-DevelopmentProject NOME` ao instalador. Staging é sempre `kazy-staging`. Não mover o checkout enquanto as tarefas estiverem registadas.

## Endereços

| Ambiente | App | Admin |
|--|--|--|
| Development | http://localhost:8080 | http://localhost:8080/admin/ |
| Staging | http://localhost:8082 | http://localhost:8082/admin/ |

## Operação, backup e rollback

- Antes de cada actualização: verificar serviços existentes, guardar referências locais e IDs exactos das três imagens anteriores (API, worker e web), descarregar as novas imagens, parar web/worker/API, criar dump PostgreSQL e registar SHA-256 e tamanho. Não actualizar nem recriar o Postgres. O dump só é aceite se `pg_restore --list` passar. No rollback são verificados tamanho, SHA-256 e IDs das imagens antes da recuperação. Instalações legadas podem ter builds API/worker distintos; preservam-se ambos sem reconstruir ou trocar serviços antes do backup. Após adopção, divergência face ao estado registado bloqueia a sincronização; uma release GHCR não aceita um worker separado.
- Uma cópia diária consistente é criada mesmo se o GHCR estiver inacessível, desde que o stack esteja saudável. Diretório `local-data/ghcr/<project>/` contém backups, manifesto, estado e logs. A retenção é intencionalmente manual: monitorizar espaço e copiar dumps + chaves .env separadamente para armazenamento externo cifrado. Nunca publicar estes ficheiros no GitHub. O dump não substitui recuperação de chaves, ficheiros ou DR off-site.
- Iniciar API nova, aguardar readiness, depois worker/web e verificar admin e gateway. Em caso de falha, restaurar dump num DB novo, trocar nomes numa única transacção, conservar o DB que falhou em `kazy_failed_<token>`, iniciar imagens anteriores e bloquear o candidato. Se o rollback falhar, parar e investigar; estado pendente e backup ficam preservados. Não se elimina a base de dados original.
- **Rollback manual tem impacto de dados:** repõe o snapshot anterior à actualização. Escritas posteriores ficam no DB de quarentena, não são automaticamente mescladas. Fazer manutenção fora de uso e avisar utilizadores. Não usar com dados reais/produção.
- Estado pendente após interrupção requer inspeção e recuperação explícita. Não apagar `sync.lock` sem confirmar que não há processo de sync ativo. Não executar o script antigo `local.ps1 -Action Update` em paralelo; alterações de topologia Compose exigem atualização manual do checkout, validação e reinstalação das tarefas. As imagens e dados não são eliminados automaticamente; não executar image/volume prune indiscriminadamente.

```powershell
# Ver estado e saúde
python scripts/sync-ghcr.py --channel development --status
python scripts/sync-ghcr.py --channel staging --status
# Desactivar tarefas antes de rollback manual ou manutenção
powershell -File scripts/install-ghcr-sync.ps1 -Action Remove
# Confirmar impacto e efectuar rollback
python scripts/sync-ghcr.py --channel development --rollback
# Repetir candidato bloqueado apenas após investigação
python scripts/sync-ghcr.py --channel development --retry
# Reinstalar agendamento quando pronto
powershell -File scripts/install-ghcr-sync.ps1
```

## Promoção e segurança

Criar/proteger as branches `develop` e `staging` após revisão dos PRs anteriores. Promover por PR de develop para staging, incluindo a correção das vulnerabilidades e checks aprovados. Restringir quem pode escrever nestas branches e alterar os workflows (uma imagem publicada pode executar código local no container). A branch do PR publica exclusivamente o canal de ensaio `preview-pr11`; os agentes locais aceitam apenas Development/Staging. Os testes de CI descartam somente os seus próprios volumes. A publicação de Development é para ambiente local sandbox, não constitui aprovação de segurança. Tanto Development como Staging permanecem inalterados se a auditoria falhar. O workflow PR testa sem publicar; só pushes nas branches permitidas publicam. O ponteiro é lido novamente do GHCR e comparado com os digests e o commit publicados. Packages não devem ser tornados públicos.

A sincronização não instala Docker nem liga o computador quando está desligado. Não altera a configuração local nem actualiza automaticamente a topologia Compose. API e web são publicados para x64; ARM64 requer build e testes adicionais.

## Correcção PR #11

A primeira execução falhou porque o Compose construiu imagens API/worker independentes. O ensaio CI cria um worker legado inequivocamente distinto, executa uma versão candidata com API/worker comuns, injecta uma falha pós-arranque e confirma o rollback das três imagens originais, os dados restaurados, os dados de quarentena e o mesmo container PostgreSQL. A auditoria Python exigiu cryptography >=50.0.0 e DRF >=3.18.2; actualizaram-se para versões corrigidas. A auditoria npm também foi mantida, com overrides transitivos dirigidos e Node 22+ para desenvolvimento móvel.

Para instalações ZIP legadas sem worker, ver [plano de adopção segura](21-adopcao-zip.md). O canal do PR nunca muda os dois canais permanentes.
