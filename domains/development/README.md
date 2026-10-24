# Desenvolvimento global

[Runtimes Python da conta](PYTHON-RUNTIMES.md) distingue instalações uv observadas,
seletores globais desejados e ambientes dos projetos, com importação explícita de
metadados sem probes de intérpretes.

[Ferramentas pipx](PIPX.md) usam o recibo do gestor para identificar o pacote global
sem executar a aplicação, exportar fontes privadas ou adotar os seus ambientes.

[Instaladores nativos de CLI](NATIVE-CLIS.md) documentam os links Claude/Codex/HF,
o candidato Claude e a separação de programas, preferências e estado privado.

[Copilot global](COPILOT.md) tem uma vista própria e verificação de arquivo opaco.
O candidato histórico não coincide em tamanho com o ELF atual, cuja versão
continua por confirmar; instruções HOME e dados privados conservam gestores distintos.

Este domínio reúne preferências VS Code/Neovim, o lançador `projeto`, o exemplo de
configuração e a integração Projetos da barra. HOME é instalado por manage; pacotes
são selecionados nos grupos dev/dev-extra/tex. Ferramentas globais e extensões são
de tooling; os seus metadados e drift distinguem presença, versão e origem.

Consultar `paths --domain development`, `inspect vscode`, `list packages` e drift.
O código, lockfiles, venvs, Compose, dados e ferramentas locais de cada projeto
continuam nesse projeto. `projetos.example.toml` é um exemplo, não uma adoção dos
ambientes. Diretórios externos de preferências são preservados conforme o manifesto.

Os dois outputs Neovim do DMS ficam em `seeds/nvim/`: o gestor cria-os apenas
quando ausentes e não captura nem substitui a geração posterior. Consultar
`paths home:.config/nvim/colors/dms.lua` e
`paths home:.config/nvim/lua/lualine/themes/dms.lua` para o mapeamento.
Matugen é o escritor posterior; o contrato, recuperação e limites da prova
estão no [ADR 0014](../../docs/adr/0014-terminal-theme-seeds.md#extensão-aos-outputs-neovim).

Alterar a origem selecionada, rever os planos de HOME/packages/tooling e validar
restauro isolado. Versões atualizadas são informação; origens uv manuais precisam
de revisão, nunca são promovidas automaticamente. Recuperação em
[RECOVERY](../../docs/RECOVERY.md), com os limites de rollback de pacotes/tooling.

A instalação global [Antigravity](ANTIGRAVITY.md) tem referência histórica 1.4.1,
candidato opcional 1.4.7 e preservação manual da entrada atual, cuja versão
continua desconhecida. inspect antigravity-native localiza programa/receitas sem
incluir o alvo HOME da aplicação google-cli. Não captura contas, hooks ou projetos.

[DBeaver](DBEAVER.md) tem uma receita de candidato RPM manual e verificação pela
CLI, sem novo requisito de instalação ou captura de ligações/workspaces privados.

[Semgrep, Poetry e Bruno](GLOBAL-TOOL-STATE.md) têm políticas de preservação e
procedimentos para o estado global da conta. A instalação Semgrep já declarada
conserva tooling; tokens, stores e ambientes dos projetos ficam separados.
O [AppImage Bruno](BRUNO.md) tem candidato de bytes fixados, verificável por prepare
sem executar ou instalar o cliente. A vista bruno conserva a sua identidade e a
política do estado privado.

O mesmo [guia](GLOBAL-TOOL-STATE.md#go-matplotlib-jadx-e-lazydocker--23-10-2026)
documenta a preservação de Go, Matplotlib, Jadx e Lazydocker, com caminhos,
overrides e recuperação privada. O componente development-local-state não
instala ferramentas ou transforma ambientes, módulos e workloads em requisitos.

[Microsoft Fabric CLI](FABRIC-CLI.md) reúne instalação global uv, pedido Python
portátil e um campo JSON público em fragments/fab. Autenticação, cache, contextos
e recursos cloud não são capturados nem geridos por este repositório.


## Restante configuração Neovim

inspect nvim e paths nvim relacionam o pacote global já declarado, os dois seeds
e a política de preservação do restante namespace em applications.json. Não
executam init.lua, plugins, LSPs ou clientes de pacotes. O
[manual upstream](https://raw.githubusercontent.com/neovim/neovim/master/runtime/doc/starting.txt)
distingue as raízes XDG e NVIM_APPNAME; o path convencional não prova a raiz nativa.
Projetos, configurações externas e respetivos gestores conservam o seu âmbito.

O Git cria apenas os dois temas quando ausentes; não reconstrói o editor pessoal
com todos os plugins ou preferências. Esses inputs exigem revisão pública e
seleção explícita, ou recuperação pelo seu repositório/backup privado. Não copiar
nvim recursivamente ou seguir links para resolver a lacuna. Alterações dos seeds
usam o plano e rollback HOME existentes; retirar a política reabre só a revisão
administrativa, sem remover os ficheiros da máquina.

## GitHub CLI e registo de projetos

`inspect github-cli` relaciona o pacote `gh` já declarado no grupo dev com o input
público `50-config-layout.conf`, cuja fonte pertence ao domínio system. O contrato
[GH_CONFIG_DIR](https://cli.github.com/manual/gh_help_environment) seleciona
`.config/GitHub/gh`; o ambiente pode sobrepor outros valores. A política preserva
o restante namespace GitHub como SENSITIVE, sem ler hosts.yml, tokens, keyrings,
extensões ou identidade ativa. Não prova qual o processo que o escreveu.

`paths github-cli` encontra o input; alterá-lo exige o plano e rollback HOME
existentes. Restaurar esse input não restaura autenticação: recuperar a conta
localmente pelo [procedimento nativo](https://cli.github.com/manual/gh_auth_login)
e armazenamento seguro, sem exportar credenciais para Git.

`inspect project-launcher` relaciona somente o helper global `projeto`, o exemplo
publicável e a política de preservação de `projetos.toml`. O helper resolve
PROJETOS_CONFIG, depois XDG_CONFIG_HOME e HOME/.config; o nome observado não prova
o caminho efetivo nem o conteúdo. A configuração pessoal e os seus backups ficam
locais. Não executar init/verificar/ações durante inventário: podem enumerar pastas
ou iniciar programas. Reconstruir o helper/exemplo usa HOME; reconstruir projetos,
ambientes e dados cabe aos respetivos repositórios, sem os promover ao anfitrião.

[ChatGPT desktop](CHATGPT-DESKTOP.md) reúne o RPM/canal global e paths vendor,
sem adotar perfis autenticados ou inventar um artefacto fixado. Consultar
inspect/paths chatgpt-desktop; DNF/RPM conserva as atualizações.

[Gitleaks, Actionlint, ShellCheck e Trivy globais](NATIVE-TOOLS.md) têm preservação manual explícita,
separada da cache de validadores do projeto. inspect binary:gitleaks mostra a
decisão sem declarar provider, instalação global ou integridade atual.
