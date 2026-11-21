# Erros Lua de workspaces após Hyprland 0.57

O aviso `hl.timer callback: conf/workspaces.lua:66: attempt to compare number
with nil` foi reproduzido na sessão com `spatial.cleanup()`. A sessão tinha
workspaces numerados e `special:minimized`, cujo `id` Lua era `nil`.

Na [implementação 0.57](https://github.com/hyprwm/Hyprland/blob/v0.57.0/src/config/lua/objects/LuaWorkspace.cpp),
`id` só é preenchido para IDs numerados. A política local gere workspaces
numerados; deve ignorar os especiais e nomeados antes de comparar IDs. A mesma
proteção aplica-se à reposição por monitor e aos atalhos de navegação. Num
workspace ativo sem ID numérico, a navegação numérica termina sem efeitos.

O teste de regressão usa workspaces especiais e nomeados sem ID, executa timers,
adição de reserva e callbacks de ecrãs, e confirma que não há movimentos nem perda
de janelas. Falha com a fonte anterior e passa com a correção.

## Aplicação e recuperação

Foi revisto o plano HOME com seleção exata de `conf/workspaces.lua` e
`conf/binds.lua`. `workspaces.lua` foi aplicado pelo gestor HOME, com backup
`~/.local/state/hyprland-setup/backups/repo-20261109-215556-8d8q0mu5`.

O ficheiro ativo `binds.lua` tinha uma preferência local diferente da fonte no
atalho SUPER+A (`pets-system quickSettings`). Para a preservar, foram substituídas
apenas as duas verificações de ID revistas, após validar a presença única de
cada expressão original. O backup completo desse ficheiro ficou privado em
`~/.local/state/hypr/lua-runtime-fix-1794261371843627033/binds.lua`.
A fonte versionada mantém a sua preferência anterior para SUPER+A.

Para recuperar `workspaces.lua`, usar `scripts/manage.py rollback --backup`
com o backup indicado, respeitando a verificação de alterações posteriores.
Para `binds.lua`, rever o diff com a cópia privada e repor apenas as duas
verificações se existirem edições posteriores. Recarregar a configuração depois.

## Validação

Após `hyprctl reload config-only`, `configerrors` ficou vazio. Na sessão real,
`spatial.cleanup()` devolveu a reserva 10 e todos os callbacks `ecras.ao_mudar`
terminaram normalmente, com `special:minimized` ainda presente. Não surgiram
novos erros de runtime no rolling log durante essa verificação.

Os 15 testes Lua passaram; `scripts/check.py` e Ruff passaram. A execução geral
correu 2075 testes (28 omitidos) e detetou também divergências de hashes no
trabalho Coucou concorrente. Esse trabalho não foi alterado nem incluído nesta
correção. Os contratos de hashes dos dois ficheiros Lua corrigidos foram
atualizados no fixture de alterações revistas; os testes de layout e workspaces
foram repetidos numa cópia isolada de HEAD com apenas esta correção.
