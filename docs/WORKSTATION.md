# Gerir e reproduzir o Fedora

O repositório `sysworkspace` inclui a estação Fedora: aplicações, pacotes,
configurações, serviços e desktop. Os gestores de
HOME, pacotes e sistema continuam a ser os responsáveis por aplicar as mudanças.
`scripts/workstation.py` oferece uma entrada comum e observa as peças que ainda
não estão declaradas.

## Estado desejado e estado observado

| Informação | Fonte | É restaurada? |
| --- | --- | --- |
| Grupos de pacotes e versões capturadas | `manifests/packages.json` | sim, com DNF e os repositórios declarados |
| Aplicações Flatpak e remotes | `manifests/flatpak.json` | sim, pelas regras do gestor de pacotes |
| Ficheiros e preferências revistas | `manifests/files.json`, `domains/*/home/`, `domains/*/profiles/` | sim, com backup e rollback |
| Configuração e ações do sistema | `manifests/system.json`, `domains/*/files/` | sim, pela transação privilegiada |
| Relação entre app, pacotes, ficheiros e passos locais | `manifests/applications.json` | catálogo, validado contra os outros manifestos |
| Todos os RPM, pedidos DNF, Flatpak e estados de unidades | `local/snapshots/*.json` | inventário para comparar e adotar |
| Inventário partilhável e decisões de cobertura | `manifests/observed/`, `manifests/capture-policy.json` | metadados e exclusões justificadas |
| Ferramentas e extensões | `manifests/tooling.json` | VS Code, uv e npm por tipo; Python user como referência |

Os grupos adicionais `seguranca`, `shell`, `dev-extra`, `virtualizacao`, `backup`
e `diagnostico` são opcionais. `desktop-base` continua a ser o único grupo
instalado por omissão. `--todos` seleciona todos os grupos declarados, não todos
os pacotes encontrados na máquina. Os grupos `hardware-*` ficam fora de
`--todos`; selecionar explicitamente com `--grupo` após rever o hardware.

A captura declara 282 pacotes em 23 grupos e regista todos os RPM instalados,
os estados das unidades e uma decisão para cada pacote pedido explicitamente.
Imagem live, kernels antigos, providers de repositórios, CUDA e RPMs sem origem
reproduzível têm motivos explícitos no inventário.

## Antes e depois de alterar o sistema

```sh
python3 scripts/workstation.py status
python3 scripts/workstation.py snapshot --output local/snapshots/antes.json

# Instalar uma app ou fazer uma alteração pretendida no sistema.

python3 scripts/workstation.py snapshot --output local/snapshots/depois.json
python3 scripts/workstation.py diff local/snapshots/antes.json local/snapshots/depois.json
python3 scripts/workstation.py discover
python3 scripts/capture_inventory.py --write  # atualizar metadados versionados
```

O inventário lê a base RPM, os pedidos DNF com `--cacheonly`, os IDs das apps
Flatpak, os nomes/estados de unidades e os nomes das entradas de `.config` e
`.local/bin`. Só os ficheiros já declarados são lidos para comparar os hashes.
Não exporta os conteúdos das configurações descobertas, o ambiente dos serviços,
o dconf completo, perfis de browsers, keyrings ou dados das apps.
O inventário de serviços publicado em Git omite unidades transitórias com
identificadores de processos/sessões; os snapshots locais conservam-nas para
diagnóstico. Unidades persistentes, mascaradas e de autostart continuam incluídas.

Falhas de recolha aparecem como **indisponível**, nunca como uma instalação vazia.
Por exemplo, um bus de sessão inacessível não significa que todos os serviços do
utilizador foram removidos. A comparação preserva arquiteturas RPM distintas,
múltiplos kernels e instalações Flatpak de utilizador/sistema.

`status --json`, `inventory --json`, `discover` e `diff --json` permitem alimentar
outras ferramentas. Os snapshots usam permissões `0600` e o diretório `local/`
está excluído do Git. `--target-home` muda apenas o HOME observado/gerido; os
pacotes e serviços continuam a ser os da máquina onde o comando corre.

## Adotar uma aplicação

1. Identificar o pacote e o repositório de origem. `discover` lista os pacotes com
   motivo DNF `User` ainda não declarados; pacotes de grupo/base/dependência não
   são promovidos automaticamente a requisitos pessoais.
2. Pré-visualizar e depois acrescentar o pacote:

   ```sh
   python3 scripts/workstation.py track-package NOME --group apps
   python3 scripts/workstation.py track-package NOME --group apps --write
   # Grupo novo: --group produtividade --description "Apps de produtividade"
   ```

3. Rever/criar o `.repo` necessário nas origens declaradas em packages.json (`domains/packages/optional-repos/`) e associá-lo ao
   grupo em `manifests/packages.json`. Um RPM instalado por ficheiro pode precisar
   de um asset com origem e SHA-256; só declarar o nome não preserva esse RPM.
4. Acrescentar **ficheiros específicos** a `manifests/files.json`; criar as fontes
   revistas em `domains/DOMINIO/home/`, com domain/source e variantes explícitas. Usar `ini_keys: true` com um fragmento INI de chaves
   selecionadas, ou `json_keys` para selecionar campos JSON. A captura mantém
   apenas essas chaves e o restauro conserva o estado privado já existente.
5. Registar a app, os pacotes, os caminhos e os passos locais em
   `manifests/applications.json`. `scripts/check.py` verifica as referências.
6. Capturar versões e rever o diff antes de fazer commit:

   ```sh
   python3 scripts/packages.py capture
   python3 scripts/workstation.py capture --layer home    # só os comandos
   python3 scripts/workstation.py capture --layer home --write
   git diff
   ```

Não copiar `.config` recursivamente. As preferências do KeePassXC demonstram a
diferença: o ficheiro real também pode ter uma identidade privada KeeShare,
enquanto o fragmento versionado só contém preferências revistas. A cache da
seleção da YubiKey e o segredo de challenge-response ficam locais.

Capturar copia do sistema para o repositório: rever o diff primeiro para não
substituir melhorias que ainda não foram aplicadas à sessão.

`preserve_external: true` preserva um alvo cujo pai é um symlink, sem seguir a
ligação durante captura/restauro. O VS Code usa essa regra no armazenamento
externo. Num HOME novo, as preferências revistas são instaladas normalmente.

## KeePassXC no ícone da barra

O ficheiro XDG de autostart inicia o KeePassXC com `--minimized` no login
gráfico. Em Hyprland, um drop-in da unidade gerada pelo systemd ordena o
arranque depois de `dms.service` e executa `keepassxc-tray-ready`. Este helper
espera até haver um host StatusNotifier registado, para evitar uma aplicação
oculta sem ícone quando o painel ainda estava a iniciar. Fora de Hyprland,
mantém o autostart normal. A espera tem limite e o serviço tenta recuperar de
uma falha; não lança duas instâncias.

Depois de aplicar estas fontes a uma sessão existente:

```sh
systemctl --user daemon-reload
systemctl --user restart app-org.keepassxc.KeePassXC@autostart.service
systemctl --user status app-org.keepassxc.KeePassXC@autostart.service
```

A configuração versionada não escolhe um cofre nem contém credenciais. A
base de dados, os fatores de desbloqueio e a seleção da YubiKey permanecem
locais. O arranque da aplicação e o desbloqueio do cofre são operações distintas.

## Ferramentas e extensões

```sh
python3 scripts/tooling.py capture --write
python3 scripts/tooling.py plan --locked
python3 scripts/workstation.py apply --layer tooling --tool-kind vscode
python3 scripts/workstation.py apply --layer tooling --tool-kind uv
python3 scripts/workstation.py apply --layer tooling --tool-kind npm
```

O manifesto inclui 67 extensões, cinco ferramentas uv, um pacote npm e os
metadados de 225 distribuições Python do utilizador. Não exporta contas, MCP,
armazenamento de extensões nem URLs privados dos receipts uv. Origens uv não
revistas ficam manuais. `tooling.py requirements` exporta o ambiente Python
observado para reconstruir e rever num ambiente virtual separado; não modifica
o Python do sistema nem usa `--break-system-packages`.

## Reproduzir num novo Fedora

```sh
gh repo clone PedroMglo/sysworkspace
cd sysworkspace
python3 scripts/workstation.py apps
python3 scripts/workstation.py plan --todos --profile portable

# Aplicar cada camada pretendida, depois de rever o respetivo plano:
python3 scripts/workstation.py apply --layer packages --todos
python3 scripts/workstation.py apply --layer flatpak
python3 scripts/workstation.py apply --layer home --profile portable
python3 scripts/workstation.py apply --layer system
scripts/post-install.sh
```

`apply` exige `--layer`; podem repetir-se camadas e são executadas na ordem
indicada. O erro de uma camada interrompe as seguintes. HOME e sistema têm as
suas próprias transações e rollback; não existe uma única transação que reverta
pacotes, serviços e ficheiros em conjunto. DNF/Flatpak mantêm os seus fluxos de
autenticação. `plan` e `capture` sem `--write` não executam captura nem instalação.

Passar `--grupo` para selecionar pacotes opcionais e `--system-group` para grupos
do sistema. A configuração PAM/YubiKey continua opt-in; a enumeração de serviços
num inventário não ativa unidades nem copia credenciais para outra máquina.

Para desfazer configurações, usar `manage.py rollback --backup DIR` ou
`system.py rollback`, conforme a camada, como descrito em [RESTORE](RESTORE.md).
Pacotes não são removidos pelo gestor HOME.

### Aplicar apenas os ficheiros revistos

O gestor HOME aceita `--only` repetido com alvos exatos do manifesto,
relativos ao HOME. Um nome desconhecido interrompe a operação antes de escrever.
Os restantes ficheiros nem são lidos para gerar o plano; isto permite preservar
preferências locais e configurações de outras sessões.

```sh
python3 scripts/manage.py plan --only .local/bin/ia-barra \
  --only .config/DankMaterialShell/plugins/IAStatus/IAStatusWidget.qml
python3 scripts/manage.py apply --only .local/bin/ia-barra \
  --only .config/DankMaterialShell/plugins/IAStatus/IAStatusWidget.qml
```

A transação guarda apenas os alvos selecionados, com os mesmos backups,
permissões, idempotência e verificações de symlinks do restauro completo.
`rollback --backup DIR` repõe essa transação inteira; não aceita `--only`.
Sem seleção explícita, `plan` e `apply` continuam a gerir todo o manifesto.

## KeePassXC e autenticação

`python3 scripts/workstation.py apps keepassxc` mostra os requisitos e passos.
As preferências incluem início recolhido no ícone da barra, uma instância e
integração com o browser. O autostart não fixa o caminho do cofre: abrir uma vez
a base de dados privada no novo sistema permite ao KeePassXC recordar o caminho.

Na estação ativa, a revisão de 17/10/2026 encontrou um override local de autostart
que acrescenta o cofre ao `Exec` com `--minimized`. Foi preservado; o caminho
privado não foi copiado para a fonte genérica. Numa recuperação, se for necessário
manter essa escolha explícita, editar localmente `Exec=/usr/bin/keepassxc
--minimized /caminho/local/do/cofre.kdbx`, mantendo o caminho devidamente entre
aspas se contiver espaços. Rever este alvo antes de o aplicar; o desvio conhecido
é esperado. A seleção de fatores de autenticação continua exclusivamente local.
O autostart já tem `capture: false`, para uma captura em lote não importar o
caminho privado. A fonte genérica continua disponível para novas instalações.

A configuração INI mantém os valores privados através de `ini_keys`; o manifesto
exige modo 0600. O config do Atuin também usa 0600, preservando a permissão já
praticada pela aplicação. Históricos, bases de dados e cofres não são capturados.

### Preferências DMS e estado local

`settings.json` usa `json_keys`: só as 50 chaves revistas na fonte são geridas
e capturadas. A aplicação preserva outras chaves, incluindo `screenPreferences`
e extensões futuras. `barConfigs` é uma preferência selecionada por inteiro;
rever a sua disposição antes de aplicar. A forma dos widgets (objeto com
`id`/`enabled`) e as opções `island*` acompanham a serialização do DMS instalado.
Não copiar a pasta DMS nem os seus caches recursivamente.

`dms/cursor.lua` é gerado a partir de `cursorSettings`: neste estado,
`System Default`/24. A revisão encontrou um ficheiro Adwaita antigo, que o DMS
regenerou ao reler as preferências. Editar apenas o ficheiro gerado faria a
divergência regressar; a preferência deve ser alterada no DMS e revista na fonte.

O cofre, os backups do cofre, as identidades KeeShare e os scripts pontuais que
migraram credenciais não entram no repositório. Restaurar preferências não altera
os fatores de autenticação de uma base de dados nem configura slots da YubiKey.

## Limites de reprodução

### Compatibilidade com o nome anterior

O projeto chamava-se `fedora-hyprland`. Os caminhos existentes de transações
`/var/backups/fedora-hyprland`, `/var/lib/fedora-hyprland`, o respetivo lock e
`~/.local/state/hyprland-setup/` mantêm-se para preservar backups, recuperação e
coordenação com versões anteriores. O comando `desktop-doctor` prefere
`~/sysworkspace` e aceita `SYSWORKSPACE_REPO`; a variável antiga
`FEDORA_HYPRLAND_REPO` continua suportada.

### O que precisa de outros procedimentos

Uma lista de pacotes não preserva versões que saíram dos repositórios. `--locked`
do gestor de pacotes exige as versões capturadas, mas pode falhar se deixaram de
estar disponíveis. Kernels, NVIDIA/CUDA, discos, utilizadores/grupos, Secure Boot,
imagens de VMs/containers, dados pessoais e inscrições de autenticação precisam
de procedimentos próprios. Os seus nomes podem aparecer no inventário sem que
sejam requisitos automaticamente restauráveis.

Consulta das opções DNF5: [documentação oficial de repoquery](https://dnf5.readthedocs.io/en/latest/commands/repoquery.8.html).

## Domínios e consulta central

Todas as fontes declaradas estão em domains; ver [ADR 0002](adr/0002-complete-source-domains.md).
`paths --domain NOME` resolve o mapeamento real de origens, variantes e destinos.
Os gestores mantêm fallback para manifestos antigos, sem manter cópias antigas no
Git. `coverage --live` expõe lacunas de adoção, probes e responsabilidades.
O catálogo é derivado dos manifestos; observações privadas continuam em local/.
[Operações](OPERATIONS.md) · [cobertura atual](COVERAGE.md).
