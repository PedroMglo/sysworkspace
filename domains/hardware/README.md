# Hardware e armazenamento

No ProArt PX13, o grupo `px13-shmem` permite páginas de 8 KiB para memória
partilhada. A primeira entrega de 330 MB lidos do Micron passou de cerca de 112
para 101 ms com um buffer novo. [Medições, aplicação e rollback](../../docs/reports/2026-12-04-px13-shmem.md).

[Dock UGREEN em 25-10](../../docs/reviews/2026-10-25-dock-session-vpn.md):
enumeração USB, desconexão/reconexão e crash gráfico observados separadamente.
Intermitência ainda aberta; não fazer reset ou retirar armazenamento em uso.

[Memória comprimida e swap zram](ZRAM.md): generator e template nativos,
fonte Git pública opt-in, aplicação transacional sem ativação, inputs externos,
consulta de argumentos e limites de recuperação da memória.

[Pacotes NVIDIA/CUDA](PACKAGES.md): driver opt-in, módulos por kernel, SDK,
integração de containers e recuperação manual, sem reinstalar a captura.

[Perfis da sessão](PROFILES.md): helper/unidade user, pedidos ao daemon de sistema,
preferências DMS que excluem a troca automática e limites da recuperação runtime.
`inspect perfil` e `paths perfil` localizam os recursos com os respetivos gestores.
Em 23-10, o helper nativo coincidiu com o commit local 1825ba7 de
fix/dms-estabilidade, em vez da fonte inicial desta worktree. A fonte global foi
depois conciliada com a revisão já existente d47b66f; o drift selecionado ficou
sem diferenças, sem instalação ou ação de energia. [Diferença e limites](PROFILES.md#comparação-do-helper-entre-branches--23-10-2026).

Grupos de pacotes hardware-ASUS/NVIDIA são explícitos. Fontes de energia, udev,
sysctl e overrides vivem no manifesto system e em `files/` e `selinux/`; variantes HOME em
`profiles/` deste domínio. `inspect hardware` identifica recursos e [HARDWARE](../../docs/HARDWARE.md)
explica consumidores, diagnóstico e recuperação específicos.

OpenLogi usa fragments/openlogi/config.toml e o fragmento portable correspondente.
O gestor HOME reconcilia apenas as preferências selecionadas; schema_version só
inicializa um ficheiro ausente. Identidades, capacidades, seleção e o restante
estado ficam na aplicação. Não iniciar o agente para testar este mapeamento.
A aplicação gere a unidade user e ativação; o HOME conserva só preferências e o
drop-in da sessão. [Contrato e primeira ativação](OPENLOGI.md). [Contrato TOML, plano e recuperação](../../docs/adr/0016-partial-toml-preferences.md).

A auditoria observa drivers via sysfs sem nvidia-smi nem acordar intencionalmente
a GPU, estado energético, blocos/montagens sem UUID/serial e nomes de regras udev.
Não lê imagens, volumes, partições ou dados. Boot/Secure Boot, módulos e suspensão
não são considerados reproduzíveis apenas porque os respetivos pacotes existem.
As blacklists GPU observadas em boot e a relação com a política do pacote NVIDIA
estão no [contrato de boot](../system/BOOT.md#política-nvidia-observada-nesta-estação).

Alterar fontes/grupos após rever o hardware e validar com os testes isolados.
Não aplicar um perfil a outro computador sem escolher `portable` e rever caminhos.
Planos preservam destinos, ownership e SELinux; recuperação via gestor e
[procedimentos específicos](../../docs/HARDWARE.md). Não mudar boot/drivers nesta entrega.

## Parâmetros efetivos do kernel

```sh
sysworkspace list checks --json
sysworkspace inspect check:sysctl:vm.swappiness --json
sysworkspace drift --system-group performance --component check:sysctl:vm.swappiness --json
sysworkspace drift --system-group performance --component check:sysctl:vm.vfs_cache_pressure --json
```

Os verificadores derivam os escalares inteiros das fontes sysctl.d declaradas no
manifesto system. Cada parâmetro tem uma única atribuição desejada:
vm.swappiness em 99-swappiness.conf e vm.vfs_cache_pressure em
99-sys-config-performance.conf. O catálogo conserva a origem/linha de cada chave.
Repetições, mesmo com o mesmo valor, valores contraditórios ou grupos concorrentes
falham antes de consultar o kernel. Não há segunda lista de
valores esperados. Os ficheiros continuam sob o gestor system e comparação normal
de conteúdo/modo/owner; os verificadores não escrevem nem aplicam parâmetros.

A leitura abre só a chave declarada em /proc/sys, sem invocar sysctl ou carregar
módulos. Symlinks, FIFO, respostas não escalares, falta de permissões e limites
produzem unknown. Uma diferença é effective-kernel-parameter e conta em
runtime_differences; não prova drift persistente, causa do override ou persistência
após reboot. A seleção performance continua opt-in. Não resolve a precedência de
todos os ficheiros externos nem aplica reconciliação automática.

O adaptador suporta deliberadamente apenas chaves pontuadas e inteiros escalares.
Globs, exclusões, prefixos opcionais, barras e valores múltiplos exigem extensão
explícita e testes, conforme a [sintaxe sysctl.d do systemd](https://www.freedesktop.org/software/systemd/man/262/sysctl.d.html).
Para alterar, editar a fonte mostrada em inspect/paths e rever o plano do grupo;
restaurar pelo journal do gestor e validar novamente o runtime. A prova automática
de valores após reboot continua distinta da recuperação dos ficheiros.

O gestor privilegiado guarda agora os escalares próprios antes da instalação e
repõe-os no rollback/recover, além dos ficheiros. Um simples restart não recupera
um parâmetro que deixou de ter atribuição persistente. Conflitos posteriores ficam
preservados e exigem revisão; o histórico antigo sem snapshot não permite deduzir
o valor anterior. [Contrato](../../docs/adr/0005-sysctl-runtime-recovery.md).
`sysworkspace test --environment vm --scenario performance --json` pré-visualiza
o cenário isolado que prova aplicação, reboots e recuperação dos dois escalares.
No guest, uma alteração isolada de swappiness confirma também que a segunda fonte
não a sobrepõe, seguida de rollback dos ficheiros e do runtime anterior.
`--execute`, sem --json, executa exclusivamente no guest descartável, com guardas
de identidade. A prova não autoriza aplicar performance à estação ativa.

## Flag S0ix NVIDIA: fonte e parâmetro carregado

```sh
sysworkspace inspect check:nvidia-s0ix --json
sysworkspace paths check:nvidia-s0ix --json
sysworkspace drift --system-group power --component check:nvidia-s0ix --check --json
sysworkspace drift --system-group power --component system:/etc/modprobe.d/nvidia-s0ix.conf --json
```

A fonte autoritativa continua files/etc/modprobe.d/nvidia-s0ix.conf, mapeada para
/etc/modprobe.d/nvidia-s0ix.conf pelo gestor system. O catálogo deriva o valor
0/1 e a linha de evidência dessa fonte; não há outro valor desejado em metadados.
Apenas a linha literal options nvidia NVreg_EnableS0ixPowerManagement=0/1 e
comentários completos são suportados. Novas opções/sintaxe exigem revisão do
adaptador. Uma atribuição potencial do mesmo parâmetro noutro modprobe.d declarado
é recusada antes da observação; não se resolve a precedência de ficheiros externos.

O verificador [nvidia_power.py](../../scripts/workstation_core/nvidia_power.py)
lê somente /proc/driver/nvidia/params, com limite de 64 KiB, pais sem symlinks,
open no-follow/non-block e ficheiro regular. Retém apenas a linha
EnableS0ixPowerManagement; outros parâmetros, incluindo paths privados/não ASCII,
não são decodificados ou publicados. Falta de acesso, módulo não carregado,
duplicação, valor fora de 0/1, tipo ou formato desconhecido ficam unknown,
sem presumir ausência de GPU, valor default ou necessidade de carregar o módulo.
Não há nvidia-smi/NVML, modprobe, consultas ao dispositivo, sudo ou escrita.

Uma divergência tem âmbito effective-driver-parameter e conta só em
runtime_differences; a comparação do ficheiro continua a cargo de system.
Selecionar a fonte no drift inclui automaticamente o verificador ligado por
validated-by. Selecionar apenas o check não consulta outros ficheiros/serviços.
A seleção do grupo continua obrigatória; não há reconciliação, polling ou
requisito novo de instalação/ativação do driver.

O [manual NVIDIA 615.78.08](https://download.nvidia.com/XFree86/Linux-x86_64/615.78.08/README/powermanagement.html)
condiciona o comportamento S0ix ao suporte da plataforma/GPU e à suspensão s2idle.
A [interface de parâmetros documentada](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/24.9/custom-driver-params.html)
é lida diretamente, sem introduzir GPU Operator ou Kubernetes. Igualdade do
parâmetro não prova capacidades, consumo, preservação de VRAM, suspend/resume,
origem do valor, initramfs ou persistência após reboot.

Na consulta de 22-10-2026, o driver instalado/carregado reportou 615.78.08,
EnableS0ixPowerManagement=1 e mem_sleep=[s2idle]. O drift isolado do check teve
um ok; fonte+check tiveram dois ok, sem diferenças/unknown. O diagnóstico GPU
existente encontrou a NVIDIA suspensa, control=auto, com o mesmo active_ms antes
e depois do primeiro ensaio. Isto descreve as leituras, sem exercício de suspensão
ou inferência sobre workloads. Não se alteraram driver, boot ou energia.

Para modificar, rever o plano completo do grupo power, que também tem outras
fontes/ações, e a política nativa de carregamento/initramfs. A aplicação/rollback
existentes recuperam ficheiros; não recarregam o módulo nem refazem initramfs ou
desfazem automaticamente o parâmetro já carregado. Essas operações críticas têm
revisão própria. Os testes usam diretórios temporários, mocks e injeção de falhas;
não ensaiam suspend/resume ou mudanças de driver na estação.

O [cenário VM power](../../automation/testing/VM.md#power-módulo-selinux-e-tuned-reais)
comprova adicionalmente a publicação/recuperação do ficheiro, compilação,
instalação e reposição do módulo SELinux nativo e desativação/reativação de tuned,
com Enforcing, quatro boots e duas interrupções. A renovação
cb82f2d0838b42a88b0b53e6ca8bfc57 usa a árvore
69ed66cb272327692e5a87ac542e50f0eb94bd9f. Repõe o inventário dos RPMs
adicionados ao guest; não promete desfazer todos os estados gerados por scriptlets.
Não há GPU, carregamento de driver ou ensaio de suspensão nessa prova.

## CDI e áudio Bluetooth

A [vista de áudio da sessão](../desktop/AUDIO.md) separa pacotes/unidades vendor,
preferências da aplicação e autenticação privada do backport abaixo.

`inspect nvidia-cdi` mostra o grupo opt-in, helper PCI e expectativas do doctor.
O grupo não muda drivers nem é selecionado por omissão. `inspect bluetooth-audio`
localiza a receita manual em `recipes/pipewire-hfp/`, hashes e recuperação. O plugin
é instalado num slot próprio da conta; os codecs do vendor não são substituídos.

Para CDI, editar as duas fontes encontradas por `paths nvidia-cdi`,
rever `plan --layer system --system-group nvidia-cdi` e os consumidores antes de
aplicar. O gestor publica nos caminhos Linux e usa try-restart apenas nos serviços
ativos. Backups/rollback/recover conservam os caminhos legados de system.
O [ensaio CDI em VM](../../automation/testing/VM.md#cdi-nvidia-com-consumidores-sintéticos)
passou três boots com PCI/consumidores sintéticos: condição anterior preservada,
GPU ausente omite execução, entrada display sintética permite-a, restart ativo,
preservação de inativos, ficheiros/labels, idempotência, rollback e recover.
Não prova a composição vendor, geração CDI, WSL, dispositivos ou workloads reais.

## Regras udev

O grupo opt-in peripheral-rules pertence ao gestor system. As três fontes em
files/etc/udev/rules.d/ cobrem acesso OpenLogi/uinput, leitura de energia powercap
e uma porta PCIe USB4 específica da máquina original. Os bytes desejados continuam
apenas nas fontes mapeadas por system.json; não se copiaram regras ou dispositivos
adicionais da máquina.

A [política USB para libvirt](../containers/LIBVIRT-USB.md) pertence ao domínio
containers e tem grupo opt-in independente. Não integra peripheral-rules, a
montagem do SSD ou a gestão de guests; a ordem uaccess continua explicitamente revista.

```sh
sysworkspace paths --domain hardware
sysworkspace inspect system-group:peripheral-rules --json
sysworkspace plan --layer system --system-group peripheral-rules
sysworkspace test --environment vm --scenario peripheral-rules --json
```

O plano e o preflight usam a mesma validação
[udevadm verify](https://www.freedesktop.org/software/systemd/man/262/udevadm.html),
com ficheiros explícitos, nomes resolvidos cedo e timeout de 20 s por input.
O parser verifica sintaxe, semântica e estilo; não executa PROGRAM/IMPORT/RUN,
nem escreve atributos ou pede eventos. A resolução de nomes pode consultar NSS;
não comprova permissões futuras nem a existência/match de dispositivos físicos.
Os erros não publicam as linhas/conteúdos dos inputs. O dry-run do payload não
executa essa verificação e identifica preflight_performed=false.

Editar a fonte e rever o plano antes de qualquer aplicação autorizada.
As regras podem ser consumidas pelo daemon/eventos futuros; a ausência de um
pedido explícito de reload/trigger não garante ausência de efeitos após instalação.
Não mudar estas políticas para testar na sessão ativa.

O cenário VM confirma as três regras, modos/owner e labels SELinux, idempotência,
persistência após reboot e rollback dos ficheiros. Outra transação é interrompida
após a primeira escrita; recover depois de reboot repõe só o que foi escrito e
preserva um ficheiro independente criado num alvo ainda pendente. O fixture
independente só é removido depois de confirmar o seu conteúdo e a identidade do guest.
Acrescentar --execute ao comando de teste apenas para esse guest descartável.

O rollback/recover conserva os journals e locks existentes. Repor ficheiros não
desfaz ACLs, nós /dev ou atributos sysfs alterados por eventos já processados.
Não há snapshot/rollback genérico desses efeitos: hardware real exige diagnóstico
e procedimento específico, sem desencadear eventos em massa.

A integração NVIDIA com containers tem um [contrato global separado](../containers/HOST.md).
O runtime observado em daemon.json não atribui o seu escritor histórico; rever
composição e consumidores antes de gerir esse ficheiro. Workloads e dispositivos
atribuídos pelos projetos conservam a gestão externa.


## Configuração local Solaar

A política solaar em applications.json preserva o namespace restante na aplicação
ou utilizador. O [código upstream](https://raw.githubusercontent.com/pwr-Solaar/Solaar/master/lib/solaar/configuration.py)
resolve config.yaml/config.json em XDG_CONFIG_HOME/solaar, guarda identificadores,
capacidades e preferências, e pode atualizá-los. Não se leram esses ficheiros,
emparelharam dispositivos ou acionaram regras/eventos. A política convencional
não prova a raiz efetiva ou o criador atual dos ficheiros.

O pacote, solaar-safe, regras udev e inputs OpenLogi declarados conservam os seus
gestores. inspect observed-config:solaar e paths mostram a decisão de preservação,
sem acrescentar alvos HOME ou adotar identidades. Instalação limpa pode repor os
inputs suportados; preferências/identidades dos periféricos exigem revisão e
recuperação local privada adequadas ao hardware. Não restaurar identificadores
de outra máquina indiscriminadamente. Remover a política reabre a revisão,
sem remover ou mudar configuração nativa.

## Preferências ROG da conta

app:hardware-asus mantém os dois pacotes opt-in existentes, agora com domínio
hardware explícito, e preserva o namespace rog na aplicação/utilizador.
inspect observed-config:rog e paths hardware-asus relacionam a decisão com
as fontes existentes, sem novos requisitos, targets ou leitura da conta.

O [GUI upstream 6.5.0](https://raw.githubusercontent.com/OpenGamingCollective/asusctl/6.5.0/rog-control-center/src/config.rs)
define rog/rog-control-center.cfg, cria o diretório e guarda opções de autostart
e comandos para AC/bateria. Também dispõe de escrita/remoção do input autostart.
Não executar o cliente ou comandos de preferências para inventário. A consulta
RPM identificou asusctl/asusctl-rog-gui 6.5.0-1.fc44 e o URL desse upstream;
não comparou os bytes instalados ou confirmou escolhas nativas.

Preferências do GUI, outputs autostart e estado do daemon/dispositivo são âmbitos
distintos. Não copiar a configuração para outra máquina, mudar fans/energia/BIOS,
iniciar serviços ou usar a presença do namespace como intenção de ativação.
Mudanças futuras exigem consumidores/capacidades reais, backup privado, plano
e validação/recuperação no hardware apropriado. Os journals HOME/system não
revertem genericamente efeitos no firmware ou dispositivos. Esta preservação
não captura preferências ou acrescenta um writer Ansible; retirar a política
reabre a revisão sem eliminar ficheiros ou mudar os pacotes.
