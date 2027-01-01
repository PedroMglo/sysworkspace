# Ensaio numa VM Fedora descartável

## Arranque Ollama com consumidor sintético

```sh
sysworkspace test --environment vm --scenario ollama-startup --json
sysworkspace test --environment vm --scenario ollama-startup --execute
```

O cenário usa apenas o payload real do grupo opt-in ollama-startup, sem ficheiros
ou novos formatos do gestor. Em três boots Fedora/SELinux enforcing, uma unidade
ollama.service própria do fixture executa sleep com rede/dispositivos privados.
Não instala runtime, conta Ollama, bibliotecas, modelos ou configurações externas.
Recusa paths já existentes, unidade/payload diferentes e execução fora do guest.

Enable nativo cria o link persistente sem iniciar o consumidor; apply repetido
não cria outra transação e rollback retira o link. A aplicação seguinte termina
o processo de controlo logo depois do enable nativo, conservando o journal
interrompido. O reboot inicia o consumidor sintético; novo apply tem de ficar
bloqueado até recover. Recover desativa o próximo arranque, preservando o processo
já iniciado, que só o fixture para explicitamente. O terceiro boot confirma
disabled/inactive e permite remover apenas o ficheiro próprio conferido.

Rollback de enablement não é paragem de modelos/workloads. A prova do daemon real,
bundle/API e conta pertence ao cenário ollama-service, com limites separados.
Este ensaio não contacta a API, não mede memória/GPU e não altera o anfitrião.
[Política e procedimento](../../domains/services/OLLAMA.md#arranque-automático-escolhido-para-reconstrução).

Este ambiente pertence ao projeto sysworkspace. Usa ferramentas já disponíveis
na conta; não instala pacotes nem altera políticas do anfitrião. O default apenas
mostra o comando e o âmbito. A execução cria ficheiros privados em local/ e inicia
QEMU como utilizador, sem sudo no anfitrião.

```sh
sysworkspace test --environment vm --json
# Rever/stage as fontes e verificar o índice antes de executar:
.venv/security/bin/python scripts/security_gate.py commit
sysworkspace test --environment vm --execute --fetch
# Cenário adicional explícito; conserva journald/HOME como omissão:
sysworkspace test --environment vm --scenario performance --json
sysworkspace test --environment vm --scenario performance --execute
sysworkspace test --environment vm --scenario peripheral-rules --json
sysworkspace test --environment vm --scenario peripheral-rules --execute
sysworkspace test --environment vm --scenario home-recovery --json
sysworkspace test --environment vm --scenario home-recovery --execute
sysworkspace test --environment vm --scenario network-routing --json
sysworkspace test --environment vm --scenario network-routing --execute
sysworkspace test --environment vm --scenario firewall-zones --json
sysworkspace test --environment vm --scenario firewall-zones --execute --fetch
sysworkspace test --environment vm --scenario home-metadata --json
sysworkspace test --environment vm --scenario home-metadata --execute
```

`commit` é o nome do validador, sem commit nem assinatura. A forma direta é
`python3 automation/testing/fedora_vm.py`; acrescentar `--run` para executar e
`--fetch` para obter a imagem pública se faltar. Sem KVM acessível à conta, usar
explicitamente `--accel tcg`, mais lento; o ensaio não muda permissões de /dev/kvm.
`--fetch` não atualiza silenciosamente a versão fixada. Downloads parciais são
preservados para inspeção antes de repetir.

## Fontes e isolamento

vm-environment.json fixa Fedora Cloud 44, URL, SHA-256, certificado público e
fingerprint do signatário. A assinatura do CHECKSUM é verificada com GPG/gpgv num
diretório temporário que só contém o certificado público selecionado em keys/.
Não usa o keyring pessoal ou a YubiKey. Só depois verifica o hash da imagem e
o formato qcow2, recusando backing externo. A base fica read-only e o hash é
confirmado de novo no fim. Atualizar a versão exige revisão destes dados.

runtime-packages.json fixa também o RPM python3-tomlkit Fedora 44 por URL, tamanho
e SHA-256. --fetch obtém esse artefacto público antes do arranque; o anfitrião só
verifica bytes e assinatura com a confiança RPM existente, sem importar chaves.
Após a guarda de identidade, o guest verifica um snapshot privado com a chave
Fedora fixada e instala-o por DNF, todos os repos desativados e
localpkg_gpgcheck=1. A base e a rede restrita permanecem; não há instalação no host.
[Contrato da dependência](../../docs/adr/0016-partial-toml-preferences.md).

Só authentication acrescenta authentication-packages.json: libcbor, libfido2,
pam-u2f e pamtester x86_64, com URL Fedora 44, tamanho, SHA-256 e assinatura verificados.
O runtime Python comum conserva o seu contrato noarch. O preview mostra o bundle
específico e não o obtém; --run exige os quatro artefactos antes de criar chaves ou
arrancar a VM. A transferência usa local/authentication-rpms apenas no guest.
Não se extrai ou instala o módulo no anfitrião.

O export contém apenas ficheiros regulares do índice Git revisto. Alterações
não preparadas, ficheiros privados, symlinks e submodules são recusados. Não
exporta .git, HOME, caches ou workloads. HEAD e tree do índice ficam no relatório,
permitindo testar fontes cuja assinatura aguarda o utilizador.
Os exports atualizam a cache do índice com git write-tree: executar os exports
de contentor/VM sequencialmente e não alterar o índice durante a captura. Uma
colisão de index.lock falha antes do arranque; não remover o lock de outro processo.

Cada execução tem UUID e diretório 0700, overlay novo, 2 vCPU e 2 GiB de RAM.
Não usa libvirt, discos físicos, passthrough, mounts ou sockets do anfitrião.
A rede user-mode está restrita, sem saída do guest nem IPv6; só há SSH encaminhado
de uma porta efémera de 127.0.0.1. O download público ocorre no anfitrião antes
do arranque. A imagem de teste não recebe proxies, agentes SSH ou credenciais reais.

O seed NoCloud contém chaves SSH criadas só para este teste e um marcador de
identidade. A conta fedora tem password bloqueada e sudo sem password **apenas
no guest descartável**; root e passwords estão desativados no SSH de controlo. O cliente usa
host key previamente fixada, identidade explícita, sem configuração pessoal,
agente ou forwarding. O código guest recusa executar fora do checkout fixo,
produto SMBIOS e marcador root correspondente ao UUID, antes de alterar ficheiros.

## Âmbito comprovado pelo ensaio

O cenário opt-in [authentication](../../domains/security/AUTHENTICATION.md)
acrescenta três arranques com authselect real, preview sem ativação, quatro inputs
PAM/sudo, sintaxe sudoers, labels SELinux, idempotência, backup-restore nativo,
rollback e recuperação de uma escrita parcial anterior à ativação. O guest não
tem pam_u2f.so na imagem base: o cenário instala agora o bundle assinado por DNF
offline, recusa upgrades e protege todos os pacotes preexistentes. Um checkpoint
privado regista a baseline e apenas os novos pacotes, permitindo recuperar uma
instalação parcial no fixture sem remover a base. Mudanças independentes bloqueiam
a operação; este checkpoint de ensaio não substitui DNF ou os journals system.
Depois verifica digest RPM, loader/símbolos nativos e label SELinux do módulo,
sem chamar funções PAM nesse verificador de loader. O pamtester Fedora separado
chama authenticate e, nos casos positivos, acct_mgmt, com uma conta sintética
sem HOME/mail/subids. Compara password correta/incorreta nos serviços sudo-password
e password-auth e recusa sudo-yubikey/system-auth sem inscrição, mesmo com password
correta. A password aleatória só passa por stdin; não entra em argv, Git ou logs.
A conta é removida em finally e as tabelas de contas ativas têm de voltar aos
hashes iniciais, mantidos só em memória. Mudanças independentes da identidade
bloqueiam a remoção. Este subteste pamtester não abre sessões nem tenta um login completo.
Repete após reboot; após recuperar seleção/ficheiros,
remove apenas os pacotes acrescentados e confirma a mesma lista RPM inicial.
Os artefactos staged são removidos no fim. Uma falha deixa o overlay/checkpoint
privados para diagnóstico; não é uma prova de corte durante uma transação RPM.
SSH de controlo/NOPASSWD não provam login com password ou YubiKey.
Não se alteram autenticação ou pacotes no anfitrião. A interrupção é de
processo; o cenário não força um corte de energia nem testa recuperação offline.

O cenário authentication inclui agora um subteste SSH separado, antes/depois do
reboot: servidor nativo numa network namespace com apenas loopback, sem exposição
na rede do guest ou do anfitrião. Usa o PAM sshd existente e password-auth, sem
mudar as stacks ou retirar o requisito U2F de system-auth. Uma identidade nova
sem HOME/mail/subids só pode executar id -u; o UID tem de coincidir. A password
errada exige uma recusa de autenticação específica: erro de ligação, host key ou
outro exit 255 não é prova. Não há TTY, forwarding, root ou autenticação por chave.

A password aleatória passa por stdin a chpasswd e por um ficheiro privado
temporário ao askpass, sem entrar em argv/ambiente ou ser registada pelo controlador.
A chave de servidor é gerada para o ensaio e fixada no cliente. O backend público
crypto-policies DEFAULT e labels nativos mantêm-se; aliases de outros destinos
são recusados. Não se lê qualquer chave da estação. O teste remove só a conta,
namespace e ficheiros criados, e exige tabelas ativas/PAM iguais aos anteriores.
Nove testes de proteção cobrem guardas, controlos negativos, privacidade e limpeza
após sucesso/falha. [Prova e limites](../../domains/security/AUTHENTICATION.md#sessão-ssh-com-password-e-identidade-sintética).

O cenário journald executa também test_toml_fragment.py com os fragmentos reais,
estado privado sintético, planos, captura, idempotência, conflitos e rollback.
Não lê perfis autenticados nem inicia as aplicações Atuin/OpenLogi.
Executa ainda test_application_services.py para provar a retirada do escritor
HOME da unidade/link, preservação dos outputs e recuperação dos journals antigos.

O cenário journald, selecionado por omissão, usa três arranques, com dois reboots
e poweroff final:

1. Restaurar HOME portable, verificar idempotência e launcher; aplicar realmente
   apenas o grupo journald pelo gestor privilegiado, verificar journal, serviço
   ativo e label SELinux do destino. A segunda aplicação é um no-op. O launcher
   consulta ainda a proveniência RPM de python3, sem executar version probes.
   Uma distribuição Python user fictícia comprova associação RECORD e captura
   sanitizada: fica OBSERVED, os manifestos desejados conservam os hashes e um
   .pth de teste não é carregado pelo launcher. Não instala pacotes de terceiros.
   Uma fixture de prefixo Coucou usa exclusivamente dois ficheiros literais nunca
   executados: prova plano sem escrita, publicação Linux sem substituição e
   idempotência. Confirma que o restauro portable por omissão omite Coucou e
   seleciona explicitamente só o launcher HOME. Exercita a recuperação de uma
   edição, verifica os metadados e volta a remover o launcher pelo journal da
   ativação, conservando o prefixo. Não instala o RPM real, não
   executa hooks/IPC/app nem prova a sessão gráfica ou compatibilidade de dados.
   Consulta ainda vm.swappiness por /proc/sys e confirma o âmbito de runtime,
   sem instalar o grupo performance nem escrever parâmetros do kernel.
   A consulta boot lê metadados reais, conserva a falta de acesso BLS quando existe
   e não altera fontes. No terceiro arranque repete a leitura de runtime; isso não
   equivale a reconstruir o bootloader ou provar uma alteração de argumentos.
   `generated` consulta ainda metadados reais e confirma uma unidade system
   gerada com entrada fstab, sem executar generators ou publicar essa observação.
   Um gestor user indisponível continua parcial; o ensaio não inicia um bus.
   `inspect --live` relaciona ainda o fragmento HOME de protonvpn-app com o seu
   resource ID e gestor, mantendo a aplicação inativa antes/depois da consulta.
   Isso não verifica conteúdo, não instala a VPN e não confunde configuração do
   daemon journald com overrides da sua unidade systemd.
   O launcher também pré-visualiza apply --json perante um alvo deliberadamente
   divergente, verificando que nem os bytes nem a lista de backups mudam; repõe
   depois os bytes da fixture. Não executa esse helper de diagnóstico.
   A fase apply inclui uma fixture temporária de LLMNR apenas no guest: deriva
   o valor desejado da fonte, confirma a propriedade carregada, edita o ficheiro
   sem restart e comprova que o valor carregado se mantém, depois faz restart e
   deteta a divergência. Com o resolved parado, a leitura deve ser unknown sem
   o ativar. No finally remove a fixture e repõe o valor global inicial. Não usa
   servidores, nomes, contas ou consultas DNS reais do anfitrião; não aplica o
   grupo network nem prova a VPN ou fugas DNS. A rotina root valida a identidade
   descartável antes de comandos ou ficheiros.
   Ainda no guest, uma fixture root em /run/systemd/system compara Triggers com
   o default de nome do timer, Unit= explícito e um drop-in que altera o destino.
   Os timers/serviços ficam inativos; um marcador confirma que ExecStart não foi
   executado. A fixture e os seus drop-ins são removidos e o gestor recarregado.
   Nenhuma unidade ou configuração de rede da estação é alterada por essa prova.
   Uma árvore de transação privada em /run, com ownership root real, prova também
   a resolução restrita sbin → bin, backup pelo path lógico, rollback e recover
   de journal legado sem pin. Uma mudança de resolução bloqueia até --force;
   repor a topologia permite repetir recover. Uma fixture no bin real do guest
   prova o leitor root isolado através do alias da imagem Fedora. Não executa
   helpers/ficheiros de teste e remove só as fixtures próprias.
2. Após reboot, confirmar persistência e fazer rollback HOME/sistema. Criar uma
   transação journald e interromper o processo depois dos ficheiros, antes da ação,
   usando o motor real no guest, sem introduzir failpoints no gestor de produção.
3. Após novo reboot, confirmar que a transação incompleta bloqueia nova aplicação;
   executar recover, verificar ficheiros originais, journal final e renovação do
   PID do journald ativo. Desligar o guest.

O cenário cobre interrupção de processo seguida de reboot normal. Não simula
falha física do disco ou corte de energia durante uma escrita. Só instala o grupo
journald, não toda a configuração privilegiada. Não prova desktop gráfico,
drivers, bootloader, PAM/YubiKey, contas, storage ou integração VPN/firewall real.
O [contrato integral](../../docs/DELIVERY.md) continua aberto.

## Cenário firewall-zones

Este cenário é separado de network-routing e não aplica o grupo network completo.
Deriva as duas zonas de manifests/system.json, com os mesmos bytes/mode/owner e
ação de reload; exclui routing, DNS, Cockpit, Polkit e restantes ficheiros/ações.
firewall-packages.json fixa seis RPMs públicos Fedora 44 para o guest, incluindo
firewalld 2.4.0 da release. A instalação verifica hash/tamanho, assinatura Fedora
e cabeçalho, sem upgrades ou dependências da rede. Não prova a mesma versão
instalada na estação. [Contrato e limites](../../domains/networking/FIREWALL.md#ensaio-descartável-das-duas-zonas).

1. Instalar o bundle apenas no guest, proteger a baseline RPM e iniciar/habilitar
   firewalld nessa VM. Aplicar apenas as duas zonas pelo motor system real, validar
   os quatro checks permanent/runtime, labels SELinux, compilação nftables e
   idempotência. Veth/netns sintéticos exercitam aceitação/rejeição IPv4/IPv6,
   com controlos positivos antes/depois; remover as fixtures runtime no fim.
2. Após reboot, confirmar zonas carregadas e fazer rollback, incluindo reload.
   Interromper uma nova transação após o primeiro XML, antes do segundo e do reload.
3. Após novo reboot, confirmar que o XML parcial foi consumido e que nova aplicação
   fica bloqueada. Recover restaura ficheiros/defaults carregados e reaplica o
   reload pendente. Parar/desabilitar o firewalld de teste, remover apenas os
   pacotes acrescentados e confirmar baseline RPM/tabelas nftables iniciais.

O teste usa a LAN derivada do XML e interfaces veth, incluindo uma chamada
tailscale0 que não é um túnel. Não contacta VPNs, peers, DNS ou workloads. A VM
conserva a rede SSH de controlo na zona public; não muda o default para a zona
restritiva de teste. Não prova forwarding, tráfego real VPN/kill switch, todas
as regras/overrides da estação ou suspensão/corte durante uma transação RPM.
Uma falha conserva o overlay/relatório privados; não recorrer à rede ativa.

## Cenário boot-arguments

O cenário `--scenario boot-arguments` usa quatro arranques/três reboots e grubby
apenas no guest: marcador sintético na entrada atual por omissão, idempotência,
preservação de outro argumento, interrupção antes do checkpoint e recuperação
confirmada no quarto arranque. Requer BLS Type 1 literal e grubby já disponível;
não altera o boot do anfitrião, instala bootloaders ou prova Secure Boot/UKIs/media.
O contrato fica junto do domínio em [BOOT](../../domains/system/BOOT.md#ensaio-isolado-de-argumentos-bls).

## Cenário initramfs

O cenário opt-in --scenario initramfs usa quatro arranques e três reboots normais,
com a imagem Fedora verificada e o isolamento existentes. Dracut gera um candidato
para o kernel atual em diretório privado do /boot do guest; lsinitrd verifica um
hook sintético antes da publicação. O marcador em /run/initramfs após reboot
distingue imagem gerada de imagem efetivamente consumida. Backup por hardlink
retém inode/atributos, conflitos posteriores bloqueiam rollback, e uma publicação
interrompida antes do checkpoint é recuperada após o terceiro arranque. O quarto
confirma a imagem original e ausência do marcador. SELinux permanece Enforcing.

```sh
sysworkspace test --environment vm --scenario initramfs --json
sysworkspace test --environment vm --scenario initramfs --execute
```

Não instala pacotes, muda argumentos BLS/defaults, toca no boot do anfitrião ou
introduz um gestor de produção. Requer dracut/lsinitrd já presentes e uma imagem
initramfs convencional única para a entrada corrente. UKIs, imagens de mais de
256 MiB, aliases e tipos especiais são recusados. Não prova UEFI/Secure Boot,
drivers físicos, LUKS, recuperação por media ou cortes de energia; logs/preimages
ficam privados no overlay. [Contrato e recuperação](../../domains/system/BOOT.md#reconstrução-de-initramfs-em-isolamento).

## Cenário uefi-boot

O cenário opt-in uefi-boot usa dois arranques/um reboot com inputs OVMF públicos
fixados em uefi-firmware.json. O descriptor exige firmware x86_64/q35, SMM,
Secure Boot e certificados pré-inscritos pelo fornecedor. Cada ficheiro tem
tamanho/hash; o código e o template de variáveis são copiados para o diretório
privado do ensaio. QEMU recebe só essas cópias raw: código read-only, variável
privada gravável e proteção pflash por SMM. Os inputs públicos são revistos no fim.

```sh
sysworkspace test --environment vm --scenario uefi-boot --json
python3 automation/testing/fedora_vm.py --scenario uefi-boot
sysworkspace test --environment vm --scenario uefi-boot --execute
```

Os dois primeiros são previews; não leem firmware nativo, criam pflash ou lançam
QEMU. A execução usa ficheiros vendor com os hashes exatos, ou cópias públicas
em local/vm-rebuild/cache/firmware com os mesmos nomes/hashes. A origem RPM exata
está no JSON; a URL pública foi verificada na preparação. Ao obter esse RPM,
verificar assinatura Fedora antes de extrair somente os três inputs para a cache.
O ensaio não instala firmware nem altera pacotes no anfitrião. --fetch conserva o âmbito anterior de
imagem/runtime; não descarrega ou instala firmware automaticamente.

No guest, a guarda precede todas as leituras. Consultam-se apenas SecureBoot,
SetupMode e o modo lockdown do kernel; exigem-se Secure Boot ativo, SetupMode
desligado, lockdown integrity/confidentiality e SELinux Enforcing nos dois boots.
O diagnóstico não lê/exporta PK/KEK/db, MOK ou BootOrder do guest; firmware e kernel
usam naturalmente o seu estado virtual de arranque. Não se leem variáveis do anfitrião. Um indicador
inativo, formato desconhecido ou dado inacessível faz falhar o ensaio.

O template tem certificados públicos de distribuição, sem identidades da estação.
Não se altera firmware físico, cria enrollment, instala um bootloader ou prova
recuperação por media, TPM, GPU, UKIs ou recusa de cada imagem adulterada. A
evidência é dos indicadores efetivos no guest com aquele firmware/kernel;
não certifica a máquina pessoal. O varstore privado do ensaio fica no overlay/run.

## Cenário bootloader-recovery

Este cenário usa o mesmo firmware público/cópias privadas do ensaio UEFI, com
quatro arranques e três RPMs fixados em bootloader-packages.json. A imagem tem de
conter exatamente essas versões: não há upgrade, downgrade ou instalação de
dependências. --fetch obtém apenas os artefactos públicos declarados em falta;
hash, identidade RPM e assinatura Fedora são verificados antes do lançamento.

```sh
sysworkspace test --environment vm --scenario bootloader-recovery --json
sysworkspace test --environment vm --scenario bootloader-recovery --execute --fetch
```

O preview não descarrega, copia firmware ou executa QEMU. No guest, a guarda e
os pré-requisitos precedem qualquer operação. Cinco preimages/atributos ficam
privados; o fixture remove somente três binários EFI e os dois grub.cfg. O gerador
nativo recria primeiro o config principal com --no-grubenv-update, verificando
BLS antes de prosseguir; evita a regeneração ampla do scriptlet common. DNF
reinstala os três RPMs locais da mesma versão, com todos os repositórios desligados
e a baseline de pacotes protegida. Os scriptlets vendor fazem a publicação;
os três binários finais têm de corresponder aos digests dos RPMs assinados, e
grub2-script-check tem de aceitar os dois configs. BLS, default e inventário RPM
mantêm-se. O próximo boot volta a exigir os indicadores Secure Boot/lockdown/SELinux.

Rollback recusa uma edição posterior antes de restaurar qualquer destino e repõe
bytes, owner, modo e xattrs suportados. Uma segunda reparação termina abruptamente
depois da transação nativa e do checkpoint de resultados, antes do recibo final;
o boot seguinte recupera as preimages e o quarto confirma o arranque recuperado.
Não simula interrupção dentro de DNF, corte de energia ou perda da partição EFI.
Não prova identidade de inodes FAT ou deteção de substituições independentes com
bytes/atributos idênticos. Os checkpoints pertencem ao fixture, sem novo gestor
de produção/journal system. [Procedimento e limites](../../domains/system/BOOT.md#recuperação-uefi-de-ficheiros-shimgrub).

## Cenário storage-mounts

`--scenario storage-mounts` está descrito junto do domínio em
[storage/RECOVERY](../../domains/storage/RECOVERY.md#ensaio-descartável).
Usa três arranques, um ficheiro Btrfs loop de 256 MiB apenas no guest e o gestor
privilegiado real: validação prévia fstab, montagem persistente, retenção dos dados,
idempotência, rollback com conflito e recover após interrupção/reboot. Não usa
discos ou fstab do anfitrião nem prova a recuperação integral de storage nativo.

## Cenário accounts

`--scenario accounts` usa três arranques, uma conta bloqueada/nologin e dois grupos
sintéticos. Ferramentas nativas recriam IDs/memberships/subids, preservam dois
ficheiros de teste com ACL/xattr/SELinux, recusam colisão e completam recuperação
interrompida após reboot. setpriv testa acesso DAC sem capabilities, não login.
Não altera a conta fedora de controlo ou usa contas/dados do anfitrião.
[Contrato e limites](../../domains/system/ACCOUNTS.md#ensaio-isolado-de-recuperação-de-identidade).

## Cenário performance

--scenario performance usa o mesmo isolamento, imagem verificada e três arranques,
com um guest separado que reutiliza a guarda de identidade. Aceita exclusivamente
os dois ficheiros e duas chaves numéricas já declarados no grupo performance; os
valores desejados derivam das fontes. Não restaura HOME nem inclui outros grupos.

1. Registar os valores iniciais do kernel, rever o plano, aplicar o payload real,
   confirmar os valores efetivos, labels SELinux e uma segunda aplicação sem mudanças.
2. Após reboot, confirmar persistência e fazer rollback dos ficheiros e valores
   iniciais. Interromper outra transação depois dos ficheiros e antes do restart.
3. Após reboot, confirmar o consumo da política pendente, o bloqueio de nova
   aplicação e recover dos ficheiros e parâmetros iniciais; desligar o guest.
   Antes de desligar, ensaiar também substituição de ficheiros já existentes com
   runtime diferente e remoção de uma atribuição, recuperando ambos separadamente.
   Alterar só o input dedicado de swappiness confirma a autoridade única dessa
   fonte; o valor alternativo do ensaio é recuperado pelo mesmo journal.

Este ensaio encontrou e comprovou a correção de uma falha de runtime que os testes
de ficheiros não detetavam. [ADR 0005](../../docs/adr/0005-sysctl-runtime-recovery.md).
Não simula falha física, atualização do kernel ou todos os grupos de hardware.
O seed conserva o hostname da imagem: a identidade usa SMBIOS/UUID e o marcador
root, sem depender de alterações de hostname durante o arranque. Os metadados
NoCloud contêm só instance-id, sem local-hostname: este último ainda provocava
uma tentativa de alteração na fase local, apesar de preserve_hostname no user-data.
O [contrato de hostname do cloud-init](https://docs.cloud-init.io/en/25.2/reference/yaml_examples/update_hostname.html)
descreve os papéis desses campos. Erros cloud-init
continuam a parar o teste; não se ignora o seu estado degradado.
O diagnóstico privado de falha inclui agora status --long --format=json.

## Cenário peripheral-rules

Aceita exclusivamente os três destinos do grupo e metadados root:root/0644.
O único action descriptor permitido é o daemon-reload com watch /etc/systemd/,
que fica skipped porque estes ficheiros não pertencem a esse prefixo. Não chama
udevadm control/trigger nem altera outros grupos, HOME, drivers ou bootloader.

1. Num overlay novo, executar o plano/parser nativo, aplicar, validar os ficheiros
   e labels SELinux e repetir a aplicação sem criar outra transação.
2. Após reboot, confirmar ficheiros/parser e rollback para ausência. Interromper
   uma segunda transação imediatamente após a primeira escrita confirmada no
   journal, antes das duas restantes. Criar um ficheiro independente num alvo
   ainda pending.
3. Após reboot, confirmar o bloqueio de nova aplicação; recover remove a escrita
   feita e preserva o alvo pending independente. Só depois remove esse fixture
   por conteúdo/identidade confirmados e desliga o guest.

Isto prova políticas guardadas e recuperação parcial; não prova match/efeitos nos
periféricos reais nem reposição de ACLs/sysfs produzidos por eventos.

## Cenário home-recovery

Usa um HOME sintético separado no guest, sem aplicar as preferências reais. São
três arranques, dois cortes abruptos e poweroff final, sem reboots normais entre
fases. O controlador termina apenas o seu processo QEMU, depois de confirmar
UUID/instante de criação. Não emite shutdown no guest antes dos dois cortes.

1. Preparar dois ficheiros e um link fictício. Sincronizar apenas a baseline do
   guest. Interromper o processo HOME depois da primeira publicação, antes do
   checkpoint done; criar independentemente outro alvo pending com os mesmos
   bytes desejados. Confirmar que uma nova aplicação está bloqueada e cortar QEMU.
2. Após novo boot, recover pela CLI central repõe bytes/modo originais e preserva
   o alvo pending independente. Aplicar novamente, confirmar idempotência e
   interromper rollback depois da primeira reposição, antes do checkpoint restored.
   Cortar QEMU outra vez.
3. Criar outro link independente idêntico ao destino já removido antes do corte.
   Recover/dry-run e force não podem atribuir-lhe a identidade antiga. A fixture
   preserva-o num nome separado, sem seguir o target ou alterar o journal; recover
   retoma a reposição e conserva ambos os recursos independentes. Um journal
   prepared antigo sem prova exige revisão explícita; a lista vazia preserva todos
   os alvos e arquiva os metadados originais. Confirmar recover idempotente e desligar.

Não há sync global depois das interrupções; a durabilidade depende das operações
de fsync do gestor. O relatório indica o filesystem testado. A prova não simula
corrupção física, todos os filesystems/dispositivos nem toda a configuração HOME.
O [ADR 0009](../../docs/adr/0009-durable-home-recovery.md) define o contrato,
conflitos, compatibilidade e limites do lock consultivo.

## Cenário network-routing

Para a resolução de nomes, consultar também o [cenário network-dns](#cenário-network-dns).

Um único arranque, sem reboot, seguido de poweroff. A guarda de identidade é
verificada antes de qualquer sudo/comando. Só no guest cria um namespace de rede
com nome derivado do UUID e quatro interfaces dummy: LAN, WAN, VPN e kill switch
sintéticos. Não move interfaces nem liga esse namespace à rede principal.
[ip netns](https://man7.org/linux/man-pages/man8/ip-netns.8.html) mantém uma pilha
de rede separada. O teste remove apenas o seu namespace no final ou em falha.

Executa o helper real a partir da fonte declarada, sem instalar o grupo network.
Dois processos aplicam simultaneamente, partilhando o flock existente. Confirma
exatamente duas regras próprias, reaplicação idempotente, rota LAN específica em
main e default marcada na tabela Proton. Injeta uma regra entre 5190 e 5200,
uma prioridade zero não padrão e um seletor extra: o verificador deve acusar
conflito. Não corrige regras estrangeiras automaticamente.

A observação route_decisions consulta IPv4/IPv6 normais e marcados e confirma o
tipo dummy das interfaces sintéticas. O helper IPv4 deve preservar regras e
rotas IPv6. Uma regra/tabela IPv6 independente de fixture altera apenas a consulta
marcada; a retirada dos defaults mostra fallback e depois falta de resultado
utilizável nessa família, mantendo os resultados IPv4. Repõe regras/rotas antes
de testar remove e confirma as regras do namespace principal IPv4 e IPv6 intactas.
Não se instala essa política IPv6 na estação nem se atribui um proprietário pelo nome.

Retirar a rota VPN no fixture deixa a default dummy do kill switch; retirar também
essa default faz a pesquisa escolher a WAN sintética. Esse controlo negativo
comprova que as regras próprias não garantem isoladamente ausência de fuga. Depois
de repor os fixtures, remove duas vezes as regras próprias, conservando regras e
rotas anteriores; confirma a remoção do namespace e as regras inalteradas da rede
principal do guest. As pesquisas ip route get não enviam tráfego externo.

Não instala/autentica Proton ou Tailscale, não valida nftables, DNS, IPv6 real, túneis,
kill switch real ou acessibilidade ponta a ponta. É uma prova do helper e do
policy routing IPv4 do kernel, com [contrato e recuperação](../../domains/networking/ROUTING.md).

### Extensão de tráfego TCP sintético

O mesmo cenário executa depois vm_routing_traffic.py, com nova guarda de identidade
antes de qualquer fonte, ficheiro, processo ou comando. Cria quatro namespaces
novos, pares veth privados entre a origem e peers LAN/WAN/VPN, e um dummy de
bloqueio. Nenhuma interface existente é movida, ligada ou reconfigurada; todas as
interfaces sintéticas ficam nesses namespaces, sem ligação à rede principal.

Listeners Python nativos devolvem uma identidade fixa. Os clientes usam SO_MARK
antes de connect: confirma-se a rota LAN específica, o peer VPN para o destino
marcado e a preservação do timeout não marcado. Retirar a default VPN deixa o
dummy e exige timeout explícito; um erro de rede genérico não passa. Um controlo
positivo WAN direto continua disponível. Retirar também o dummy permite atingir
o peer WAN, mesmo com check:routing ok, expondo o limite desse check.

IPv6 tem controlo TCP independente: o helper IPv4 não muda o peer WAN. Uma regra
IPv6 sintética separada desvia apenas o cliente marcado para o peer VPN; a sua
remoção repõe a WAN. Isso não prova a política IPv6 da Proton/Tailscale real.
Após repor os fixtures e remover duas vezes o helper, repetem-se os controlos.
Os três servidores e quatro namespaces são removidos; links e regras IPv4/IPv6
do namespace principal do guest têm de coincidir com os anteriores. Falhas de
limpeza não são ignoradas nem impedem a tentativa dos restantes recursos próprios.

Em 23-10-2026, o run fce225f0168a4e99bd963e3722da0f52 passou o cenário completo,
árvore 35830110977ee98727a4283f8b3f79c2a0d33376, um boot sem reboot. Base e
políticas do anfitrião ficaram preservadas e as credenciais temporárias de controlo
foram removidas. Relatório privado local/routing-traffic-final-vm-report.json.
É tráfego real do kernel sobre peers sintéticos, sem clientes/contas VPN, firewall,
DNS, modelos/workloads ou tráfego da estação. Os doze testes do fixture incluem
recusa do host/colisões antes de mutações, semântica do cliente e limpeza sob falhas.

## Cenário network-dns

```sh
sysworkspace test --environment vm --scenario network-dns --json
sysworkspace test --environment vm --scenario network-dns --execute --fetch
```

Um boot/zero reboots. A guarda de identidade recusa o anfitrião antes de qualquer
leitura, processo, pacote ou configuração. O bundle de teste usa apenas dnsmasq
2.92-4.fc44 x86_64 do Fedora 44, com URL, tamanho, SHA256, assinatura e cabeçalho
verificados. O helper de pré-requisitos existente instala offline sem permitir
upgrade/remoção da base, verifica idempotência e recupera o inventário RPM no fim.
Não é um requisito global nem um novo instalador de DNS para a estação.

Dois namespaces novos contêm os servidores, ligados por veths próprias ao resolved
do guest. Inputs existentes não são alterados: recusam-se colisões de nomes ou
root domains anteriores. dnsmasq recebe configuração vazia explícita, sem hosts,
resolv.conf, includes ou upstreams. Só fornece respostas sintéticas sysworkspace.test;
não se lê uma zona real nem se implementa um protocolo DNS próprio.

resolvectl configura apenas os dois links de teste. A sequência confirma que um
root domain prevalece sobre DefaultRoute, o domínio split mais específico escolhe
o segundo servidor e os registos A/AAAA têm o nome/classe/tipo/endereço esperados.
O segundo servidor passa a ser configurado só por IPv6; a resolução deve continuar.
O controlo reforçado retira também o endereço IPv4 do peer e confirma a sua
ausência antes de consultar. Um registo A deve continuar a chegar por esse caminho:
o tipo do registo e a família de transporte DNS são verificações distintas.
O diagnóstico existente dns_links/generic_dns_links consome os metadados nativos:
um root, dois candidatos empatados, depois outro root exclusivo. O empate conserva
ambos os candidatos de configuração; a resposta recebida não prova que só um
servidor foi contactado. A retirada/reposição do root muda/restaura a resposta.

Os clientes desativam cache/stale data, síntese, pesquisa e validação DNSSEC nesta
fixture; usam só nomes/tipos fixos e DNS unicast. Um erro, tipo errado, outro nome,
endereço inesperado ou formato não suportado falha; não são tratados como sucesso.
Não há query, configuração DNS, privilégio ou instalação de pacote no anfitrião.

A limpeza tenta todos os filhos, revert dos links próprios, remoção dos veths e
namespaces, mesmo após falhas. Depois confirma metadados DNS/links iguais à baseline
do guest. O inventário RPM é recuperado e só o artefacto staged deste bundle é
removido. Não se afirma recuperar todos os efeitos dos scriptlets de pacote,
identidades criadas pelo RPM ou o estado integral da VM; o overlay é descartado.

Em 23-10-2026, o run 010bf14d7f8b4f46a9cb70ae43ca7a22 passou na árvore
f612a0bde742690b054c398ea994fdbb4ef5f555, com SELinux Enforcing reportado, base
intacta e credenciais temporárias de controlo removidas. Relatório privado
local/dns-fixture-first-vm-report.json. Passaram nove testes de guarda, preview,
manifesto, respostas/queries fechadas, origem do servidor e recuperação sob falha.
A prova é de runtime isolado: não valida VPNs reais, DNSSEC/TLS, clientes que
contornam o resolved, política persistente após reboot ou ausência de fugas.

A repetição com o controlo IPv4 retirado passou no run
45540ffaa2ab4b5abe855aefbe3f475d, árvore 8049bbbdb94bdcc2b22b3df306154238ebd614a9,
também com um boot, base intacta e credenciais temporárias removidas. O relatório
local/dns-transport-control-final-vm-report.json regista explicitamente esse controlo.
Uma tentativa anterior foi recusada por index.lock durante exportações concorrentes,
antes de criar/arrancar a VM; repetiu-se depois da exportação do contentor, sem
remover locks ou contornar a validação do índice.

Fontes primárias: [resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html),
[resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html),
[JSON RR v259](https://github.com/systemd/systemd/blob/v259/src/shared/dns-rr.c),
[cliente v259](https://github.com/systemd/systemd/blob/v259/src/resolve/resolvectl.c)
e [dnsmasq](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html).

## Cenário home-metadata

Três arranques e dois cortes abruptos, como home-recovery, num guest novo com
SELinux enforcing. Usa apenas três alvos sintéticos exatos em /home/fedora/.local/bin,
para consultar o default real do caminho Fedora; não aplica HOME completo.
O binding RPM é identificado no relatório. Todos os comandos, inclusive chcon
privilegiado nos fixtures, ficam atrás da guarda de identidade do guest.

1. Preservar contexto personalizado/ACL/user.* de um ficheiro e contexto do link;
   criar um executável de fixture com label default, verificar e executar apenas
   esse código literal revisto. Uma edição só de metadados bloqueia rollback global;
   force explícito no fixture recupera o snapshot. Depois interromper outro apply
   após publicar e antes de done. Criar um pending independente com bytes iguais,
   metadata próprio e fsync; cortar QEMU sem sync global após a interrupção.
2. Recover pela CLI repõe os metadados originais e preserva o pending independente.
   Interromper rollback depois de repor o link, antes de restored; cortar de novo.
3. Recover retoma sem perder ACL/labels/user.* ou o alvo independente; confirmar
   idempotência e desligar. Não prova outros namespaces xattr nem corrupção física.

O [ADR 0010](../../docs/adr/0010-home-inode-metadata.md) define propriedade, privacidade,
migração e limites. Nenhum destes testes altera a conta, labels ou políticas do host.

## Relatórios e limpeza

O resultado fica em local/fedora-vm-report.json e local/vm-rebuild/runs/UUID/report.json,
modo 0600, com logs seriais privados, fases e identidade da fonte. Falhas mantêm
os artefactos para diagnóstico. Em sucesso, remove chaves privadas locais, user-data
e seed ISO. O overlay ainda contém estado do guest de teste; permanece privado,
fora do Git, sem dados reais. A cache pública e o overlay não são removidos por prune.

Saída normal, SIGINT ou SIGTERM encerram apenas o processo QEMU criado pelo
controlador. Se o controlador for perdido, há limpeza explícita por UUID:

```sh
sysworkspace test --environment vm --cleanup UUID --json
sysworkspace test --environment vm --cleanup UUID --execute
```

A pré-visualização não para processos. A execução valida relatório privado da
conta, executável QEMU, UUID e instante de criação em /proc. Usa pidfd para evitar
sinalizar um PID reutilizado e grava um cancelamento que impede o próximo boot.
Recusa identidades divergentes. Nunca usa pkill, prune ou remoção global de VMs.
No lançamento, aguarda no máximo dois segundos por uma identidade completa;
sem essa prova, encerra o seu processo e falha. A limpeza de um run existente
continua a exigir correspondência estrita, sem aceitar dados incompletos.

Testes unitários usam mocks/fixtures para as fronteiras; não arrancam VMs durante
a suite normal. O [ensaio em contentor](README.md) continua disponível para a
suite e restauro sem serviços. A execução real da VM é explícita e complementar.

O cenário journald executa também test_perfil.py com clientes de energia/IPC
sintéticos, incluindo um processo do helper com PATH/HOME isolados. Prova códigos
de falha, tentativa independente de limpeza e retentativa de Apresentação; não
muda energia nem chama o DMS/compositor reais. [Contrato](../../domains/hardware/PROFILES.md).

O cenário journald consulta também inspect --live --origins --check da unidade
Journald já ativa: confirma associação do fragmento vendor ao pacote systemd e
conserva content_verified=false e o serviço ativo. Não lê o corpo da unidade nem
altera política/enablement. [Âmbito](../../domains/services/PROVENANCE.md).

## Cenário package-repositories

```sh
sysworkspace test --environment vm --scenario package-repositories --json
sysworkspace test --environment vm --scenario package-repositories --execute
```

Usa o mesmo runner, imagem fixada e três boots/dois reboots. Gera o payload real
de repos/chaves do plano packages com o grupo rede: fontes globais mais os dois
repos de rede, sem instalar pacotes. Na baseline atual são 12 ficheiros públicos.
O contrato limita o payload às fontes/mapeamentos declarados, root:root 0644,
create-or-verify, no máximo 32 ficheiros e nenhuma ação de serviço. Não executa
DNF, importação de chaves ou refresh; não contacta VPN, Tailscale ou workloads.

O primeiro boot instala os ausentes, preserva os idênticos e verifica hashes,
ownership/modo, SELinux enforcing e contextos. Repete a operação sem substituir
inodes. Uma fixture separada usa bytes públicos da fonte para provar preservação
de um alias de chave revisto, recusa de alteração do irmão e contextos, seguida
de limpeza própria; não instala os release RPMs ou cria aliases na estação.
O segundo confirma persistência, desfaz a primeira transação até à
baseline e termina abruptamente outro processo durante uma publicação sintética:
um ficheiro próprio já está aplicado; outro escritor criou um ficheiro idêntico
para o alvo ainda em writing, cujo staging próprio permanece. Novas transações
devem ficar bloqueadas. Os dois repos sintéticos estão disabled, com URL .invalid.

O terceiro boot recupera o journal version=3, remove a criação/staging próprios
e preserva a publicação independente, incluindo com force. Remove depois apenas
a fixture independente de identidade confirmada e verifica a baseline inicial.
Os subprocessos root têm as mesmas guardas de guest, UUID e identidade da VM;
o programa recusa a estação antes de construir payloads ou executar comandos.

É uma prova de ficheiros e recuperação após falha de processo/reboot. Não é power
loss, instalação RPM/scriptlets, disponibilidade/assinatura dos repos, confiança
das chaves, política de rede ou adoção nativa. [Operação e contrato](../../domains/packages/REPOSITORIES.md).

## Pré-requisitos gráficos emulados para o greeter

```sh
./sysworkspace test --environment vm --scenario graphics-probe --json
./sysworkspace test --environment vm --scenario graphics-probe --execute
```

Este passo prepara a prova real de sessão: acrescenta exclusivamente virtio-vga
2D e teclado/rato emulados ao guest, mantendo display none, sem GL, rendernode,
VFIO, fontes de input ou dispositivos físicos do anfitrião. Os outros cenários
conservam o mesmo comando sem estes dispositivos. O guest confirma identidade,
Fedora e Enforcing antes de carregar virtio_gpu e observar DRM/VT/input.
Não abre o greeter, autentica utilizadores ou altera políticas do anfitrião.
O cenário session continua pendente até instalação e recuperação da stack real.
[Decisão do bootstrap gráfico](../../docs/adr/0025-native-greeter-test-bootstrap.md).

session-packages.json e vm_session_packages.py acrescentam a preparação verificável
dos artefactos reais: 374 RPMs de avanço (373 novos e uma substituição C++), um
RPM anterior e duas chaves públicas COPR. prepare valida hash, identidade e signer
com RPM nativo numa base de confiança temporária, usando só as três chaves públicas
fixadas, sem importar confiança no anfitrião. Fetch é explícito; esse módulo
apenas prepara. O cenário específico abaixo verifica a baseline, instala offline
e recupera a biblioteca e a confiança do guest. Preparar RPMs não comprova os
consumidores, a configuração ou a autenticação da sessão.

```sh
./sysworkspace test --environment vm --scenario session-bootstrap --json
./sysworkspace test --environment vm --scenario session-bootstrap --execute
```

session-bootstrap usa dois boots e vm_session_bootstrap.py para ensaiar esses
pré-requisitos. O primeiro plano é guardado pelo DNF --store, sem mudar pacotes,
e executado por replay estrito, sem ignore/skip. O checkpoint precede qualquer
importação de chaves no guest; os snapshots completos são root:root 0600 e
verificados também dentro dele. Só o par C++ declarado pode substituir a base.
Os outros pacotes preexistentes ficam protegidos e versões inesperadas recusadas.
Os cabeçalhos virtuais gpg-pubkey são comparados no inventário separado de
fingerprints, sem omitir confiança da recuperação. O plano inclui hardlinks
privados dos RPMs de avanço verificados, porque o DNF da imagem não copiou os
inputs locais para packages/. O JSON da transação permanece produzido pelo DNF.

A recuperação remove só os novos pacotes antes de repor o RPM anterior e apaga
somente as chaves acrescentadas pelo bootstrap. Uma interrupção controlada depois
da remoção nativa mantém restoring; após reboot, nova instalação fica bloqueada
até a recuperação retomar. Não simula corte durante a transação RPM, não desfaz
todos os estados de scriptlets e exige consumidores GDM/greetd parados. O módulo
conserva checkpoints/planos privados no guest para diagnóstico. Este cenário não
instala os seis ficheiros session nem comprova frontend/autenticação. O cenário
session abaixo acrescenta os ficheiros e consumidores; a autenticação e a decisão
sobre a política PAM divergente conservam validação separada.
[Prova aprovada e limites](../../docs/VALIDATION.md#bootstrap-real-do-greeter-e-recuperação--23-10-2026).

O cenário adicional session passou. Aceita exclusivamente os seis
ficheiros e as ações atuais desse grupo. Prepara a mesma stack assinada, mantém
o GDM ativo durante a publicação e só depois troca explicitamente de consumidor.
Exige IPC Hyprland, configuração sem erros e uma superfície Quickshell com
geometria/alpha positivos e PID do utilizador greeter, além dos processos nativos.
O launcher DMS usa exec para se tornar start-hyprland; a sua ausência posterior
como processo Go não prova uma falha ([implementação 2.0.0](https://github.com/duxlabs-dev/dux-greeter/blob/v2.0.0/core/internal/launcher/logging.go)). O verificador observa compositor/UI e
consulta também o identificador journal próprio do launcher, separado da unidade
pela sessão PAM. A primeira tentativa foi recusada pela suposição de um launcher
residente; os diagnósticos encontraram Hyprland/Quickshell e llvmpipe nativos,
mantendo Enforcing e os dispositivos 2D, sem opções de renderer inventadas.
Um segundo diagnóstico encontrou a superfície nativa, mas configerrors devolveu
[""] para a string de erros vazia. A normalização aceita só entradas exatamente
vazias; não elimina espaços ou mensagens reais e recusa tipos malformados.
[Formato nativo 0.56.2](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/debug/HyprCtl.cpp).
Passaram três boots, helper restore-gdm, rollback e recuperação de uma habilitação
interrompida; o default gráfico, pré-condição própria do ensaio Cloud, foi
recuperado no fim. Não comprova aparência visual, password ou YubiKey.
[Resultados e limites](../../docs/VALIDATION.md#seis-ficheiros-de-sessão-e-greeter-nativo--24-10-2026).

```sh
./sysworkspace test --environment vm --scenario session --json
./sysworkspace test --environment vm --scenario session --execute
```

## Grupo network completo com serviços nativos

```sh
./sysworkspace test --environment vm --scenario network --json
./sysworkspace test --environment vm --scenario network --execute
```

O preview não descarrega ou executa. A execução aceita só os onze ficheiros e
ações atuais do grupo network, depois da guarda do Fedora descartável e Enforcing.
network-packages.json fixa quatro RPMs e reutiliza nove pins existentes de firewall
e Polkit; os treze são verificados antes do arranque e novamente no guest. Inclui
a [política SELinux do Cockpit](https://packages.fedoraproject.org/pkgs/cockpit/cockpit-ws-selinux/),
dependência condicional quando a base SELinux existe. Runtime e política exigem
a mesma versão; não se contorna a dependência ou desliga Enforcing. A
instalação offline protege a baseline completa e recusa upgrades. A recuperação
remove só os pacotes acrescentados e compara o inventário, sem prometer desfazer
todos os estados gerados pelos scriptlets. --fetch é explícito se faltar cache.

O ensaio publica ficheiros root:root com modos/labels, executa o dispatcher
explicitamente e o helper pelo serviço, compara sete checks derivados das fontes,
observa os listeners Cockpit no kernel, executa o netmap sem exportar os payloads,
e reutiliza os testes de tráfego IPv4/IPv6 e routing sintéticos. Não há sessão
Cockpit ou autenticação Polkit local/ativa comprovada. /run/netmap é dinâmico:
expira no reboot e os outputs do ensaio são removidos só pela lista exata revista.

Enable só define arranque futuro; não se confunde isso com start. Após reboot,
o procedimento explícito para retirar as unidades/execs novos para primeiro os
seus consumidores, enquanto ExecStop ainda existe, e depois chama rollback ou
recover. Isso é uma pré-condição do ensaio e não uma garantia de paragem automática
do gestor. A prova cobre ausência, bytes/modo anterior de resolved, idempotência,
preservação de inativos e interrupção após enable. No boot seguinte, firewalld e
resolved podem consumir ficheiros cujas ações ainda estavam pending; recover
tem de renovar a configuração carregada depois de restaurar os ficheiros.

A rede externa da VM fica restrita ao SSH de controlo. Os namespaces/veth são
descartáveis; não existem Proton/Tailscale autenticados, VPN real, garantia de
kill switch/leaks da estação, workloads ou alterações de rede no anfitrião.

## CDI NVIDIA com consumidores sintéticos

```sh
./sysworkspace test --environment vm --scenario nvidia-cdi --json
./sysworkspace test --environment vm --scenario nvidia-cdi --execute
```

O preview só apresenta o comando. A execução exige o guest descartável Fedora 44,
identidade do run e SELinux Enforcing antes de paths/comandos privilegiados. Usa
os dois ficheiros autoritativos do grupo nvidia-cdi e as ações do gestor system,
sem alterar o manifesto. Recusa unidades/destinos/estado já existentes. Cria duas
unidades sintéticas com os nomes esperados para satisfazer requires_unit; não
instala o toolkit ou copia unidades vendor. O serviço só escreve um marcador;
o path observa um ficheiro próprio, sem eventos de drivers ou workloads.

O helper instalado é executado pelo systemd com metadados PCI sintéticos montados
só de leitura no namespace do serviço, dispositivos privados e rede privada.
PCI vazio deve omitir o coletor sem falhar; uma entrada NVIDIA display sintética
deve permiti-lo. Uma condição anterior continua capaz de recusar execução e a
ordem ExecCondition é conferida. O ensaio verifica ficheiros root:root, modos e
labels, plano, idempotência, restart do path ativo e preservação dos consumidores
inativos, persistência após reboot, rollback até ausência ou bytes/modos anteriores,
e recover após interrupção do daemon-reload com consumidor ativo após novo reboot.
Apply fica bloqueado até recuperação; as unidades sintéticas são removidas.

Não prova composição com a unidade vendor, geração CDI, nvidia-ctk/nvidia-smi,
drivers, GPU física, WSL real, containers ou workloads. Estes testes de metadados
não carregam módulos, criam dispositivos NVIDIA ou aplicam a configuração à estação.

## Recuperação de ativação systemd persistente e temporária

```sh
sysworkspace test --environment vm --scenario unit-states --json
sysworkspace test --environment vm --scenario unit-states --execute
```

Três boots, sem pré-requisitos adicionais além do runtime comum. A guarda e
Enforcing precedem quaisquer operações. A única unidade sintética executa sleep
como fedora, com rede/dispositivos privados e NoNewPrivileges; não é uma aplicação
do anfitrião. O gestor existente deve desativar/restaurar tanto enablement persistente
como runtime, conservando o respetivo âmbito e o estado ativo. Links em /etc e
/run são conferidos separadamente para esta unidade conhecida.

Uma ativação nos dois âmbitos deve provocar recusa e rollback, conservando ambos,
em vez de declarar concluído um disable parcial. Interrompe depois uma ação
runtime após o comando, ainda com status=running num journal version=1. O segundo
boot exige bloqueio de apply e recover nativo para enabled-runtime/active, sem
links persistentes. O terceiro confirma que essa ativação temporária desapareceu
no novo reboot e remove a unidade conferida. O formato e os caminhos legados não
mudaram; esta prova não valida todos os grafos de aliases/dependências systemd.

## Power: módulo SELinux e tuned reais

```sh
sysworkspace test --environment vm --scenario power --json
sysworkspace test --environment vm --scenario power --execute --fetch
```

O preview mostra os 12 pré-requisitos Fedora assinados do tuned. Onze têm pins
próprios em power-packages.json; python3-gobject-base reutiliza a autoridade de
firewall-packages.json. A imagem Cloud fixada já contém checkmodule e
semodule_package. O DNF conserva a instalação offline e a proteção de todos os
pacotes anteriores; não há instalação no anfitrião ou segundo writer Ansible.

O cenário tem quatro boots. A guarda de identidade e Enforcing precede paths,
pacotes ou compilação. Exige ausência de driver/dispositivo NVIDIA e de destinos,
marcador e módulo local anteriores. Usa apenas o ficheiro/TE/ações do grupo power;
compila a fonte existente dentro do guest e inicia o tuned vendor para provar a
desativação real. Não fornece uma unidade substituta. Confere bytes/modo/labels,
checksum nativo do módulo a prioridade 300, serviço disabled/inactive e idempotência.

Após reboot, o rollback deve retirar módulo/marcador/ficheiro e reativar o tuned.
Uma política anterior sintética, derivada do mesmo TE com apenas getattr e versão
0.9, exige extração/restauro nativos pelo gestor, checksum anterior reposto e
marcador de propriedade ausente. Não é outra configuração desejada do anfitrião.
Interrompe depois uma transação após instalar o módulo, quando a ação ainda está
running e disable do tuned permanece pending. O terceiro boot recupera esse caso
e interrompe outra transação depois de todas as ações, antes da conclusão. No
quarto, recover deve retirar o módulo e reativar o tuned mesmo após boot disabled.
Novos apply devem ficar bloqueados até cada recover.

No fim, para o tuned e repõe o inventário RPM do cenário, retirando somente os
pré-requisitos acrescentados. Isto não equivale a reposição integral dos efeitos
dos scriptlets/configurações/contas geradas dentro da VM. A política da estação,
NVIDIA, initramfs, suspensão e energia do hardware real não são alterados ou
provados. O ensaio cobre enablement persistente; outros estados systemd exigem
revisão própria. [Fontes e limites](../../domains/hardware/README.md).

## Docker JSON com parser público, sem daemon

```sh
sysworkspace test --environment vm --scenario docker-daemon --json
sysworkspace test --environment vm --scenario docker-daemon --execute --fetch
```

O preview mostra o RPM, chave, fingerprint e membro fixados em docker-parser.json,
sem abrir artefactos. --fetch obtém os dois inputs públicos da Docker e o Bubblewrap
Fedora já fixado para outros cenários; não há nova versão dessa dependência.
O controlador verifica tamanho/hash de RPM/chave, assinatura com o fingerprint
publicado pela [Docker](https://docs.docker.com/engine/install/fedora/) numa base
RPM temporária e os metadados assinados dos membros /usr/bin/dockerd e
/usr/bin/docker-proxy. O parser exige esse segundo executável para resolver
userland-proxy-path, mesmo em --validate; não se altera o JSON para o dispensar.
Não importa chaves ou instala RPMs no anfitrião.

rpm2cpio/cpio nativos escrevem somente esses membros para ficheiros privados;
não extraem paths, executam scriptlets ou percorrem configurações. prlimit limita
o tamanho de output e os processos têm timeout/cleanup. Os bytes têm de coincidir
com o hash/tamanho de cada membro no cabeçalho e na receita antes da publicação.
A cópia local fica 0600 e não é executada; o runner faz outro snapshot por run.
Esta receita fixa uma ferramenta do ensaio, sem declarar outra versão desejada
do runtime Docker da workstation.

No guest, UUID/identidade e Enforcing precedem paths, artefactos ou operações.
Recusa parser/config/estado anteriores e qualquer unidade/socket/storage Docker.
Instala apenas o Bubblewrap assinado, com o bundle offline/journal existente;
os dois executáveis são cópias root:root de hash conferido nos caminhos vendor,
com labels repostos e fsync antes da validação para conservar diagnóstico de
falhas. Não instala o RPM Docker ou as suas unidades. Executa somente o parser
na sandbox de verify_docker_config existente, sem acesso à rede, sockets ou dados.

O primeiro boot exige rejeição de candidatos inválidos, plano/preflight reais,
criação do único JSON declarado, root:root 0644, labels e idempotência. O segundo
confirma persistência e rollback até ausência; ensaia depois backup privado e
reposição de bytes/modo de um JSON sintético anterior. Outra edição independente
deve sobreviver ao rollback. Interrompe por fim uma publicação sobre o JSON
anterior antes das ações. No terceiro boot, apply fica bloqueado até recover
repor os bytes/modo anteriores. Só as fixtures e os executáveis conferidos são removidos,
e o inventário RPM inicial é reposto.

O grupo não declara ações de serviço; o watch global de daemon-reload não se
aplica ao JSON. Nenhum daemon Docker, API, rede Docker, NVIDIA ou workload é
exercitado. A prova não valida flags efetivas, runtime GPU, dados, compatibilidade
de containers ou instalação completa do Docker. [Fonte e recuperação](../../domains/containers/DOCKER-CONFIG.md).

## Regra USB libvirt sem dispositivos

```sh
sysworkspace test --environment vm --scenario libvirt-usb-access --json
sysworkspace test --environment vm --scenario libvirt-usb-access --execute
```

O cenário tem três boots e aceita apenas o ficheiro/owner/modo do grupo opt-in
existente. A guarda do guest, UUID e Enforcing precede consultas NSS, paths ou
operações. Recusa um destino, grupo libvirt ou GID sintético já existentes.
Antes de publicar, exige que o parser recuse a regra sem o grupo NSS; cria depois
somente esse grupo vazio e temporário dentro da VM. O GID de teste não é política
de deployment ou identidade a reproduzir na estação.

O gestor system existente executa plano, preflight e publicação; o parser nativo
udevadm verify resolve nomes antecipadamente. Confere bytes, root:root 0644 e
matchpathcon, com apply idempotente sem outro journal. O watch global de reload
não corresponde a /etc/udev, pelo que não há ações de serviço. Não executa
udevadm control/trigger/test, libvirtd, virsh, mounts ou acesso USB/guests.

Após reboot, desfaz a criação e confirma ausência. Outro apply seguido de edição
independente deve conservar essa edição no rollback; só o fixture conferido é
removido. Uma nova publicação termina antes das ações. No terceiro boot, um apply
fica bloqueado até recover repor ausência; remove-se o grupo sintético de
identidade confirmada e exigem-se os hashes iniciais das tabelas ativas de contas,
sem exportar conteúdos. Falhas conservam o overlay privado.

Prova a gestão privilegiada do ficheiro, NSS/parser, labels e recuperação após
falha de processo/reboot. Não prova eventos/hotplug, ordem efetiva uaccess,
permissões/ACL/contextos de dispositivos físicos, passthrough ou dados dos guests.
Não instala libvirt ou toca na regra/grupos da estação.
[Fonte e limites](../../domains/containers/LIBVIRT-USB.md).

## Serviço Ollama com bundle público e conta descartável

```sh
sysworkspace test --environment vm --scenario ollama-service --candidate /caminho/ollama.tar.zst --json
sysworkspace test --environment vm --scenario ollama-service --candidate /caminho/ollama.tar.zst --execute
```

O preview não abre o candidato. Executar exige o arquivo público explicitamente
indicado e fixado na receita existente do domínio services; não o descarrega.
O controlador faz snapshot privado e transfere-o separadamente do índice Git.
Só este cenário expande o overlay descartável para 20 GiB; a imagem original
fica read-only. O guest recusa falta de espaço antes de extrair. Reutiliza apenas
o Bubblewrap da receita de pré-requisitos firewall, com os mesmos bytes/assinatura,
sem uma segunda versão ou instalação no anfitrião.

No primeiro boot, a guarda confirma UUID, marcador root, Fedora e identidade antes
de ler contas ou publicar ficheiros. Recusa conta/grupo/UID existentes e destinos
já ocupados; não adota instalações. Confere arquivo, listagem limitada e membros
públicos através do verificador já usado no contentor. Publica o bundle em
/usr/local/bin/ollama e /usr/local/lib/ollama, root:root, repõe/verifica labels
SELinux e compara todos os regulares/links. Cria uma conta ollama bloqueada, UID
sintético e HOME novo, sem grupos GPU ou inscrição de credenciais.

A preparação da biblioteca fica junto do seu destino; o executável passa por
um snapshot com hash num staging criado junto de bin. Cada rename fica no
filesystem/subvolume do respetivo destino. O primeiro ensaio recusou a tentativa
de mover /var para /usr/local entre subvolumes Fedora; o teste temporário em dois
filesystems cobre a publicação corrigida, sem fallback de rename para cópia cega.

O grupo ollama-service continua exclusivamente no motor system: um ficheiro e
daemon-reload, sem enable/start/restart declarados. O teste exige parser nativo,
idempotência e unidade disabled. Só então usa um drop-in runtime /run criado pelo
fixture, com PrivateNetwork, PrivateDevices, NoNewPrivileges, HOME/modelos novos,
cloud/prune desativados e output descartado. Inicia manualmente o serviço; entra
apenas no namespace de rede do seu MainPID/UID/executável conferidos e exige
somente lo antes dos três GET de versão/tags/ps. Não consulta APIs do anfitrião
nem faz inferência, pulls ou leitura de modelos/identidades reais.

A unidade mantém Type=simple: MainPID/start não garantem que credenciais e exec
já estejam prontos. O fixture aguarda no máximo cinco segundos e exige os quatro
UIDs/GIDs real/efetivo/saved/fs de /proc/PID/status e o inode do executável previsto.
O dono do diretório /proc/PID não é usado como prova de credenciais. Contratos:
[systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
e [campos proc do kernel](https://docs.kernel.org/filesystems/proc.html).

Ainda no primeiro boot, aplica separadamente o grupo ollama de afinação, mantendo
o daemon privado ativo. As quatro preferências esperadas são derivadas da fonte
declarada do drop-in; não há uma segunda cópia dos valores no fixture. O motor
existente faz daemon-reload e o seu restart observado usa systemctl try-restart.
O ensaio exige outra InvocationID, as quatro preferências carregadas e API vazia
disponível antes/depois. Repete o apply combinado sem novo journal ou restart.

O segundo boot confirma bundle/unidade/drop-in persistentes. Faz rollback da
afinação com o consumidor privado ativo e exige outro restart com remoção das
quatro preferências. Um controlo adicional aplica/desfaz a afinação com a unidade
inativa e exige que try-restart a mantenha inativa. Só depois faz rollback da
unidade base e interrompe outra publicação depois do ficheiro, antes das ações.
O terceiro boot exige bloqueio de novo apply, recupera essa unidade e volta a
instalá-la. Interrompe então a publicação do drop-in antes das suas ações.

No quarto boot, outro apply continua bloqueado. O fixture inicia o consumidor
privado com a afinação pendente e exige que recover remova o drop-in e reinicie
efetivamente o serviço: outra InvocationID, preferências retiradas e API vazia.
Desfaz a unidade base, remove apenas a identidade e os paths sintéticos conferidos
e repõe o inventário RPM anterior. Compara hashes das tabelas ativas de contas;
não exporta o seu conteúdo, o HOME gerado ou output do daemon.

O setup/remoção do runtime e conta são uma receita fechada do guest, não um novo
instalador de produção. Falhas conservam o overlay privado para diagnóstico.
O cenário não prova upgrade entre releases, durabilidade do par binário/bibliotecas
perante power loss, recuperação de modelos, efeitos da afinação na GPU/inferência,
ambiente dos drop-ins AI Local ou intenção de ativação na estação. As preferências
carregadas e a API sem modelos não provam efeitos em inferência ou desempenho.
Não altera permissões, arranque ou
serviços do anfitrião. [Fonte e fronteiras](../../domains/services/OLLAMA.md).

## Input Zram sem ativação na estação

```sh
python3 automation/testing/fedora_vm.py --scenario zram
python3 automation/testing/fedora_vm.py --scenario zram --run
```

O primeiro comando só apresenta plano; --run usa o isolamento/guardas/limpeza
existentes do runner. Os dois RPMs Fedora fixados em zram-packages.json têm hash,
identidade e assinatura verificados. --fetch descarrega apenas artefactos públicos
para a cache privada quando faltarem. Instalação offline ocorre só no convidado,
com proteção dos RPMs da baseline. Nenhum pacote, rede ou swap do anfitrião muda.

Cinco boots verificam o input de 57 bytes, aplicação idempotente sem alteração do
swap ativo, consumo nativo de ram / 2 e zstd após reboot, rollback para input
sintético ram / 4, consumo desse anterior após novo reboot, interrupção após
escrita do input e recuperação pelo journal. O último boot confirma ausência
inicial do input e baseline de pacotes/runtime do cenário, após o bootstrap
partilhado. Os dois RPMs já existentes são verificados; essa execução não prova
uma transação de reinstalação quando não faltam pacotes. A execução exige Fedora 44
SELinux enforcing e marcador de VM próprio antes de ler sysfs ou tocar em ficheiros.
A prova não certifica hardware físico, pressão de memória, hibernação ou writeback.

## Geração de SSH local e inputs privados sintéticos

```sh
sysworkspace test --environment vm --scenario ssh-generator --json
sysworkspace test --environment vm --scenario ssh-generator --execute
```

Um boot descartável Fedora 44, com as guardas DMI/marcador/SELinux existentes,
observa o socket AF_UNIX e o alias criados pelo boot normal. Instala Bubblewrap
com o pin/signatura Fedora já usados no ensaio firewall, e repõe a baseline de
pacotes do cenário no fim. Não há segunda fonte desse RPM. Compara apenas os
dois ficheiros públicos selecionados com os digests dos cabeçalhos RPM; não
certifica assinaturas históricas. O gerador nativo corre depois quatro vezes
em Bubblewrap dentro da VM, com cmdline e diretório de credenciais sintéticos.
Exercita auto ligado/desligado e pedidos adicionais, sem ativar as unidades
geradas no fixture. Não lê credenciais reais, HOME, chaves, ambientes privados
ou configuração do anfitrião. Não altera BLS, bootargs, PAM, políticas carregadas
ou listeners. Temporários são removidos mesmo em falha; o runner preserva o
relatório/overlay privado em falha e remove as credenciais temporárias em sucesso.
A prova cobre geração e o boot do convidado, não autenticação, exposição efetiva
da estação ou a totalidade dos seus inputs. [Contrato SSH local](../../domains/security/SSH-LOCAL.md).

O cenário inclui agora uma ligação ao socket AF_UNIX do boot normal do guest,
depois das guardas Fedora/DMI/marcador/SELinux. O destino é literal e root-owned;
não existe opção de apontar para um socket do anfitrião. Lê até 255 bytes da
identificação pública, sem enviar dados/credenciais, e confirma uma única nova
instância, alias e fragmento vendor. Fecha a ligação e espera pelo fim da
instância própria; só o seu eventual failed state pode ser limpo. Os quatro
sockets fixture não são ativados. Isto prova ativação antes de autenticação na
VM, mantendo authentication_proven=false e sem certificar a política do host.

## Bootstrap opcional do repositório ChatGPT

```sh
sysworkspace test --environment vm --scenario chatgpt-repository --json
sysworkspace test --environment vm --scenario chatgpt-repository --execute
```

Reutiliza vm_repositories.py com variante fechada chatgpt, três boots e os mesmos
journals schema=3. O payload contém apenas o .repo e a chave pública declarados
no domínio development. O teste cobre cópia/owner/mode/SELinux/idempotência,
rollback, alias público sintético e recuperação da interrupção genérica de
bootstrap, incluindo preservação de um ficheiro independente idêntico.
Não instala a aplicação, importa confiança, executa DNF ou valida downloads,
contas, perfis ou scriptlets. O seletor é propagado às fases root e registado no
estado; troca de variante entre boots é recusada. Não altera os paths de journaling
ou as guardas de identidade. O cenário base package-repositories mantém a sua
seleção e contrato de fontes legadas. O teste desta variante não cobre todos os
grupos que --grupo acrescenta ao plano CLI normal.

## Ensaio de reinstalação limpa (percurso completo)

```sh
python3 automation/testing/reinstall_trial.py --fetch          # nova VM, fica ligada
python3 automation/testing/reinstall_trial.py --resume --graphics   # mesmo disco, VGA 2D + VNC local
```

Ao contrário dos cenários acima, a VM tem rede aberta (DNF, Flathub) e fica ligada
para seguir [RESTORE](../../docs/RESTORE.md) passo a passo por SSH, como numa
máquina nova. Imagem fixada e verificada; overlay de 80 GiB, 6 GiB RAM, 4 vCPU em
`local/vm-rebuild/runs/<id>`. O anfitrião não muda. O repositório entra por
`git bundle` de `origin/main`; o `gh auth login` e a YubiKey não são ensaiados.

Resultado de 2026-12-04 (Fedora 44 Cloud, `main` c14da12 + correções desta revisão):
fase 0, pacotes `--todos` (2274, ~30 min), Flatpak (15), tooling (VS Code, uv),
HOME completo (202 alvos), sistema por omissão + performance, network-link-priority,
clock-recovery e remote-access-power. Após reboot com gráficos: `running`, 0 unidades
falhadas, greeter DMS, login PAM real pelo IPC do greetd até à sessão Hyprland/DMS
sem erros de configuração, chrony sincronizado. `plan --layer home` = 0 alterações
depois do login; `drift --todos`: 616 ok, 0 deriva, 9 desconhecidos (leitura root,
firewalld, NVIDIA sem GPU) e 9 excluídos (Coucou opt-in).

Fora da prova: instalador Workstation e LUKS, autenticação GitHub e YubiKey,
hardware PX13/NVIDIA/periféricos, Ollama, dados pessoais e backups externos.
