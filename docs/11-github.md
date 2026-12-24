# Publicação no GitHub
Repositório sugerido: `kazy`, privado, no proprietário que Nurdine indicar.

## Publicar com GitHub CLI no computador autenticado
1. Descompactar Kazy-Engineering-Baseline.zip. Para manter a história exacta, clonar o bundle: `git clone Kazy.bundle kazy`.
2. `cd kazy`; `git remote remove origin` (remove só a referência local ao bundle, não conteúdo). Verificar `git status` e `git log -1`.
3. `gh auth login` no terminal próprio; autorizar pelo browser. Verificar a conta com `gh auth status`.
4. Criar repositório privado somente após confirmar o proprietário: `gh repo create kazy --private --source=. --remote=origin --push`. Para organização, usar `OWNER/kazy`. Não executar se já existe: confirmar URL e estado com o dono, sem sobrescrever branches.
5. No GitHub configurar protecção de main (PR, revisão, CI), acesso de colaboradores mínimo, secret scanning e Dependabot quando disponíveis no plano. Sem PAT em ficheiros ou chat.
6. Criar issues a partir de docs/backlog.csv; usar ID e título como chaves, labels P0/P1/P2, milestones Sprint 0–7. Não afirmar issues criadas até verificar no GitHub.
7. Validar Actions > Validate planning baseline; ajustar workflow quando aplicações forem implementadas.
