# Política de acesso USB do anfitrião para libvirt

libvirt-usb-access preserva a regra local revista em 22-10-2026. O comentário
nativo explica a finalidade de disponibilizar este modelo USB ao grupo libvirt;
não prova que uma VM o utilize. A fonte autoritativa é
files/etc/udev/rules.d/99-sandisk-extreme-libvirt.rules, mapeada por system.json
para o mesmo nome em /etc/udev/rules.d. O gestor system é o único writer previsto.
Ansible não instala esta regra e capture=false exige revisão explícita de mudanças.

O grupo libvirt-usb-access é opt-in, separado de peripheral-rules. A inclusão no
Git declara apenas esta política de ficheiro para instalações que selecionem o
grupo; não autoriza alterar grupos/membros, daemons, dispositivos ou guests.
Os bytes, root:root e modo 0644 coincidem com o ficheiro nativo revisto. Nenhuma
instalação, reload ou trigger foi necessário para preparar esta fonte.

## Âmbito e dependências

A regra seleciona o subsistema usb e dois IDs públicos de fabricante/produto.
Não contém número de série, UUID, caminho do disco ou identidade de uma máquina
virtual. Abrange todos os dispositivos que correspondam aos seletores, não um
exemplar único. GROUP e MODE configuram permissões do nó de dispositivo, e TAG
acrescenta uaccess. A regra não altera fstab nem faz mount, attach ou passthrough.
Ver [semântica udev v259](https://www.freedesktop.org/software/systemd/man/259/udev.html).

O grupo libvirt tem de ser resolúvel por NSS. A validação early pode falhar num
Fedora limpo onde ele não exista; sysworkspace não cria esse grupo, não lhe atribui
GID fixo e não acrescenta utilizadores. Instalar o runtime e rever contas são
passos separados. Pertencer a esse grupo não prova autorização para sockets ou
APIs de libvirt, acesso efetivo ao dispositivo, ACL ou política SELinux.

O nome 99 é parte da política preservada. udev processa todos os diretórios de
regras por ordem lexicográfica. No anfitrião systemd 259, 73-seat-late.rules
seleciona o builtin uaccess quando o tag já está presente. A
[fonte v259](https://raw.githubusercontent.com/systemd/systemd/v259/rules.d/73-seat-late.rules.in)
confirma essa condição. Acrescentar o tag só em 99 não prova que essa passagem
anterior agendou o builtin; outras regras ou logind podem intervir. Não foi
verificado o ACL de um dispositivo real e não se renomeou a regra para mudar
comportamento. Acesso por grupo e ACL de sessão são verificações distintas.

[Libvirt hostdev](https://libvirt.org/formatdomain.html#usb-pci-scsi-devices)
define a atribuição USB no XML do guest. Esta regra do anfitrião não cria essa
definição, não garante exclusividade ou compatibilidade e não permite partilhar
com segurança um disco montado pelo anfitrião e um guest. XML, storage e dados de
VM continuam no respetivo projeto. Não se consultaram guests ou dispositivos.
A [montagem opcional do SSD](../storage/OPTIONAL-SSD.md) é outra responsabilidade;
não existe uma dependência declarada entre os dois componentes.

## Consultar, alterar e validar

```sh
sysworkspace inspect libvirt-usb-access --json
sysworkspace paths libvirt-usb-access --json
sysworkspace dependencies libvirt-usb-access --mermaid
sysworkspace drift --component libvirt-usb-access --system-group libvirt-usb-access --json
sysworkspace plan --layer system --system-group libvirt-usb-access
```

Editar a fonte única e rever o diff e o plano. O plano compara conteúdo, modo e
dono e chama udevadm verify, sem carregar regras ou disparar eventos. O preflight
privilegiado usa o mesmo parser sobre um candidato privado antes de backups ou
troca de ficheiros. A resolução de nomes pode consultar NSS. Isto não simula
match, acesso ou política completa de um dispositivo. O preview JSON só mostra
comandos; o payload dry-run identifica preflight_performed=false.
Drift exige o grupo explícito: só selecionar o componente conserva a exclusão
dos grupos opt-in e não verifica o ficheiro como requisito dessa instalação.

Para uma instalação futura, rever consumidores, grupo NSS, outras regras,
permissões/SELinux e forma de recuperar sem perder acesso aos dados. Selecionar
somente este grupo pelo gestor existente, depois de validar o plano concreto.
O contrato não acrescenta reload/trigger udev, mounts, alterações de contas ou
ações libvirt. Uma regra instalada pode afetar eventos futuros mesmo sem reload
explícito; restaurar o ficheiro não repõe automaticamente ACL/permissões de um nó
já existente. Não testar esse efeito na máquina ativa.

Em 22-10-2026, o plano nativo selecionado devolveu OK para conteúdo, modo/dono e
parser, sem ações previstas. Drift com grupo explícito devolveu um recurso ok,
zero drift e zero unknown; sem esse grupo manteve o recurso excluded. NSS resolveu
libvirt, sem exportar membros ou adotar GID. Estes resultados dizem respeito ao
ficheiro e aos pré-requisitos do parser, não ao dispositivo ou a guests.

## Recuperação e limites da prova

Usar o journal exato produzido por system, não assumir que a última transação
pertence a este grupo. O coordenador pré-visualiza sem executar:

```sh
sysworkspace rollback --layer system --backup /var/backups/fedora-hyprland/TRANSACAO --json
sysworkspace recover --layer system --json
```

O [procedimento de recuperação](../../docs/RECOVERY.md) preserva backup, lock e
journals legados. Rollback/recover repõem bytes, modo e dono suportados pelo
gestor; alterações posteriores são conservadas salvo decisão force explícita.
Não recuperam dados de guests, uma sessão USB ou ACL dinâmicos. Rever esses
efeitos separadamente antes de qualquer ação sobre o dispositivo.

As fixtures deste componente exercitam instalação/idempotência, backup/rollback,
interrupção/recover, preservação de edição posterior e falha de validação numa
raiz temporária. Comandos de sistema são interceptados. O parser nativo verifica
a regra selecionada, sem PROGRAM/IMPORT/RUN ou teste de dispositivo. Não equivalem
a ensaio privilegiado SELinux, acesso USB real ou passthrough numa VM.

A fonte 03c988f093911ee49d71167750561cbd91726d91 passou 1336 testes nativos
sem skips e a suite Fedora 44 com 28 skips, além dos scanners e benchmark.
O parser nativo foi verificado no anfitrião. A prova em raiz temporária não foi
reclassificada como ensaio privilegiado ou de hardware; [resultados](../../docs/VALIDATION.md#regra-usb-libvirt-opt-in--22-10-2026).

O cenário privilegiado libvirt-usb-access passou no run
8ae3909977c34a5695f857623e065cdb, árvore d442fe8277da3ffbc18150bdb76054b77ca57979,
em três boots/dois reboots, com Enforcing. O parser recusou o grupo NSS ausente;
depois passaram publicação/labels, idempotência, rollback, preservação de edição
posterior e recover após interrupção/reboot. O grupo vazio sintético foi removido
e os hashes das tabelas ativas de contas regressaram à baseline. Imagem original
intacta e credenciais de controlo removidas. Não testa USB, uaccess/ACL reais,
libvirt ou guests, nem fixa GID ou cria grupos na estação.
[Contrato e comandos](../../automation/testing/VM.md#regra-usb-libvirt-sem-dispositivos).
[Evidência e limites](../../docs/VALIDATION.md#regra-usb-libvirt-privilegiada-em-vm--23-10-2026).
