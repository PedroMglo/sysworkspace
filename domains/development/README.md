# Desenvolvimento global

Este domínio reúne preferências VS Code/Neovim, o lançador `projeto`, o exemplo de
configuração e a integração Projetos da barra. HOME é instalado por manage; pacotes
são selecionados nos grupos dev/dev-extra/tex. Ferramentas globais e extensões são
de tooling; os seus metadados e drift distinguem presença, versão e origem.

Consultar `paths --domain development`, `inspect vscode`, `list packages` e drift.
O código, lockfiles, venvs, Compose, dados e ferramentas locais de cada projeto
continuam nesse projeto. `projetos.example.toml` é um exemplo, não uma adoção dos
ambientes. Diretórios externos de preferências são preservados conforme o manifesto.

Alterar a origem selecionada, rever os planos de HOME/packages/tooling e validar
restauro isolado. Versões atualizadas são informação; origens uv manuais precisam
de revisão, nunca são promovidas automaticamente. Recuperação em
[RECOVERY](../../docs/RECOVERY.md), com os limites de rollback de pacotes/tooling.

A instalação global Antigravity tem proveniência manual em
`recipes/antigravity-cli.json`, consultável por `inspect google-cli`. Não captura
credenciais, hooks privados ou ambientes dos projetos.
