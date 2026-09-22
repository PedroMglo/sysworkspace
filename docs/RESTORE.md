# Instalação e recuperação

## Pré-condições

Fedora **44 x86_64**, sessão gráfica funcional, drivers adequados já instalados,
Python 3.12+, Git, rede e acesso sudo para pacotes. GNOME/GDM existentes ficam
preservados. O instalador só escreve os destinos em `manifests/files.json` e
substitui `@HOME@` pelo diretório do utilizador; não exige o nome `pmglo`.
Por segurança, o caminho de destino não pode conter espaços/metacaracteres.

## Pacotes

```sh
python3 scripts/packages.py --locked --optional
python3 scripts/packages.py --locked --optional --apply
```

`--locked` pede as versões registadas, falhando se já não estiverem disponíveis.
Sem essa opção, DNF resolve as versões atuais; validar compatibilidade Lua/DMS
antes de entrar na sessão. Nenhuma opção pede remoção de pacotes ou altera GDM.
DNF apresenta a transação e valida as assinaturas segundo os repositórios.
Um ficheiro `.repo` já existente com conteúdo diferente causa paragem para revisão.

Terra fornece a versão registada de Yazi e os símbolos Nerd; RPM Fusion Free
fornece FFmpeg com `libx264`, usado pelo gravador. As chaves públicas originais
destes dois repositórios estão incluídas com checksums (não são chaves pessoais).
Se o Fedora novo tiver `ffmpeg-free` em conflito, o DNF poderá pedir uma troca
de pacotes. Rever essa transação separadamente; o instalador não usa
`--allowerasing` nem remove componentes GNOME automaticamente.

`--optional` inclui Brave, VS Code, Proton, Tailscale, OpenLogi e aplicações associadas aos
atalhos/MIMEs. É recomendado para reproduzir o ambiente completo. Sem ele, essas
ações e serviços podem não funcionar até se instalarem as aplicações.
Não são importados logins, ligações VPN nem segredos das aplicações.

As definições GTK partilhadas com GNOME e a integração de routing Proton/Tailscale
estão inventariadas em [system-reference](../system-reference/README.md).
Não são aplicadas pelos instaladores: configurá-las separadamente quando forem
necessárias na máquina de destino. A transação opcional de pacotes exclui Proton
no Terra, como na instalação original, para usar os pacotes do repositório Proton.
Esta exclusão de uma transação não substitui a configuração persistente descrita
no inventário. As dependências transitivas e de compilação são resolvidas pelo DNF;
`--locked` fixa os pacotes de execução explicitamente inventariados.

Os RPMs pequenos de wf-recorder e hyprland-guiutils estão preservados em `vendor/`.
Passam a ser instalados pelo DNF, com resolução de dependências; os caminhos
locais usados pelos helpers apontam para os executáveis do pacote. Isto evita
depender de binários extraídos que só existiam neste computador.
OpenLogi 0.8.3 é descarregado do release oficial e verificado por SHA-256.

## Ficheiros e serviços

```sh
python3 scripts/manage.py plan --profile original
python3 scripts/manage.py apply --profile original
systemctl --user daemon-reload
Hyprland --verify-config -c "$HOME/.config/hypr/hyprland.lua"
```

`original`: AOC + painel Samsung + periféricos identificados no snapshot.
`portable`: saídas preferidas/auto, sem desativar monitores com base no portátil
original. Configurar depois a disposição no DMS (`Super+P`).

O plano mostra cada ficheiro/link a criar ou substituir. Conteúdos iguais não
são reescritos. Antes da primeira alteração, os originais são guardados em
`~/.local/state/hyprland-setup/backups/repo-*/`; o ficheiro `transaction.json`
regista conteúdo, permissões, links e ficheiros que não existiam. Falhas de escrita
tentam repor imediatamente as alterações já aplicadas.

O estado JSON do DMS é atualizado apenas nas chaves visuais e de monitores
selecionadas pelo manifesto; outros campos existentes permanecem no destino e
não são capturados para o Git. Um JSON inválido causa paragem antes das escritas.
Links simbólicos em qualquer ancestral do diretório de destino são recusados.

São restaurados apenas os links systemd do ambiente, sem `--now`. Não se inicia
um segundo shell/painel durante a instalação. A supressão Blueman é limitada ao
Hyprland; esta é uma adaptação intencional face ao antigo `Hidden=true` global.
Backups antigos do computador não são distribuídos.

Entrar em **Hyprland (uwsm-managed)** pelo login existente. A entrada UWSM do
pacote usa a entrada local `hyprland.desktop`, que mantém `start-hyprland` e o
launcher da correção Aquamarine. Não copiar ficheiros manualmente para `/usr/share`.

## Correção Aquamarine 0.15.1

A instalação original contém uma proteção `connector &&` em
`CDRMBackend::flushAsyncCommitEvents()`. O código fonte original, patch e hashes
das bibliotecas compatíveis estão versionados; binários locais não são publicados.

```sh
python3 scripts/build-aquamarine.py
python3 scripts/packages.py --build-deps --locked --optional --apply
python3 scripts/build-aquamarine.py --apply --jobs 2
"$HOME/bin/hyprland-aquamarine-fixed" --report
```

O scanner Wayland 0.4.6 também é compilado de fonte preservada, pois só foi
encontrado o SRPM na consulta aos repositórios. A compilação fica em cache
temporária; o resultado vai para `~/.local/lib/hyprland-aquamarine-0.15.1/`.
O helper compara hashes do Hyprland, Aquamarine e Hyprutils do sistema. Se
mudarem, regressa ao executável original. Não usar esta receita noutra ABI por
força. Sem correspondência, avaliar se a versão nova já corrige o problema.

O script recusa substituir um build local existente. Não modifica bibliotecas
do sistema, não define `LD_LIBRARY_PATH` global e não reinicia o compositor.
O ensaio físico após logout/login desta correção continua pendente.

Para testar a compilação sem alterar o build selecionado pela sessão:

```sh
python3 scripts/build-aquamarine.py --apply --jobs 2 --output-dir /tmp/hyprland-build-test
/tmp/hyprland-build-test/Hyprland --version
```

Usar um destino que ainda não exista. O comando não inicia uma sessão gráfica.
Foi validado com as dependências locais já extraídas da reparação original;
isso não constitui um ensaio de instalação desses pacotes num Fedora limpo.

## Rollback dos ficheiros

```sh
python3 scripts/manage.py rollback --backup "$HOME/.local/state/hyprland-setup/backups/repo-EXEMPLO"
systemctl --user daemon-reload
```

Substituir pelo caminho apresentado na instalação. Alterações posteriores do
utilizador bloqueiam o rollback para não se perderem; `--force` só deve ser usado
depois de as guardar. Ficheiros não geridos ficam intactos. O rollback não remove
pacotes nem desfaz autenticações, e não desinstala a correção opcional Aquamarine.
Para desativar só essa correção, remover a entrada local de sessão após a guardar;
UWSM volta à entrada do pacote.

## Ensaiar sem tocar na sessão

```sh
python3 scripts/manage.py plan --target-home /tmp/hyprland-restore-demo
python3 scripts/manage.py apply --target-home /tmp/hyprland-restore-demo
python3 -m unittest discover -s tests -v
```

Não executar aplicações nem iniciar serviços desse destino de teste.
