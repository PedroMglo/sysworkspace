# Configuração local das ferramentas de desenvolvimento

Revisto em 22-10-2026. manifests/applications.json é a fonte única das políticas
de preservação dos três namespaces; os componentes relacionam aplicação, gestor
global quando existente e este procedimento. A atribuição é uma decisão administrativa,
sem afirmar quem criou/escreve os bytes instalados ou que uma configuração foi adotada.

## Consultar e localizar

```sh
sysworkspace inspect semgrep --json
sysworkspace inspect poetry --json
sysworkspace inspect bruno --json
sysworkspace inspect observed-config:.semgrep --json
sysworkspace inspect observed-config:pypoetry --json
sysworkspace inspect observed-config:bruno --json
sysworkspace paths semgrep --json
sysworkspace coverage --pending --json
```

paths deriva application_local_locations das políticas do catálogo: paths relativos
a HOME, sem resolver overrides XDG/da aplicação ou afirmar presença. source=null e
deployment=false distinguem preservação de um ficheiro a instalar.

Estas consultas são offline. A baseline publica só nomes/tipos/classificação;
observar um diretório não prova a aplicação instalada, o path ativo ou credenciais.
A revisão nativa limitou-se a lstat dos três nomes XDG, sem listar os diretórios,
resolver symlinks, abrir conteúdos, executar aplicações ou testar autenticação.

## Semgrep

O scanner tem instalação global uv já declarada em manifests/tooling.json; esse
manifesto conserva a versão e o gestor tooling. A política nova não altera a
instalação nem introduz scanner, daemon ou execução automática. O ambiente de
validadores deste repositório conserva o seu lock separado; os ambientes locais
dos outros projetos também não passam para o gestor global.

O código upstream documenta HOME/.semgrep ou XDG_CONFIG_HOME/.semgrep quando o
diretório XDG é válido. SEMGREP_SETTINGS_FILE pode mudar o input efetivo. O schema
de settings inclui token e identidade, além de estado de métricas; não o copiar
para o Git. Logs e estado local também são preservados. Não se consultaram valores
dessas variáveis ou ficheiros; a política cobre apenas o namespace observado.

Para alterar regras ou executar scans, usar o projeto responsável, revendo política
de upload/autenticação e o âmbito dos resultados. Para mudar a ferramenta global,
editar a declaração tooling, rever o plano e validar a versão explicitamente;
não executar scans ou login como parte de inventory. A validação desta política
é pelo catálogo/testes sem abrir settings. Recuperar autenticação pelo mecanismo
local da aplicação/gestor de segredos; sysworkspace não restaura tokens ou identidade.
Recuperação da ferramenta segue [tooling](../../docs/WORKSTATION.md#ferramentas-e-extensões), sem promessa de
rollback de resultados ou da conta remota.

## Poetry

O namespace global Linux é XDG_CONFIG_HOME/pypoetry por omissão, com override
POETRY_CONFIG_DIR. config.toml é configuração global; auth.toml pode guardar
autenticação quando keyring não está disponível. O namespace observado não foi
aberto. A sua classificação publicada OBSERVED não prova que os conteúdos sejam
públicos ou que auth.toml exista; preservá-lo evita transformar um diretório em
configuração desejada ou capturar credenciais por engano.

Não se declarou instalação global ou versão do Poetry por existir este nome.
O executável pode pertencer a um ambiente de projeto. poetry.toml, pyproject.toml,
poetry.lock, venvs, fontes e dependências continuam sob o respetivo projeto.

Alterações globais são deliberadas e podem afetar vários projetos; rever primeiro
a origem efetiva e documentar uma seleção de valores publicáveis antes de criar
uma entrada HOME. Não usar poetry config --list como inventário público: pode
expor dados de fontes ou autenticação. Validação e recuperação das preferências
locais pertencem ao Poetry e ao backup privado revisto; identidades/keyring são
separados. Este repositório não faz export, restore ou migração desses ficheiros.

## Bruno

O cliente API usa Electron e electron-store. O nome de aplicação upstream é bruno,
e as preferências incluem campos de proxy/autenticação e referências a certificados.
userData pode ser alterado em desenvolvimento. A política para .config/bruno
preserva o namespace observado; não prova o path efetivo, versão ou origem do
AppImage, que mantém revisão independente. Nenhum pacote ou artefacto é instalado.

O [AppImage selecionado](BRUNO.md) tem depois correspondência com um candidato
público e um leitor de ficheiro completo. Isso não muda esta política privada,
revela perfis ou transforma a versão em requisito de instalação.

Coleções, pedidos e ambientes são ficheiros dos projetos, incluindo os seus .env;
não os importar, exportar ou gerir por sysworkspace. Para alterar preferências do
cliente, usar a aplicação no âmbito pretendido, com backup privado quando necessário.
Uma seleção futura de preferências globais exige rever campos públicos e manter
contas, stores, cookies, tokens, certificados e ligações fora do Git. Não abrir o
cliente para validar esta política; catálogo/testes bastam. Recuperação de dados
e autenticação usa a aplicação, o projeto ou armazenamento privado apropriado;
os journals HOME/system não contêm nem restauram esses stores.

## Go, Matplotlib, Jadx e Lazydocker — 23-10-2026

O componente development-local-state preserva quatro namespaces pelo contrato
existente, sem novos pacotes/targets ou preferências desejadas. São decisões
administrativas sobre o estado restante; não identificam o criador histórico,
versão instalada, conteúdo ou path efetivo. As consultas são offline:

```sh
sysworkspace inspect development-local-state --json
sysworkspace paths development-local-state --json
sysworkspace inspect observed-config:go --json
```

| Namespace / finalidade | Contrato confirmado upstream e responsabilidade |
| --- | --- |
| go — defaults do comando Go | [EnvFile](https://go.dev/src/cmd/go/internal/cfg/cfg.go) usa go/env na raiz de configuração, GOENV explícito ou off; defaults GOROOT são separados. Preferências globais ficam na aplicação/utilizador. go.mod, go.sum, módulos e builds pertencem aos projetos. |
| matplotlib — personalização gráfica Python | [MPLCONFIGDIR](https://matplotlib.org/stable/install/environment_variables_faq.html) pode alterar a raiz; os defaults Linux distinguem configuração/cache e admitem fallback temporário. Não importar a biblioteca para descobrir paths; o ambiente Python continua no seu projeto. |
| jadx — preferências da ferramenta de análise | [DirsLoader](https://raw.githubusercontent.com/skylot/jadx/master/jadx-commons/jadx-app-commons/src/main/java/jadx/commons/app/JadxCommonFiles.java) separa configuração/cache e aceita overrides JADX_CONFIG_DIR/JADX_CACHE_DIR; a inicialização pode criar diretórios. Plugins, arquivos analisados e outputs ficam locais/no projeto. |
| lazydocker — interface para runtimes | [Configuração](https://github.com/jesseduffield/lazydocker/blob/master/docs/Config.md) e [resolver](https://raw.githubusercontent.com/jesseduffield/lazydocker/master/pkg/config/app_config.go) descrevem config.yml, CONFIG_DIR e compatibilidade de diretórios. Inicializar pode criar estado; templates/comandos podem atuar nos workloads. Não iniciar a TUI ou contactar daemons como inventário. |

Para alterar preferências, primeiro confirmar privadamente versão, raiz e âmbito
efetivos. Usar a interface nativa revista com backup privado, sem capturar configs
inteiras ou valores de ambiente. Uma seleção global publicável exige fonte/keys
e gestor exclusivos, plano e ensaio de recuperação; a política atual não os cria.
Validação desta preservação usa catálogo/check/testes sem executar as ferramentas.
Restauro de preferências privadas pertence à aplicação/backup apropriado; os
journals HOME/system não guardam esses bytes. Para reverter só a decisão, retirar
a política em applications.json e repetir os validadores, sem apagar estado local.
O [runtime global](../containers/HOST.md) conserva responsabilidades separadas;
nenhum Compose, imagem, volume, módulo ou ambiente de projeto é adotado aqui.
O [programa Lazydocker](../containers/LAZYDOCKER.md) tem receita pública própria,
sem duplicar esta política local ou pedir operação sobre os runtimes.

## Limites e evolução

Estas políticas atribuem preservação do restante estado a cada aplicação. Não
acrescentam ficheiros de deployment, serviços, dependências globais ou intenções
de instalação. As classificações observadas são conservadas, incluindo SENSITIVE
para .semgrep/bruno; uma política não valida bytes nem fecha a origem dos binários.
Uma futura adoção seletiva precisa de um único escritor, plano/validação e
recuperação próprios. Segredos e ambientes de projetos continuam separados.

Fontes primárias: [ambiente Semgrep fixado](https://github.com/semgrep/semgrep/blob/v1.168.0/cli/src/semgrep/env.py),
[schema/settings](https://github.com/semgrep/semgrep/blob/v1.168.0/cli/src/semgrep/settings.py),
[configuração Poetry](https://python-poetry.org/docs/configuration/),
[credenciais Poetry](https://python-poetry.org/docs/repositories/),
[Bruno package](https://github.com/usebruno/bruno/blob/main/packages/bruno-electron/package.json),
[preferências Bruno](https://github.com/usebruno/bruno/blob/main/packages/bruno-electron/src/store/preferences.js)
e [userData](https://github.com/usebruno/bruno/blob/main/packages/bruno-electron/src/index.js).
As referências upstream descrevem contratos, não identificam a versão instalada.

As consultas e limites têm testes offline e passaram pelo launcher fora do checkout.
[Resultados da revisão](../../docs/VALIDATION.md#estado-local-e-consulta-de-ferramentas-globais--22-10-2026).

## Crossnote: configuração global e fronteira dos notebooks

development-local-state preserva o namespace global crossnote, sem novos pacotes,
targets ou gestor de notas. A [documentação upstream](https://shd101wyy.github.io/crossnote/)
distingue configuração global XDG/crossnote dos inputs .crossnote por notebook,
e admite configurações/scripts, exportação e servidores. Não importar a biblioteca,
abrir previews, executar código, iniciar serve ou correr npx para descobrir o
estado. Inputs, dependências e dados dos notebooks continuam nos seus projetos.

A [fonte do Notebook](https://github.com/shd101wyy/crossnote/blob/develop/src/notebook/index.ts)
também distingue opções fornecidas pelo host e inputs do notebook. Isso não prova
o cliente, versão ou raiz efetivos desta conta, nem atribui o namespace inteiro
ao VS Code. A consulta RPM de 23-10 não encontrou o nome crossnote; uma biblioteca
de extensão ou projeto pode existir sem esse RPM. Não se enumeraram extensões
privadas, seguiram symlinks ou leram notas/config.js/head.html.

inspect observed-config:crossnote e paths development-local-state localizam a
política. Os campos VS Code já selecionados conservam HOME; esta decisão não
alarga a seleção. Alterar/restaurar os restantes inputs exige backup privado
revisto e validação no cliente/versão certos. Não executar scripts do backup
durante inventário; rollback HOME não restaura os notebooks ou esses conteúdos.
