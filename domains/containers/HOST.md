# Runtimes e controlos globais do anfitrião

O sysworkspace gere a instalação global declarada e documenta os controlos do
anfitrião. Podman/Docker/libvirt conservam o seu runtime; projetos conservam os
workloads. O catálogo não instala serviços, ativa sockets nem transforma os
caminhos externos abaixo em fontes desejadas. Docker tem agora uma fonte revista
opt-in para daemon.json, sem aplicação nativa. Cada subcomponente reúne pacotes e unidades
existentes; includes é agrupamento de consulta, não uma dependência de arranque.
O subconjunto [libvirt-usb-access](LIBVIRT-USB.md) acrescenta uma regra udev opt-in
revista, com fonte e gestor system exclusivos. Não altera a gestão de guests ou
daemons e não prova acesso efetivo ao dispositivo.
A associação ao pacote Podman deriva da proveniência RPM disponível, sem exigir
que essa captura exista para consultar o componente. Ausência da observação
continua desconhecida, sem criar uma instalação ou um requisito implícito.
Uma referência de unidade sem captura tem query_reference=true e observed=unknown;
não é prova de instalação/ativação. O contrato também preserva as referências
de serviços dos outros componentes quando uma baseline fica incompleta.

## Consultar por runtime

A [integração firewalld](../networking/FIREWALL.md#integração-docker-e-objetos-firewalld)
separa objetos condicionais do runtime das duas zonas próprias do sysworkspace.
dependencies docker-host relaciona esse contrato; paths firewalld-platform
localiza os inputs externos. Nomes/hashes não atribuem o criador histórico ou
provam regras efetivas; não adotar esses outputs como configuração estática.

```sh
sysworkspace inspect docker-host --json
sysworkspace paths docker-host --json
sysworkspace inspect docker-host --live --origins --json
sysworkspace inspect podman-host --live --origins --json
sysworkspace inspect libvirt-host --live --origins --json
sysworkspace dependencies docker-host --live --json
sysworkspace drift --component docker-host --grupo docker --system-group docker-daemon --json
sysworkspace plan --layer packages --grupo docker --json
sysworkspace audit --probe container_integration --json
```

inspect/paths sem live são offline. Os caminhos externos são referências
convencionais: source=null não significa ausente nem configurado pelo Git.
live reutiliza a inspeção systemd/RPM existente: propriedades selecionadas,
fragmento/drop-ins públicos e associação à base RPM, sem conteúdos, argv ou
ambientes. Não prova os parâmetros carregados pelo processo, bytes, configuração
efetiva do runtime ou estado dos workloads. --check devolve 2 quando os metadados
selecionados estão incompletos; não é uma avaliação da saúde do Docker/libvirt.

Não se executam podman info, docker info ou virsh: mesmo diagnósticos podem
inicializar storage ou contactar um socket que ativa um daemon. Não há restart,
daemon-reload, acesso a API, escalada de privilégios ou leitura recursiva.
Uma falha de permissões continua desconhecida; não representa diretório vazio.

## Defaults delegados às ferramentas nativas

A revisão de 21-10-2026 comparou apenas os seis caminhos abaixo, sem exportar
conteúdos. Nos cinco ficheiros RPM, digest SHA-256, modo e dono coincidem com os
metadados instalados; isso não verifica assinatura ou instalador histórico.

| Caminho | Autoridade escolhida | Evidência e recuperação |
| --- | --- | --- |
| /etc/containerd/config.toml | containerd.io / DNF-RPM | Default RPM confirmado; conservar o fluxo config/noreplace e rever qualquer .rpmnew antes de uma recuperação. |
| /usr/share/containers/containers.conf | containers-common / DNF-RPM | Default distribuído; overrides locais continuam separados. |
| /usr/share/containers/storage.conf | containers-common / DNF-RPM | Default distribuído; não alterar storage ou migrar dados por o preservar. |
| /etc/containers/registries.conf | containers-common / DNF-RPM | Default RPM confirmado; futuras alterações locais exigem um contrato próprio. |
| /etc/containers/policy.json | containers-common / DNF-RPM | Default RPM confirmado; alterações de confiança exigem revisão de segurança. |
| /etc/nvidia-container-runtime/config.toml | nvidia-ctk / procedimento do pacote | Não pertence diretamente a um RPM. O postinstall de nvidia-container-toolkit-base documenta a criação inicial; os bytes atuais coincidem com config default em sandbox. |

Estes defaults não são copiados para o Git nem recebem outro escritor. Numa nova
instalação, usar os pacotes/gerador compatíveis, validar o candidato e rever o
plano. Preservar ficheiros anteriores e backups antes de qualquer alteração;
reinstalar um RPM não garante substituir um config modificado. Não executar o
postinstall nem regenerar in-place para testar. A coincidência NVIDIA não identifica
quem criou o ficheiro histórico nem prova defaults específicos do hardware.

[nvidia-ctk config default](https://github.com/NVIDIA/nvidia-container-toolkit/blob/v1.20.1/cmd/nvidia-ctk/README.md)
gera um candidato, não um backup de preferências locais. A recuperação de um
ficheiro alterado exige fonte/revisão própria, validação, atributos/SELinux e
autorização antes de instalar ou ativar. Nenhuma destas consultas usa API/socket,
autenticações, imagens, redes, volumes ou dados de workloads.

## Responsabilidades e destinos

| Recurso | Fonte/gestor atual | Alteração e limites |
| --- | --- | --- |
| Instalação Docker Engine/Compose | manifests/packages.json, grupo docker, packages.py | Rever plan do grupo e repositório. Não gere os dados nem promete desfazer uma transação RPM. |
| Instalação virtualização/Podman Compose/Distrobox | Grupo virtualizacao; podman é também um provider RPM observado | A inclusão no catálogo não acrescenta requisitos. Dependências nativas e upgrades conservam DNF/RPM. |
| Docker/containerd, API Podman e manutenção, controlos libvirt | Unidades observadas e associação RPM publicada; runtime systemd | Fragmento, drop-ins, ativação e parâmetros são âmbitos separados. Não existe intenção nova de enable/start. |
| Docker daemon | Fonte domains/containers/files/etc/docker/daemon.json; gestor system, grupo docker-daemon opt-in e capture=false | [Contrato](DOCKER-CONFIG.md): ficheiro completo, parser em sandbox, sem ativação; bytes/mode/owner comparados nativamente em 23-10; flags, atributos completos/contexto, runtime efetivo e adoção por rever. |
| containerd e NVIDIA runtime | /etc/containerd/config.toml e /etc/nvidia-container-runtime/config.toml convencionais | São referências externas, não confirmação de existência, integração ou valores carregados. |
| Defaults Podman | /usr/share/containers/{containers,storage}.conf, containers-common na consulta RPM selecionada | Preservar defaults da distribuição. /etc/containers e XDG podem sobrepor; flags/variáveis/módulos também contam. |
| Registries e confiança | /etc/containers/registries.conf[.d] e policy.json | Política global de segurança por rever. Não importar autenticações, endpoints privados ou chaves por inventário. |
| Quadlet | /etc/containers/systemd e /usr/share/containers/systemd; âmbito user conforme XDG | O dono do workload gere a definição e os dados. A simples presença de um diretório não prova unidades geradas/ativas. |
| Daemons libvirt | /etc/libvirt/*.conf selecionados em paths libvirt-host | Escolher monolítico/modular e system/session exige evidência. Não migrar modos só por existirem os dois conjuntos. |

O catálogo seleciona três unidades Docker/containerd, treze Podman system/user e
31 controlos libvirt system: monolítico, QEMU, rede, storage, proxy, logging,
locking e libvirt-guests. Sockets TCP/TLS são incluídos para inspeção, sem concluir
que escutam ou que são desejados. Outros drivers, templates com instâncias e
daemons user continuam fora desta seleção. O agregado containers cabe no limite
de 64 unidades; relações encontradas não ampliam recursivamente a leitura.

Para rootless, Docker documenta XDG_CONFIG_HOME/docker/daemon.json; Podman tem
configuração XDG da conta e overrides por ambiente. Estes caminhos não são lidos
ou adotados por paths: consultar apenas as entradas selecionadas do inventário e
rever os inputs necessários, sem abrir auth.json, contextos Docker, credenciais,
conexões ou diretórios de workloads. Não confundir Docker Engine com
[Docker Sandbox](DOCKER-SANDBOX.md) ou Docker Desktop.

## Evidência nativa de 21-10-2026

A consulta dirigida confirmou por metadados RPM Podman, libvirt/libvirt-daemon,
Docker CE, containerd.io e NVIDIA Container Toolkit. Não instalou nem executou
esses programas. Os dois defaults Podman selecionados em /usr/share/containers,
registries.conf e policy.json associam-se a containers-common; associação RPM não
prova bytes ou ausência de edições locais.

As três consultas live --origins --check passaram para as 47 unidades
selecionadas: LoadState=loaded, metadados completos no âmbito suportado,
NeedDaemonReload=no e associações vendor RPM confirmadas. Isso não verifica
ActiveState/enablement, uso da API, parâmetros carregados, GPU ou workloads.
A comparação explícita do grupo docker por componente confirmou os cinco
pacotes e a fonte de repositório: seis ok, zero drift/unknown e quatro exclusões.
As exclusões e daemon.json externo não são provas de conformidade. O plano JSON
do grupo só pré-visualiza comandos, sem executar ou resolver a futura transação.
Fragmentos e drop-ins Docker/containerd selecionados eram vendor e não tinham
alvos locais declarados; as respetivas configurações efetivas continuam por rever.

O caminho /etc/docker/daemon.json era um ficheiro regular root:root 0644, sem
associação RPM. A leitura selecionada identificou apenas os nomes de quatro
campos globais (features, log-driver, log-opts, runtimes) e a presença de um runtime
NVIDIA. Os valores não foram publicados nem adotados. O procedimento NVIDIA
documenta que nvidia-ctk pode modificar esse JSON; isso não prova quem o escreveu
nesta máquina, a intenção dos restantes campos ou o estado efetivo do daemon.
Antes de uma fonte desejada, rever cada campo e escolher um único processo de
composição/aplicação compatível com a integração NVIDIA.

O diretório Quadlet global selecionado estava vazio e o user convencional não
existia nessa leitura. Isso não exclui outras raízes, overrides ou containers.
O acesso a /etc/libvirt e qemu falhou por permissões: o seu conteúdo permanece
desconhecido. Diretórios privados da conta só tiveram as entradas imediatas
consultadas localmente; nomes e dados dos workloads não são fontes Git.

## Inputs libvirt e ativação observada em 22-10-2026

RPM identificou os providers dos nove caminhos globais selecionados. Todos
reportam a versão instalada 12.0.0-5.fc44/x86_64 e flags de configuração cn
(config/noreplace), modo esperado 0644 e owner esperado root:root. Estes são
metadados do pacote, não uma comparação com os ficheiros nativos. A leitura
autenticada inicial não produziu uma comparação válida. A comparação RPM posterior
abaixo resolveu esse limite para estes nove ficheiros; não se exportaram conteúdos ou hashes.

| Caminho em /etc/libvirt | Provider RPM observado |
| --- | --- |
| libvirtd.conf | libvirt-daemon |
| virtqemud.conf e qemu.conf | libvirt-daemon-driver-qemu |
| virtnetworkd.conf | libvirt-daemon-driver-network |
| virtstoraged.conf | libvirt-daemon-driver-storage-core |
| virtproxyd.conf | libvirt-daemon-proxy |
| virtlogd.conf | libvirt-daemon-log |
| virtlockd.conf | libvirt-daemon-lock |
| libvirt.conf | libvirt-libs |

libvirt.conf é o cliente global; o namespace XDG da conta continua separado.
paths libvirt-host inclui agora esta nona localização externa. Os providers
oferecem candidatos de distribuição para reconstrução, não uma fonte provada
das alterações locais. Não são novos requisitos de instalação nem novos writers.
Os defaults nativos libvirt não foram declarados conformes por analogia com os
defaults Docker/Podman anteriormente verificados; tiveram comparação própria abaixo.

A consulta systemd dos 31 membros system encontrou 16 sockets modulares ativos
e listening. virtqemud.socket está ativo/enabled e virtqemud.service está
inactive/dead, mas enabled. libvirtd.service, libvirtd.socket e os sockets
TCP/TLS selecionados estão inactive/dead e disabled. Isto confirma o uso observado
de ativação modular QEMU nesse âmbito system, conforme o
[procedimento libvirt](https://libvirt.org/daemons.html#checking-whether-modular-monolithic-mode-is-in-use).
Não conclui a intenção do utilizador, ausência de guests, modo de sessões user,
acessos efetivos ou ausência de outros listeners. Os valores são observação datada,
não pedidos de enable/start para a próxima instalação.

Na ativação por sockets, systemd fornece os descritores ao daemon e várias
opções de sockets em virtqemud.conf deixam de controlar essa camada. O driver
também usa qemu.conf; [contrato virtqemud](https://libvirt.org/manpages/virtqemud.html).
Não inferir política efetiva apenas da leitura de um dos ficheiros. Não se
contactaram sockets, executaram virsh/daemons ou enumeraram guests.

```sh
sysworkspace inspect libvirt-host --live --origins --json
sysworkspace paths libvirt-host --json
# Estado de execução, sem ligação à API libvirt:
systemctl show --no-pager --property=Id,LoadState,ActiveState,SubState,UnitFileState \
  -- libvirtd.service libvirtd.socket virtqemud.service virtqemud.socket
# Associação na base RPM; não verifica o conteúdo nativo:
rpm --noplugins --rcfile /usr/lib/rpm/rpmrc --macros /usr/lib/rpm/macros \
  -qf --qf '%{NAME} %{EVR} %{ARCH}\n' -- /etc/libvirt/qemu.conf
```

Para alterar/reconstruir, rever primeiro os inputs protegidos selecionados,
opções/overrides do serviço e socket e a intenção de ativação. Se forem defaults,
preservar DNF/RPM como writer; um override próprio exige fonte pública revista,
plano, backup e recuperação antes da instalação. Config/noreplace não garante que
reinstalar o RPM reponha um ficheiro modificado. Rever candidatos e .rpmnew sem
substituir cegamente a configuração. [Semântica RPM](https://rpm.org/docs/6.0.x/man/rpm.8).

Recuperar configurações privadas por backups próprios e atributos adequados,
separando credenciais/certificados/identidades de preferências publicáveis.
Restaurar um daemon não recupera XML, discos, redes ou dados dos guests. Não
migrar libvirtd para daemons modulares, mudar permissões ou reiniciar serviços
para provar estas observações. A [regra USB](LIBVIRT-USB.md) conserva o seu âmbito
independente; a associação dos configs a RPM não encerra as restantes revisões.

### Comparação RPM posterior dos nove inputs

Em 22-10-2026, a verificação nativa autenticada passou para os nove caminhos da
tabela. Cada resultado foi ........., sem diferenças de conteúdo, tamanho, tipo/modo,
owner/grupo, mtime, link ou capacidades reportadas pelo RPM. Os cabeçalhos dos oito
providers permaneceram iguais antes/depois; o algoritmo era SHA-256 e todas as
flags de verificação estavam habilitadas. O comando terminou com código zero.
Não se publicam conteúdos nem valores de digests. A tentativa anterior sem
privilégios, com erro de permissões, não era prova de ausência.

Preservar DNF/RPM como autoridade destes defaults, sem segunda cópia ou writer
no Git. Esta decisão não adota configurações adicionais, enablement ou workloads.
Uma futura diferença exige revisão própria; não substituir automaticamente um
config/noreplace com rpm --reinstall nem usar rpm --restore para recuperar conteúdo.
O primeiro pode preservar alterações locais; o segundo recupera metadados.
Backups privados e atributos/SELinux continuam necessários antes de uma mudança.

O diagnóstico delega no [verificador RPM](https://rpm.org/docs/6.0.x/man/rpm.8),
com scripts de verificação e plugins desativados, sem resolver dependências:

```sh
sudo -- /usr/bin/env -i LC_ALL=C PATH=/usr/sbin:/usr/bin \
  /usr/bin/rpm --noplugins --rcfile /usr/lib/rpm/rpmrc --macros /usr/lib/rpm/macros \
  --verify --verbose --configfiles --noscripts --nodeps -- \
  libvirt-daemon libvirt-daemon-driver-network libvirt-daemon-driver-qemu \
  libvirt-daemon-driver-storage-core libvirt-daemon-lock libvirt-daemon-log \
  libvirt-daemon-proxy libvirt-libs
```

O comando verifica configurações pertencentes aos providers, podendo incluir
outras além dos nove caminhos selecionados. Rever os resultados por caminho;
um código global não substitui essa seleção. O relatório local exporta apenas
os nove estados reconhecidos; erros ou resultados incompletos ficam unknown.
Não prova assinatura do artefacto, instalador histórico, contexto SELinux,
configuração carregada, overrides noutras raízes, autorização ou reconstrução
integral do libvirt. Não houve scripts de pacote, transação, restart, API/socket,
enumeração de guests ou acesso a dados dos workloads.

## Namespaces da conta e restauro privado

applications.json, em app:virtualizacao, declara a preservação de quatro
namespaces observados. É uma responsabilidade administrativa da conta, sem
escritor exclusivo inferido ou transferência dos workloads para sysworkspace.
O catálogo coloca-os no domínio containers, com manager=external, sem fonte
desejada ou novos pacotes. A classe anterior EXTERNAL/OBSERVED é preservada;
nenhuma destas classes autoriza ler possíveis segredos.

| Namespace convencional | Responsabilidade e fonte | Alteração / recuperação |
| --- | --- | --- |
| ~/.config/containers | Ferramentas containers/utilizador; [Podman](https://docs.podman.io/en/latest/markdown/podman.1.html) mescla defaults e overrides. [containers-auth](https://raw.githubusercontent.com/containers/image/main/docs/containers-auth.json.5.md) admite credenciais neste namespace, além do runtime e de overrides explícitos. | Defaults globais permanecem nos pacotes. Antes de declarar um override público, escolher ficheiro/campos e gestor; autenticações e ligações têm recuperação privada. Quadlets de projetos conservam o seu dono. |
| ~/.config/libvirt | Cliente/utilizador; [URIs libvirt](https://libvirt.org/uri.html) documenta libvirt.conf XDG, aliases e escolha por ambiente/configuração. | Não inferir system/session pela pasta. Preservar ligações/identidades e definições privadas; overrides do anfitrião exigem fonte própria. |
| ~/.config/gnome-boxes | Estado local da aplicação e referências aos guests. O [procedimento Boxes](https://help.gnome.org/gnome-boxes/backup.html) distingue configuração XML e imagem de disco. | O responsável por cada VM recupera ambos por backup privado. Não importar/exportar guests através do sysworkspace; instalar pacotes não recupera discos. |
| ~/.config/virt-viewer | Aplicação/utilizador; [fonte 11.0](https://gitlab.com/virt-viewer/virt-viewer/-/raw/v11.0/src/virt-viewer-app.c) localiza settings em XDG. | Preservar preferências e ligações; o pacote declarado não recupera credenciais ou sessões. Não abrir uma consola para validar a política. |

```sh
sysworkspace inspect observed-config:containers --json
sysworkspace inspect observed-config:libvirt --json
sysworkspace inspect observed-config:gnome-boxes --json
sysworkspace inspect observed-config:virt-viewer --json
sysworkspace dependencies observed-config:containers --json
```

A consulta da política é offline e não lê essas pastas. local-state-policy é uma
relação declarada, não uma dependência de instalação, prova do writer atual ou
expansão de apply/capture. Remover a entrada no manifesto reabre a revisão;
não apaga ou restaura dados na conta. Não criar symlinks para estes namespaces
mistos para imitar a organização Git. Configurações públicas selecionadas devem
ter origem neste domínio e deployment para o destino Linux suportado pelo gestor.

A verificação dirigida de 21-10 confirmou apenas os quatro diretórios por lstat,
sem listar conteúdos ou seguir links. Os candidatos convencionais da conta
containers.conf, storage.conf, policy.json e libvirt/libvirt.conf não existiam;
isso não exclui outros inputs, roots XDG, flags ou variáveis. O ficheiro global
/etc/libvirt/libvirt.conf permaneceu inacessível. containers-common, libvirt-client
e virt-viewer tinham associação RPM instalada; rpm -q gnome-boxes não encontrou
esse RPM. Isto não exclui Flatpak, instalação manual ou dados antigos de Boxes.

repoquery --cacheonly encontrou candidatos para os dez nomes declarados nos
grupos docker/virtualizacao, sem refresh ou download. É evidência da cache datada,
não da existência atual dos artefactos remotos, versões locked, resolução da
transação ou reinstalação. Não se alteraram repositórios, locks ou requisitos.

Numa reinstalação, rever os planos dos grupos docker/virtualizacao e os defaults
globais acima. Recuperar autenticações da conta e workloads separadamente pelos
respetivos responsáveis. Antes de alterar storage, ligações ou modo libvirt,
validar consumidores e recuperação num ambiente isolado. Os procedimentos
upstream citados não foram executados nos workloads nem constituem prova do seu
backup. As políticas fecham só a responsabilidade de preservação, sem comprovar
a reconstrução privada ou a configuração efetiva dos runtimes.

## Alterar, validar e recuperar

Para pacotes, usar o gestor existente com seleção explícita e rever os limites
[de instalação](../../docs/RESTORE.md). Para configurações externas, falta primeiro
confirmar os consumidores e a intenção, os paths efetivos, atributos/SELinux e o
responsável por compor o ficheiro. Preparar fonte por domínio, plan e validação
nativa em isolamento antes de qualquer mudança autorizada. Não introduzir Ansible
ou outro writer sobre o mesmo JSON ao lado de nvidia-ctk sem um contrato único.

O [ensaio Docker/NVIDIA](DOCKER-CONFIG.md) reutiliza o validador nativo e
nvidia-ctk em Bubblewrap, com fixtures e candidato explícito opcionais. Não aplica
ficheiros ou inicia daemons. A prova do parser/compositor não confirma os efeitos
de logging/features, flags carregadas ou GPU. A configuração nativa permanece
externa, sem adoção automática por passar o ensaio.
Libvirt deve distinguir system/session e monolítico/modular; uma ligação de
diagnóstico pode ativar sockets. A leitura systemd atual evita essa ligação.

Antes de alterar um ficheiro global, preparar backup privado com atributos e
recuperação, verificar os workloads afetados e rever se reload/restart é necessário.
Rollback do ficheiro não desfaz redes, migrações de storage, containers ou dados
criados pelo runtime. Os gestores sysworkspace só recuperam os alvos declarados;
não existe ainda recuperação automática desses ficheiros externos.
[Recuperação geral](../../docs/RECOVERY.md) e
[fronteira AI Local](AI-LOCAL.md) conservam os âmbitos anteriores.

## Contratos upstream

- [Configuração do daemon Docker](https://docs.docker.com/engine/daemon/).
- [Validação dockerd](https://docs.docker.com/reference/cli/dockerd/#daemon-configuration-file).
- [Podman e configurações/overrides](https://docs.podman.io/en/latest/markdown/podman.1.html).
- [Daemons libvirt, modos e sockets](https://libvirt.org/daemons.html).
- [Configuração NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).

## Agentes de desenvolvimento (#33)

Ver [separação do Docker rootful e preflight do piloto](AGENT-ISOLATION.md).
Não confundir leitura de metadados com prova de isolamento da identidade real.
