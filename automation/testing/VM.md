# Ensaio numa VM Fedora descartável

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
no guest descartável**; root e passwords SSH estão desativados. O cliente usa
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
bloqueiam a remoção. O ensaio não abre sessões nem tenta um login completo.
Repete após reboot; após recuperar seleção/ficheiros,
remove apenas os pacotes acrescentados e confirma a mesma lista RPM inicial.
Os artefactos staged são removidos no fim. Uma falha deixa o overlay/checkpoint
privados para diagnóstico; não é uma prova de corte durante uma transação RPM.
SSH de fixture/NOPASSWD não provam login com password ou YubiKey.
Não se alteram autenticação ou pacotes no anfitrião. A interrupção é de
processo; o cenário não força um corte de energia nem testa recuperação offline.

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
   idempotência. Aplica e recupera apenas o launcher HOME, verificando os seus
   metadados e conservando o prefixo após rollback. Não instala o RPM real, não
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

Não instala/autentica Proton ou Tailscale, não valida nftables, DNS, IPv6, túneis,
kill switch real ou acessibilidade ponta a ponta. É uma prova do helper e do
policy routing IPv4 do kernel, com [contrato e recuperação](../../domains/networking/ROUTING.md).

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
