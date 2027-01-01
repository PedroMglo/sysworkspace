# Instalação e recuperação

O percurso suportado começa num Fedora limpo e aplica camadas selecionadas:
pré-condições e conta → planos → pacotes/runtimes → fontes HOME/sistema → restauro
privado → validação. O Git contém configurações revistas, seeds e procedimentos;
não contém uma imagem integral da máquina. [DELIVERY](DELIVERY.md) distingue os
âmbitos provados das lacunas de reconstrução ainda abertas.

A exclusão atual de Coucou/Mochi continua em vigor enquanto esse projeto evolui.
Os gestores não a deduzem automaticamente a partir desta nota: selecionar só os
alvos revistos do anfitrião. Não aplicar um HOME inteiro para eliminar diferenças
ou reconstruir versões antigas dessa aplicação. Projetos conservam código,
ambientes, Compose, imagens, volumes e dados; sysworkspace trata as integrações
globais do anfitrião.

## Fase 0: de um disco novo ao checkout

Para diagnóstico ou recuperação numa sessão Live, começar pelo
[percurso offline](RECOVERY.md#recuperar-sem-acesso-ao-disco-interno).
Os passos seguintes destinam-se a reconstruir a instalação de destino
com acesso ao GitHub.

Esta fase não usa nada do disco perdido: só o instalador Fedora 44, a conta
GitHub (palavra-passe e 2FA) e a YubiKey. As chaves SSH, o `~/.gitconfig` e os
hooks perderam-se com o disco; por isso o primeiro acesso é por HTTPS.

1. **Instalador.** Fedora 44 Workstation x86_64. Escolher a cifragem (LUKS) no
   particionamento: não se converte depois sem reinstalar
   ([#31](https://github.com/PedroMglo/sysworkspace/issues/31)). Criar a conta
   conforme [ACCOUNTS](../domains/system/ACCOUNTS.md).
2. **Acesso ao repositório privado.** `gh` não vem na instalação base:

   ```sh
   sudo dnf upgrade --refresh
   sudo dnf install git-core gh python3-tomlkit
   gh auth login --hostname github.com --git-protocol https --web
   gh auth setup-git
   gh repo clone PedroMglo/sysworkspace ~/sysworkspace
   cd ~/sysworkspace
   ```

   O token do `gh` é uma credencial local; não o copiar para o repositório.
3. **Revisão e checks.** Seguir a [secção seguinte](#revisão-corrigida-para-autenticação-p0-29)
   antes de aplicar autenticação. `python3 scripts/check.py` exige Python e
   `python3-tomlkit` (instalado no passo 2).
4. **Grupos default de pacotes** (desktop-base, gestao: python3-tomlkit para os
   fragmentos HOME) com [plan/apply](#pacotes-e-ferramentas-globais). `git-delta`
   está no grupo shell, `gh`/`git-core` no grupo dev.
5. **Registar o checkout e o launcher** sem aplicar o resto do HOME:

   ```sh
   ./sysworkspace plan --layer home --home-target .config/sysworkspace/repository --home-target .local/bin/sysworkspace
   ./sysworkspace apply --layer home --home-target .config/sysworkspace/repository --home-target .local/bin/sysworkspace
   ```

6. **Identidade e assinatura Git.** O fragmento `.gitconfig` gerido repõe
   preferências e a política de assinatura obrigatória; nome e email vêm do
   histórico do próprio clone, sem os duplicar no repositório:

   ```sh
   ./sysworkspace plan --layer home --home-target .gitconfig
   ./sysworkspace apply --layer home --home-target .gitconfig
   git config --global user.name PedroMglo
   git config --global user.email "$(git log -1 --no-merges --author=PedroMglo --format=%ae)"
   mkdir -p ~/.config/GitHub/git
   gh api users/PedroMglo/ssh_signing_keys --jq '.[].key' \
     | awk -v e="$(git config --global user.email)" '{print e, $1, $2}' > ~/.config/GitHub/git/allowed_signers
   chmod 600 ~/.config/GitHub/git/allowed_signers
   git log -3 --format='%h %G? %s'
   ```

   `allowed_signers` é regenerado a partir das chaves de assinatura públicas da
   conta (inclui chaves antigas, para verificar histórico). A chave privada
   referida por `user.signingkey` é um handle FIDO2: se a credencial for
   residente, recuperar com `ssh-keygen -K` num diretório privado vazio e
   comparar a fingerprint com a do GitHub
   ([SSH-FIDO2](../domains/security/SSH-FIDO2.md#segunda-chave-e-emergência)).
   Se não for residente, criar uma nova chave de assinatura na YubiKey, registá-la
   no GitHub como signing key e ajustar `user.signingkey`. Até lá os commits
   falham por política, não por defeito: não desativar a assinatura.
7. **Hooks** antes do primeiro commit: [SECURITY](SECURITY.md) (venv
   `.venv/security`, scanners verificados e `pre-commit install`).
8. **Prova.** `./sysworkspace recovery-readiness` mostra o que o checkout e o HOME
   já reproduzem a partir do remoto ([RECOVERY](RECOVERY.md#se-o-disco-falhasse-hoje)).

Para não depender do disco interno, guardar em media independente uma cópia
deste runbook e, se existir, do handle da chave de assinatura não residente.

## Revisão corrigida para autenticação (P0 #29)

Antes de reconstruir PAM/YubiKey, confirmar que o checkout contém a correção
`0f96105065d67fcc2442f53a72852717c5a6b584`, publicada na
[PR #30](https://github.com/PedroMglo/sysworkspace/pull/30). O nome `main` ou uma
branch, por si só, não prova a presença dessa correção. Num clone completo:

```sh
git merge-base --is-ancestor 0f96105065d67fcc2442f53a72852717c5a6b584 HEAD
python3 scripts/check.py
```

Se a revisão não existir, faltar histórico num clone shallow ou a verificação
falhar, parar antes de aplicar autenticação e obter/rever a revisão corrigida.
A presença do commit é uma pré-condição histórica, não prova que alterações
posteriores preservem a política: rever o diff, o plano exato e executar o preview
e o guardião do [runbook de autenticação](../domains/security/AUTHENTICATION.md).
A seleção de authselect é uma fase separada; manter acesso já autenticado.

Guardar o runbook e uma cópia sanitizada da revisão corrigida em media de
recuperação independente quando disponível. O SSD externo ausente não permite
confirmar essa cópia; uma cópia no mesmo NVMe não a substitui.

## Preparar a instalação de destino

A baseline declarada é Fedora 44 x86_64. Git/Python e acesso ao repositório vêm
da [fase 0](#fase-0-de-um-disco-novo-ao-checkout); é preciso
rede para os pacotes escolhidos e sudo para as operações privilegiadas. A seleção
HOME portable omite identificadores de hardware nas suas variantes; **não** adapta
boot, drivers, PAM, discos ou grupos system. Usar original apenas depois de rever
o hardware e os destinos dessa máquina.

Antes da escrita, rever [conta/UID/GID/subids](../domains/system/ACCOUNTS.md),
[boot](../domains/system/BOOT.md), [storage](../domains/storage/RECOVERY.md) e
[hardware](HARDWARE.md). Uma instalação limpa tem esses recursos definidos pelo
instalador e pelo administrador; o inventário antigo não autoriza copiá-los.
Dados persistentes e dispositivos exigem os seus planos de recuperação.

```sh
./sysworkspace list components
./sysworkspace paths --domain packages
./sysworkspace coverage --pending --json
python3 scripts/packages.py grupos
```

Usar paths/inspect para localizar fonte, destino Linux, gestor e procedimento.
O catálogo não prova presença nativa. Não mover destinos exigidos pelo Linux
para imitar a organização por domínios do Git.

## Pacotes e ferramentas globais

Os grupos default de packages.json são desktop-base e gestao; o segundo fornece
python3-tomlkit para fragmentos TOML HOME e bubblewrap para os validadores nativos
isolados. Firewalld já pertence a desktop-base. --grupo acrescenta grupos
aos defaults. --todos seleciona os grupos não manuais; hardware-* exige seleção
explícita, que também pode acompanhar --todos. Não é uma seleção do inventário.

```sh
./sysworkspace plan --layer packages --grupo dev
./sysworkspace plan --layer tooling --tool-kind uv
./sysworkspace plan --layer flatpak
```

Plan normal delega no respetivo gestor. Em packages mostra bootstrap/downloads/DNF
previstos, sem resolver disponibilidade ou executar transações. --locked exige
versões capturadas, que podem ter desaparecido. Repos/chaves usam o motor system
com create-or-verify; DNF é uma transação posterior, com scriptlets e recuperação
próprios. Não há rollback único de ficheiros, pacotes e dados.
[Contrato e recuperação de bootstrap](../domains/packages/REPOSITORIES.md).

Depois de rever o plano da instalação de destino, a escrita mantém a mesma seleção:

```sh
./sysworkspace apply --layer packages --grupo dev
```

Escolher os outros grupos conforme a finalidade/hardware. Não instalar todas as
ferramentas ou drivers como pré-condição genérica. Artefactos manuais, incluindo
[Ollama](../domains/services/OLLAMA.md), [DBeaver/Docker Sandbox](../domains/packages/MANUAL-RPM.md)
e [Antigravity](../domains/development/README.md), têm procedimentos específicos;
um nome de pacote observado não preserva o instalador. Credenciais e ambientes
de projetos conservam gestão separada.

Tooling permite seleção por tipo e nome exato; por exemplo, plan/apply --layer
tooling --tool-kind uv --tool NOME. Confirmar a identidade declarada em inspect
antes de a usar. Não promover dependências de projeto a ferramentas globais.
Flatpak gere IDs/remotes/instalação user ou system, sem capturar dados autenticados.

## HOME: rever uma seleção antes de aplicar

Se a seleção incluir .config/user-dirs.dirs numa conta nova, rever primeiro a
[inicialização dos diretórios XDG](../domains/storage/USER-DIRECTORIES.md).
Aplicar esse ficheiro não cria os diretórios pessoais; o utilitário da sessão
pode repor caminhos inexistentes para HOME. O procedimento nativo ensaiado corre
antes do primeiro restauro do mapa, com defaults/locale e âmbito explícitos.

Confirmar TOML Kit e o perfil antes de qualquer aplicação HOME. O exemplo seguinte
seleciona apenas os dois fragmentos MIME já declarados; não seleciona o desktop,
Coucou, aplicações ou todas as preferências da conta.

```sh
./sysworkspace paths mime --json
./sysworkspace plan --layer home --profile portable --component mime
```

--component resolve alvos apenas para plan HOME. Depois de rever os targets,
aplicar os mesmos alvos explicitamente:

```sh
./sysworkspace apply --layer home --profile portable \
  --home-target .config/hyprland-mimeapps.list \
  --home-target .config/mimeapps.list
```

Integrações marcadas `opt_in` no manifesto (hoje, as 8 do Coucou, ainda em
desenvolvimento) nunca são criadas por uma seleção HOME completa: o plan mostra-as
como `OPT-IN … not created`. Só são geridas se já existirem ou se forem pedidas com
`--home-target`, depois de instalar a aplicação pela respetiva receita.

O gestor guarda preimages e metadados nos journals HOME. Fragmentos INI/JSON/TOML
preservam os campos não selecionados; seeds só criam ficheiros ausentes e deixam
a geração posterior à aplicação. Políticas de preservação não restauram o restante
estado local. Neovim/plugins, UWSM, portais e preferências de periféricos têm
[âmbitos próprios](adr/0013-application-local-state.md).

Para ensaiar esta seleção num HOME temporário:

```sh
restore_demo=$(mktemp -d)
./sysworkspace plan --layer home --profile portable --target-home "$restore_demo" --component mime
./sysworkspace apply --layer home --profile portable --target-home "$restore_demo" \
  --home-target .config/hyprland-mimeapps.list \
  --home-target .config/mimeapps.list
```

Isto escreve ficheiros/backups no destino temporário. Não executa scripts
capturados, aplicações ou serviços. Não é prova de uma sessão gráfica completa.
Um HOME alternativo exige apenas --layer home em plan/apply/capture: não isola
operações DNF, tooling ou /etc. [Contrato dos seletores](adr/0023-layer-selector-contract.md).
post-install.sh tem ações adicionais sobre a sessão e conteúdos gerados; não faz
parte deste ensaio nem deve ser executado como validação genérica de restauro.

## Sistema: escolher o grupo e rever os efeitos

O manifesto system tem defaults históricos session, power, network, ollama e
journald. Não são um perfil portátil nem uma seleção segura para outra máquina.
Consultar as descrições/fontes e pedir cada grupo explicitamente. Por exemplo:

```sh
./sysworkspace inspect system-group:journald --json
./sysworkspace plan --layer system --system-group journald
```

Após rever o plano e os efeitos no destino, a aplicação usa exatamente esse grupo:

```sh
./sysworkspace apply --layer system --system-group journald
```

Para boot UEFI, consultar o [procedimento de recuperação shim/GRUB](../domains/system/BOOT.md#recuperação-uefi-de-ficheiros-shimgrub).
O ensaio isolado prova cinco inputs na imagem fixada; não instala de raiz nem
recupera a workstation por media. Os RPMs de teste não são requisitos do host.

Os outros grupos têm procedimentos próprios. session altera o login/greeter;
power e os grupos de hardware afetam dispositivos/energia; network reúne VPN,
firewall, DNS e Cockpit. O grupo yubikey é manual e opt-in. Adoção Docker, serviços
Ollama e regras USB libvirt também são opt-in. Preparar fontes não autoriza aplicar
esses grupos em lote na máquina ativa. Consultar [SYSTEM](SYSTEM.md), os domínios
e [as responsabilidades dos gestores](OPERATIONS.md).

## Governação de armazenamento

A CLI `storage-governance` e os timers de auditoria/medição são links para o
checkout canónico (`~/sysworkspace`) declarados em
[manifests/storage-governance.json](../manifests/storage-governance.json). Não
são criados pelos layers HOME/system: depois de o checkout estar em `main`,
seguir a [instalação](../domains/storage/GOVERNANCE.md) e confirmar com
`systemctl --user list-timers 'storage-governance-*'` e
`storage-governance audit --summary`. O estado privado em
`~/.local/state/storage-governance` é regenerado; não há eliminação automática.

## Estado privado e recursos externos

| Recurso | Procedimento/limite |
| --- | --- |
| PAM/authselect e YubiKey | [Autenticação](../domains/security/AUTHENTICATION.md): inputs públicos, seleção/outputs e inscrições têm recuperações distintas; validar fatores físicos localmente. |
| Proton VPN e Tailscale | [VPN](../domains/networking/VPN.md): identidades/autenticações e kill switch ficam separados das fontes globais; validar conectividade por procedimento próprio. |
| Cofres e credenciais | Restauro privado do respetivo responsável; não capturar perfis, tokens, chaves, identidades ou dumps para Git. |
| Containers/VMs/AI Local | [Fronteira do anfitrião](../domains/containers/HOST.md): runtimes globais separados de workloads e backups dos projetos. |
| OpenLogi/Solaar | [Hardware](../domains/hardware/README.md): emparelhamento/identidades e efeitos físicos exigem revisão local; os inputs públicos não reproduzem os dispositivos. |

O Git permite reconstruir os inputs suportados. Restante configuração privada,
origens manuais sem artefacto disponível e efeitos ainda não ensaiados continuam
explicitamente fora dessa prova, mesmo quando os testes e um plano passam.

## Validar e recuperar

```sh
./sysworkspace drift --component mime --profile portable --json
./sysworkspace drift --system-group journald --component system-group:journald --json
./sysworkspace test --environment vm --scenario journald --json
./sysworkspace history --layer home --execute
./sysworkspace history --layer system --execute
./sysworkspace rollback --layer system --backup /var/backups/fedora-hyprland/TRANSACAO
./sysworkspace recover --layer home --dry-run --execute
```

O preview test --json não arranca VM. A execução --execute usa o
[guest descartável](../automation/testing/VM.md); o contentor e a suite cobrem
outros âmbitos. Não ensaiar falhas críticas na rede, login ou discos ativos.

Os comandos rollback/recover são previews sem --execute, salvo o dry-run de
leitura explicitado acima. Selecionar o backup correto e rever o journal e
conflitos antes de executar uma recuperação real. HOME conserva
~/.local/state/hyprland-setup/backups; system conserva /var/backups/fedora-hyprland,
/var/lib/fedora-hyprland e /run/lock/fedora-hyprland-system.lock. Não mover esses
históricos/locks ou usar outro gestor para os contornar.

[RECOVERY](RECOVERY.md) documenta schemas, backups, kept/conflicts e limites dos
atributos/runtime. Authselect repõe a seleção/outputs antes do rollback dos inputs.
Pacotes/tooling, dados, boot e dispositivos têm recuperação própria: repor ficheiros
não reverte genericamente esses efeitos. Um código de saída zero não substitui
a revisão do resultado e dos âmbitos que continuam desconhecidos.
