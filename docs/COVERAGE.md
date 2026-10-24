# Cobertura e evolução

A organização física das fontes declaradas está concluída; a adoção declarativa
integral do Fedora ainda não. `./sysworkspace coverage --live --json` distingue
fontes, observação, origem conhecida e responsabilidade pendente. O resultado
refere-se apenas aos recursos declarados/auditados, nunca ao sistema todo.
O [contrato integral](DELIVERY.md) conserva os doze critérios de aceitação.

A baseline atual de 24-10 tem uma revisão bruta, Coucou, excluída pelo utilizador,
e nenhuma outra nesta triagem. A [intenção de arranque Ollama](reviews/2026-10-24-ollama-startup.md)
é explícita e opt-in; não comprova todos os efeitos/configuração da estação.
As sete decisões observation_preservations conservam quatro nomes
cloud/Beszel e três unidades apenas observados, por escolha do utilizador.
[Âmbito e limites](../domains/services/LOCAL-OBSERVED.md).
scope_exclusions distingue os sete recursos AI Local/Symbiont
ignorados por decisão atual, incluindo duas entradas da fila original. As quinze
preservações manuais e o novo contrato de input Zram mantêm limites próprios:
[SourcePath continua não reportado](reviews/2026-10-24-zram-declared-input-contract.md),
sem output gerido ou origem/efeito nativos inferidos. As contagens seguintes
registam etapas históricas, não substituem a baseline atual.

O [alias SSH](reviews/2026-10-24-ssh-socket-activation.md) tem contratos de
fragmento/ativação revistos e ensaio de ligação sem autenticação na VM. O socket
tem depois [preservação dos inputs nativos/privados](../domains/security/SSH-LOCAL.md#preservação-dos-inputs-nativos)
explícita, sem captura, adoção ou prova da política efetiva da estação.

Na consulta anterior à adoção explícita, [Zram](../domains/hardware/ZRAM.md)
reunia duas referências de unidades e onze localizações externas, sem deployment
nessa etapa. A leitura nativa encontrou input vendor e administrativo; só o vendor
foi comparado ao cabeçalho RPM. boot seleciona ocorrências públicas systemd.zram,
mantendo valores desconhecidos
omitidos e precedência/política efetiva por verificar. A fila conserva 40 registos
reportados/39 para triagem nessa etapa; localizar candidatos não encerra a revisão
de intenção. A atualização dos dois Python deixou 38 registos/37 para triagem;
a preservação manual explícita de DBeaver/Docker Sandbox deixou 36/35.
As duas decisões de [executáveis manuais](../domains/development/NATIVE-TOOLS.md)
deixaram 34/33, sem provider ou instalação global desejada novos. A autoridade
administrativa da [unidade SSD](../domains/storage/OPTIONAL-SSD.md#autoridade-manual-consultável--24-10-2026)
fica explícita por relação própria, deixando 33/32. Os templates conservam-se
candidatos, sem enablement ou montagens declarados por observação.
A [instância UWSM](../domains/desktop/UWSM.md) tem agora associação ao RPM do
template, datada por entrada: a enumeração anterior e os seus 936 registos
mantêm-se. Ficaram 32 revisões reportadas/31 para triagem; fonte/ativação efetivas
da sessão não são declaradas ou provadas por essa associação.
As duas decisões adicionais de [ShellCheck/Trivy](../domains/development/NATIVE-TOOLS.md#shellcheck-e-trivy--24-10-2026)
deixam 30/29. A dependência ShellCheck dos gates tem agora lock/cache do projeto,
separados da preservação das entradas globais; não há nova instalação global.
As decisões explícitas de [ativação pelos pedidos declarados](../domains/networking/DIAGNOSTICS.md#responsabilidade-de-ativação-pelos-pedidos-declarados--24-10-2026)
do exportador e do serviço de vigilância deixam 28/27. Mantêm os fragmentos,
comando, timer e link anteriores, sem enablement independente ou execução novos.
O [pedido externo de reinício do Ollama](../domains/containers/AI-LOCAL.md#pedido-de-reinício-do-ollama-global--24-10-2026)
acrescenta depois uma rota por fonte pública fixada; não fecha a autoridade de
ativação, altera os membros de aplicação ou reduz a fila de responsabilidades.
Três [entradas auxiliares KeePassXC/YubiKey](../domains/security/KEEPASSXC.md#três-entradas-auxiliares-locais--24-10-2026)
têm depois preservação manual e vista própria, deixando 25 registos/24 em âmbito.
Só se consultaram metadados; finalidade, código, fatores e recuperação continuam
não verificados, sem requisitos de reinstalação ou mudanças no seletor keepassxc.
Bruno e Lazydocker têm depois candidatos públicos fixados e preservação das
entradas manuais, deixando 23 registos/22 em âmbito. prepare verifica ficheiro
opaco ou um membro tar.gz sem instalação/execução; [Bruno](../domains/development/BRUNO.md)
mantém disponibilidade do download por provar após dois timeouts, enquanto o
[arquivo Lazydocker](../domains/containers/LAZYDOCKER.md) foi descarregado/conferido.
O Copilot conserva apenas metadados ELF, sem versão/artefacto identificado.
O recibo [pipx de catt](../domains/development/PIPX.md) confirma depois pacote/versão
no layout global selecionado, deixando 22 registos/21 em âmbito. Não instala ou
adota o ambiente, verifica bytes nem identifica a origem histórica da instalação.
Os três [lançadores nativos](../domains/development/NATIVE-CLIS.md) têm depois
preservação explícita só do link da conta, deixando 19 registos/18 em âmbito.
O ELF Claude coincidiu com um manifesto público cuja assinatura foi verificada
separadamente; Codex/HF conservam destinos, versões e bytes por inspecionar.
Não se adotaram prefixos, autenticações, ambientes ou os seus atualizadores.
A [entrada Copilot](../domains/development/COPILOT.md) tem depois preservação manual
e candidato histórico verificável como arquivo opaco, deixando 18 registos/17 em
âmbito. O candidato não coincide em tamanho com o ELF nativo; versão e origem
atuais continuam não confirmadas. Os diagnósticos de cópia isolada ficaram
indisponíveis e não se interpretam como falha na estação ou ausência do recurso.
A preservação manual do [LinuxToys](../domains/automation/LINUXTOYS.md), após
cancelamento da remoção pelo utilizador em 24-10, deixa 17 registos/16 em âmbito.
Não acrescenta requisitos nem altera o Fedora.
O [input Zram](../domains/hardware/ZRAM.md) passa a fonte Git opt-in com
transação isolada e sem ações de ativação. Outputs de swap/drop-ins continuam
externos ou dinâmicos, e a revisão da política efetiva permanece separada.

[SSH](../domains/security/SSH.md) tem quatro localizações globais externas e
referência à unidade vendor. O filtro de sshd -T recusa seleção vazia/ambígua,
sem adotar a observação como política. O ensaio OpenSSH isolado confirma a
diferença de contexto Match. A atualização privilegiada posterior passou com o
frontend Seahorse, sem alterações nos campos selecionados face à baseline de 20-10.

A [revisão de 21-10](AUDIT-2026-10-21.md) atualiza o diagnóstico privado e as
consultas: paths de verificadores mostra inputs de relações validated-by
confirmadas, sem expandir a seleção de deployment. configuration_responsibilities
explica o gestor/âmbito dos subconjuntos declarados; domain_basis identifica se o
domínio é contexto confirmado desse subconjunto ou fallback ainda por rever.
O estado restante só tem responsável quando existe uma política explícita revista.

A [migração Dux 2](adr/0015-dux-namespace-migration.md) prepara 24 targets canónicos
dms e as respetivas fontes físicas, com conversão das preferências pelo migrador
nativo. Os aliases observados e os caminhos literais dos históricos permanecem;
os testes usam HOME temporário com aliases, captura e rollback. Não houve aplicação
à sessão; plugins/renderização/efeitos de autenticação continuam fora dessa prova.
A consulta nativa DMS anterior registou 29 ok, nove diferenças, zero unknown e um excluído.
A gramática tipada revê a geometria Dux e preserva-a; o plano dos 35 targets conclui
sem executar as nove alterações propostas. Erros HOME continuam isolados por target;
Lua desconhecido é recusado. Estes resultados não são cobertura integral da estação.

| Área | Declarativo / proprietário | Observação e verificação | Lacuna restante |
| --- | --- | --- | --- |
| HOME/desktop | manage, fontes em domains, fragmentos INI/JSON/TOML/DMS-RULE/xray, perfis e seeds | hashes/modos nos declarados; presença/tipo dos seeds; regras automáticas e layout gerado preservados; inputs xray em Qt isolado; restauro portable após reboot e recuperação durável em fixture Btrfs após dois cortes em VM | sessão gráfica completa e campos fora dos subconjuntos declarados por validar; diretórios externos e restantes filesystems fora do ensaio |
| Rede própria | system, fontes networking e manifesto | regras próprias e conflitos até à segunda prioridade via rede; zonas permanent/runtime, listeners Cockpit e LLMNR global carregado; seleção DNS respeita ~.; VM routing dummy e VM das duas zonas com firewalld/nftables, tráfego IPv4/IPv6 e rollback/recover após reboot | ruleset/políticas externos, VPN, DNS, IPv6 e conectividade da estação ainda sem prova completa; as fixtures não validam o kill switch real |
| Pacotes/repos/chaves | packages; repos/chaves delegados no motor system com create-or-verify; override próprio por system | RPM/DNF cacheonly, Flatpak; hashes/modos/owners e aliases públicos revistos; opções configuradas libdnf5 isoladas, padrões próprios e bypass; VM de bootstrap/recuperação com SELinux | disponibilidade de versões; plugins/flags de transações, instalação/scriptlets e origens manuais não provados só pelo bootstrap/consulta; [política](../domains/packages/POLICY.md), [prova e limites](../domains/packages/VALIDATION.md) |
| Tooling global | tooling por tipo; pedido Python uv opcional explícito | presença/origem de extensões/uv/npm; comparação Python por pyvenv.cfg selecionado; Python user via RECORD; versões de pacotes informativas | intérpretes/apps não executados; metadados ausentes deixam Python unknown; origens autónomas/ambíguas por rever; projetos excluídos |
| Serviços/timers | ações system.json; links .wants/.requires e máscaras HOME explícitos; ficheiros por gestor | responsabilidades por âmbito, origem RPM, relações declaradas/efetivas; entradas e generators documentados para saídas geradas | intenção não inferida de [Install]; runtime, política das entradas e restantes overrides não são assumidos conhecidos |
| PAM/YubiKey/SSH/SELinux | grupos manuais, fontes security e hardware; authselect gere outputs | authselect/enforcement/permissões, campos SSH/Polkit/visudo/SELinux; VM authentication com quatro inputs, preview/seleção, backup-restore/recover, módulo pam_u2f carregado de RPM assinado, baseline de pacotes recuperada; cenário estendido com pamtester e identidade sintética para aceitação/recusa de password e ausência de inscrição; SSH/PAM nativo em loopback isolado com password correta/UID esperado e recusa específica da errada antes/depois do reboot | login completo/password da estação, chave física, inscrições, autenticação do greeter, recuperação offline e políticas completas não estão provados; loader e chamadas PAM são verificadores separados |
| Boot/kernel | ferramentas Fedora conservam a gestão; requisitos pontuais declarados | boot/inspect/paths: runtime, inputs kernel-install, literais GRUB e BLS anonimizado; VM boot-arguments com grubby, quatro arranques, preservação de argumentos e recuperação de marcador sintético; VM initramfs com reconstrução dracut, consumo após reboot, recuperação do inode/atributos e preservação de edições posteriores; VM UEFI com firmware público fixado, Secure Boot ativo, SetupMode desligado, lockdown integrity e SELinux enforcing nos dois boots; VM bootloader-recovery com cinco inputs ausentes reconstruídos por três RPMs assinados, quatro boots, BLS/pacotes preservados, rollback e recuperação após transação nativa | não resolve precedência de toda a estação, instalação de raiz/recuperação offline de bootloader, UKIs, cada elo de assinatura, firmware/inscrições físicos ou media; sem adoção de boot nativo |
| Hardware/energia | grupos opt-in, overrides e variantes | sysfs GPU, power, sysctl; parser udev partilhado em plan/preflight; cenários VM performance, peripheral-rules e power, incluindo módulo SELinux e serviço tuned nativos | escalares, ficheiros, módulo e ações provados no guest; efeitos em dispositivos, driver, suspensão e política externa exigem validação própria |
| Containers/VMs | instalação global, fontes Docker/NVIDIA e regra USB libvirt opt-in e referências do host | 47 unidades, 23 caminhos externos e dois destinos com parser no plano/preflight e capture=false; nove inputs libvirt comparados com RPM nativo e sockets modulares system observados | configuração efetiva/ativação desejada e atributos nativos Docker por validar; ACL/SELinux/acesso USB e política efetiva libvirt por rever; projetos conservam Compose, redes, volumes, imagens e dados |
| Storage/contas | preferências storage; fstab nativo MANUAL, restante observado | mounts/fstab selecionados, contas/grupos sem shadow; VM storage-mounts com Btrfs loop, três arranques, dados retidos e rollback/recover de fstab | entradas nativas, discos, topologia, dados, UID/ACL e contas continuam por definir/provar; não são adotados automaticamente |

## Provas por grupo system — 24-10-2026

Snapshot do manifesto system SHA256
e3d069e3de4acfa2adfce75d7015a09d6dbf1748527f26feb2c4879d790a19a1:
12 conjuntos de configuração (grupos)/34 caminhos de instalação (destinos) próprios.
Os doze grupos, somando 34 destinos, têm ensaios dos ficheiros/ações declarados
em VM. O [ensaio session](VALIDATION.md#seis-ficheiros-de-sessão-e-greeter-nativo--24-10-2026)
acrescentou os seis destinos, consumidores nativos e recuperação com restore-gdm.
A comparação confirmou que fontes, scripts system/system_root e resolução de
origens (sources/paths) usados nas doze
provas coincidem com os atuais. Não mede toda a configuração Fedora, HOME,
pacotes/tooling ou todos os efeitos de consumidores/hardware.

| Grupo | Destinos | Prova integral de ficheiros/ações em VM | Âmbito ainda por provar |
| --- | ---: | --- | --- |
| journald | 1 | renovada: reboot, idempotência, rollback/recover | efeitos de todas as políticas de logs da estação |
| performance | 2 | renovada: sysctl, reboot, rollback/recover | adequação e desempenho dos workloads/hardware reais |
| peripheral-rules | 3 | renovada: parser, labels, reboot e recover | efeitos nos dispositivos/ACL e hotplug reais |
| yubikey | 4 | authselect/PAM e SSH sintéticos, reboot e recover | inscrição/chave física, login gráfico e identidades reais |
| ollama-service | 1 | bundle root, conta/API vazia, reboot e recover | instalador/upgrade de produção, durabilidade do bundle e GPU/modelos |
| session | 6 | seis ficheiros, GDM ativo preservado, IPC/superfície de greeter nativo, três boots e rollback/recover após habilitação interrompida | autenticação/password/YubiKey, aparência e sessão pessoal; reconciliação Coucou mantém exclusão |
| power | 1 | módulo SELinux nativo, tuned, labels, quatro boots e duas recuperações interrompidas | efeitos NVIDIA/energia/suspensão e estado gerado por scriptlets dos pré-requisitos |
| network | 11 | serviços nativos, sete checks, netmap, tráfego sintético, três boots e rollback/recover com paragem explícita dos consumidores novos | VPN/kill switch e política efetiva completos da estação, login Cockpit e autorização Polkit local/ativa |
| ollama | 1 | drop-in, restart ativo/inativo, reboot e recover | efeitos na inferência/GPU e composição com configurações externas |
| nvidia-cdi | 2 | ExecCondition/systemd com PCI e consumidores sintéticos, labels, reboot, backup/rollback e recover | composição com unidades vendor, toolkit/geração CDI, WSL real, GPU e workloads |
| docker-daemon | 1 | parser nativo, labels, reboot, backup/rollback, edição posterior e recover | instalação completa do Docker, flags efetivas, runtime/GPU e workloads |
| libvirt-usb-access | 1 | NSS/parser, labels, reboot, rollback/recover e edição posterior | acesso USB, ordem uaccess, ACL/SELinux dos dispositivos e passthrough reais |

Estes números descrevem provas locais identificadas, com limites por cenário;
um grupo ensaiado não certifica todos os efeitos da sua aplicação na estação.
Os três ensaios antigos foram repetidos porque os gestores tinham mudado;
[runs e resultados](VALIDATION.md#renovação-de-três-provas-system--23-10-2026).
A [extensão Ollama](VALIDATION.md#afinação-ollama-e-restart-nativo--23-10-2026)
acrescentou a afinação sem alterar a unidade base ou os gestores de produção.
O [ensaio da regra libvirt](VALIDATION.md#regra-usb-libvirt-privilegiada-em-vm--23-10-2026)
fechou a prova do ficheiro sem dispositivos, daemons ou guests libvirt.
O [ensaio Docker JSON](VALIDATION.md#docker-json-privilegiado-sem-daemon--23-10-2026)
acrescentou publicação e recuperação com ferramentas públicas assinadas, sem daemon.
O [ensaio power](VALIDATION.md#energia-selinux-e-tuned-em-vm--23-10-2026)
acrescentou o módulo e as ações nativas, sem GPU ou suspensão.
A [correção de ativação runtime](VALIDATION.md#ativação-systemd-runtime-e-renovação-das-provas--23-10-2026)
foi seguida da repetição das nove provas com os gestores atuais. A ativação
temporária é recuperada como temporária; uma desativação incompleta é recusada.
O [ensaio CDI](VALIDATION.md#cdi-nvidia-com-consumidores-sintéticos--23-10-2026)
acrescentou os dois ficheiros e ações com systemd nativo e consumidores sintéticos;
não certifica o toolkit ou a GPU reais.
O [ensaio dos onze ficheiros de rede](VALIDATION.md#onze-ficheiros-de-rede-e-serviços-nativos--23-10-2026)
acrescentou o conjunto network, com pré-condição explícita de paragem antes da
remoção de unidades/execs novos; enable não garante paragem automática no rollback.
As 17 revisões de responsabilidade pertencem a outra dimensão: a configuração
Coucou mantém exclusão explícita, deixando 16 para triagem. Há um pacote,
7 unidades e 8 nomes executáveis. A importação explícita do relatório uv para
Python 3.11/3.13 cruza links e versões sem os tornar requisitos; a atualização
selecionada encontrou também um provider RPM para a entrada system python3.13.
[Âmbito e limites](../domains/development/PYTHON-RUNTIMES.md). As
[65 decisões nativas revistas](../domains/packages/OBSERVED.md)
separam preservação/reconstrução administrativa de origem histórica desconhecida,
configuração efetiva e recuperação ainda não provadas. As [28 associações de
executáveis](../domains/packages/README.md#ficheiros-próprios-e-fornecedor-observado--24-10-2026)
usam apenas writers já declarados, sem atribuir provider ou origem histórica.
As três entradas DMS da exclusão anterior estão nessa associação, sem conciliação
do projeto ativo. Não são novos requisitos nem aplicações na máquina.
A preservação manual de nove executáveis — [quatro scanners](../domains/development/NATIVE-TOOLS.md),
[três nomes auxiliares locais](../domains/security/KEEPASSXC.md#três-entradas-auxiliares-locais--24-10-2026),
[Bruno](../domains/development/BRUNO.md) e [Lazydocker](../domains/containers/LAZYDOCKER.md) —
é contada separadamente das associações de writers e dos providers. Aceita origem
histórica desconhecida, mantém recuperação nativa não provada e não converte
o lock de dependências deste projeto em instalação global desejada.
A fila não é uma lista de instalações ou alterações obrigatórias na máquina.

As duas decisões adicionais de [RPMs manuais](../domains/packages/MANUAL-RPM.md#preservação-administrativa-dos-pacotes--24-10-2026)
conservam candidatos e transações DNF/RPM, aceitam origem histórica desconhecida
e não declaram reinstalação ou configurações da aplicação. A observação original
continua datada; a decisão atual fica na política autoritativa. ChatGPT conserva
revisão própria. O LinuxToys tem preservação manual explícita, condicionada à
evidência RPM User: em 24-10 o utilizador cancelou a remoção, sem declarar uma
instalação desejada ou delegar a gestão de outros recursos.

A [revisão de autoridades de unidades](../domains/services/README.md#revisão-das-autoridades-declaradas)
fecha dez casos antes pendentes: sete fontes/máscaras com ativação declarada,
dois contratos externos por função e uma política de aplicação. A contagem total
era 11, incluindo o routing já fora dessa fila. O total atual é 14, incluindo a
preservação manual SSD e as duas decisões de pedidos declarados acima. Isso não verifica origem histórica,
conteúdo/drop-ins nativos, execução ou todos os inputs; cada um conserva o seu âmbito.

A [preservação explícita dos inputs vendor](../domains/services/PROVENANCE.md#preservação-dos-inputs-vendor--24-10-2026)
revê onze outputs autostart por metadados completos e uma decisão administrativa
RPM, sem declarar ativação ou instalação, adotar inputs privados ou comprovar o
estado atual. Perder a política/evidência ou acrescentar um target lexicalmente
sobreposto reabre a revisão. Outros generators/inputs conservam os seus contratos.

As sete saídas fstab têm depois [retenção sob administração local](../domains/storage/RECOVERY.md#preservação-administrativa-do-input--24-10-2026),
com parâmetros privados, e o [bootstrap KeePassXC](../domains/security/KEEPASSXC.md)
revê apenas criação inicial e preservação já declaradas. São 19 revisões de
preservação de input, distintas da política literal e do efeito atual. Não há
novas montagens, source Git de fstab, leitura de seleções privadas ou mudança de
ativação; zram/SSH sem input reportado continuam fora dessa decisão.

## Evidência atual

O commit 9d9808c passou 1431 testes nativos/Fedora e todos os dez checks remotos.
O [contrato de desempenho aprovado](adr/0024-versioned-restoration-benchmark.md)
conserva tetos/regra relativa e mostra a diferença legada; não contorna regressões
de contrato igual. A [prova comparativa](VALIDATION.md#referência-versionada-do-benchmark-home--22-10-2026)
encerra o bloqueio de performance dessa etapa, mantendo os restantes critérios.

A revisão local seguinte de [diretórios XDG](../domains/storage/USER-DIRECTORIES.md)
preserva o marcador de locale e mantém o mapa no gestor HOME. Prova a ordem
inicialização nativa → aplicação selecionada → update → rollback num HOME
descartável. A aplicação isolada do mapa não cria os diretórios pessoais. São
56 políticas e 216 revisões; o deployment e as fontes desejadas não aumentam.

A revisão seguinte de [áudio](../domains/desktop/AUDIO.md) preserva pulse como
SENSITIVE e pavucontrol.ini sob gestão local da aplicação/utilizador. O catálogo
passa a 2454 recursos/2137 relações, 58 políticas e 214 revisões. O controlo
offline confirmou que só estas duas revisões fecham; gestores, fontes e recursos
declarativos permanecem iguais. A classificação pulse na baseline de 20-10 foi
corrigida em 22-10, sem nova captura ou leitura de cookies. Novos targets
convencionais de autenticação são recusados no gestor HOME e na política Git;
um subconjunto público não reduz a privacidade do namespace restante.

A decisão explícita de 23-10 preserva os dez [namespaces alternativos](../domains/desktop/ALTERNATIVES.md)
como estado local observado. Só essas revisões fecham: catálogo 2455/2147, 68
políticas e 204 pendências. Classificações, recursos declarativos, gestores,
fontes e revisões de pacotes/unidades/executáveis permanecem iguais. Não se
confundem presença histórica, instalação, sessão em uso e intenção de reconstrução.

A revisão [GNOME privada](../domains/desktop/PRIVATE-ACCOUNT-STATE.md) acrescenta quatro
políticas administrativas de preservação, sem recursos declarativos novos:
2456 recursos/2151 relações, 72 políticas e 200 revisões. Só dconf muda de classe
para SENSITIVE; a base user não é apenas um output gerado. O catálogo/testes
conservam a separação entre localizações convencionais, writer efetivo, dados
privados e futuros inputs públicos selecionados. Não se exportaram bases ou contas.
Passaram 64 testes direcionados; esta etapa ainda não tem commit/CI próprios.

A revisão das [quatro ferramentas](../domains/development/GLOBAL-TOOL-STATE.md#go-matplotlib-jadx-e-lazydocker--23-10-2026)
preserva Go, Matplotlib, Jadx e Lazydocker: 2457 recursos/2155 relações, 76 políticas
e 196 pendências. Só quatro revisões de configuração fecham; classificações,
fontes, recursos declarativos e restantes filas permanecem iguais. A prova offline
recusa HOME privado e subprocessos, sem instalar ferramentas ou adotar projetos.

Mais quatro políticas preservam teclado GNOME/IBus, monitores e perfil LibreOffice.
São 80 políticas, 192 revisões e 2458 recursos/2160 relações. As quatro revisões
de configuração fecham sem mudar fontes, classificações ou recursos declarativos.
O catálogo acrescenta três paths externos firewalld e uma relação Docker condicional,
com effective=false e seleção de deployment inalterada; não cria um segundo writer.

Três políticas posteriores preservam clientes privados Mozilla/Chrome for Testing/Warp,
sem alterar SENSITIVE ou ler perfis. São 83 políticas, 189 revisões e catálogo
2459/2163. O controlo offline conservou fontes, recursos declarativos e outras filas;
não atribui instalação global ou projeto consumidor pelo nome observado.

A política ROG preserva preferências/outputs do GUI e mantém os dois pacotes
opt-in; hardware-asus tem domínio hardware explícito. São 84 políticas, 188 revisões
e catálogo 2459/2164. Não há novos requisitos/targets ou mudanças de dispositivos;
a prova offline conservou fontes/classes/recursos declarativos e restantes filas.

As três políticas Swaync/nwg-displays/PDF Arranger preservam configuração local:
87 políticas, 185 revisões e catálogo 2459/2167, sem novos pacotes/targets.
A decisão não modifica máscaras/displays, abre documentos ou adota outputs
atribuídos pelo nome; a exclusão DMS/Coucou e os gestores declarados mantêm-se.

Quatro políticas KIO/reciclagem/widgets Baloo preservam confirmações, limites e
estado local, sem operar sobre dados. São 91 políticas, 181 revisões e catálogo
2459/2171. A seleção HOME de ficheiros, os recursos declarativos, fontes/classes
e restantes filas não mudam; não há captura de paths, índices ou reciclagem.

As políticas procps/Enchant preservam preferências/comandos e listas pessoais,
sem ler processos ou palavras. São 93 políticas, 179 revisões e catálogo
2459/2173. A seleção HOME existente, fontes/classes/recursos declarativos e outras
filas mantêm-se; não se instalam ferramentas ou fundem dicionários.

As listas XDG de terminais e menus passam a preservação local pelo contrato
existente: 96 políticas, 176 revisões e catálogo 2460/2176. Fontes, classes,
recursos declarativos, seleção HOME e outras filas ficam iguais; não se executam
seletores ou launchers e não se infere o consumidor/terminal pelo nome.

QtProject.conf, Yelp e Xarchiver têm depois preservação local, sem alterar inputs,
pacotes ou classificações: 103 políticas, 169 revisões e catálogo 2464/2186.
[Contratos e limites](../domains/desktop/PREFERENCES.md#diálogos-qt-documentação-e-arquivos).

Na etapa anterior, LinuxToys tinha remoção pedida e adiada para preservar uma
atualização offline: eram 104 políticas, 168 revisões e catálogo 2465/2187.
Em 24-10 o utilizador cancelou a remoção. A decisão atual preserva a instalação
manual e o namespace privado, sem requisito ou ações pendentes.
[Procedimento](../domains/automation/LINUXTOYS.md).

Hyprshell e Crossnote têm depois preservação pelo mesmo contrato: 106 políticas,
166 revisões e catálogo 2465/2189, sem novos recursos, targets ou requisitos.
As referências descrevem launcher e configuração global/notebooks, sem provar
versões, raízes, scripts ou uso efetivo na estação.

O utilizador escolheu depois preservar os sete nomes ainda não revistos da conta,
sem os reconstruir. A classificação de privacidade e as fontes/seleções anteriores
ficaram intactas: 113 políticas, catálogo 2466/2196 e 159 revisões. Coucou é a única
configuração ainda na fila, excluída desta reconciliação; origens/finalidades ainda
não confirmadas dos sete nomes continuam explícitas. [Decisão](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#sete-nomes-preservados-por-decisão-do-utilizador--23-10-2026).

A revisão ABRT/sealert preserva dois namespaces locais, sem relatórios, credenciais,
novos pacotes ou targets: 100 políticas, 172 revisões e catálogo 2463/2181.
[Responsabilidades e recuperação](../domains/system/DIAGNOSTICS.md).

A revisão posterior de imsettings preserva a seleção local e reúne o input
autostart já declarado: 98 políticas, 174 revisões e catálogo 2462/2179. O drift
seletivo confirmou um target sem diferenças, sem avaliar inputs ou mudar métodos.

A preservação do restante autostart fecha só a revisão do namespace: 97 políticas,
175 revisões e catálogo 2461/2177. Os sete recursos HOME, o seed privado KeePassXC,
a seleção e as revisões das unidades geradas mantêm-se; não se percorre a pasta
ou executam entradas. DMS/Coucou continuam excluídos da reconciliação.

A fonte 33f7eafd749268488b3189997b13c5000602fb2e passou 1412 testes nativos
e Fedora isolado (29 skips), gate/scanners/índice e as duas VMs HOME: seis
arranques/quatro cortes abruptos no total. O restauro passa a proteger também
o inode independente recriado após um unlink interrompido e edições durante
o staging do backup. O limite absoluto passou; o comparativo legado continua
pendente. Catálogo, fontes e 217 revisões não mudam.
[Prova e limites](VALIDATION.md#identidade-da-reposição-home-e-journals-compactos--22-10-2026).

A fonte 4af855094101b476f58ea074bacb395d7a8e398f passou 1406 testes nativos e
Fedora isolado (29 skips neste último), gates/scanners e 849 links locais. O
limite absoluto de desempenho passou, mas a comparação com main encontrou uma
regressão de restauro ainda por resolver. A branch é trabalho em curso, não
entrega pronta para merge. [Resultados](VALIDATION.md#kitty-opcional-e-três-políticas-de-preservação--22-10-2026).

A revisão seguinte preserva Terminal, GitHub e projetos.toml, totalizando 55
políticas e 217 revisões. Não altera fontes, requisitos, bytes privados ou gestores
dos subconjuntos. Kitty permanece opcional, com fallback e tema fornecido pelo
caller; não foi instalado ou ativado. [Decisão](adr/0013-application-local-state.md#terminal-github-e-registo-de-projetos--22-10-2026).

A fonte 09c51e02f0c5a001933c8df7afb53b8abddf4c95 passou 1406 testes nativos
sem skips/Fedora isolado com 29 skips, gate/scanners, índice e Ruff dos 177 Python.
A VM firewall-zones passou três arranques com firewalld/nftables reais, tráfego
IPv4/IPv6 sintético, persistência, rollback e recover de XML consumido antes de
um reload pendente. Os seis RPMs de teste foram recuperados preservando a base;
authentication também passou três arranques após a extração do helper partilhado.
Não aplica rede da estação, prova VPN/DNS ou altera catálogo/fontes/220 revisões.
[Resultados e limites](VALIDATION.md#firewall-real-na-vm-e-bundles-partilhados--22-10-2026).

A fonte ef91d8b7f0c6f150d23eb8b7d2a9d5fc5d24fe34 passou 1399 testes nativos
sem skips e Fedora 44 isolado com 29 skips, gate/scanners, índice e Ruff dos
172 Python alterados. Cinco decisões preservam restante ambiente/diagnóstico e
namespaces da sessão, sem fontes, requisitos ou writers novos. O input de ambiente
passou parser nativo isolado, precedência sintética, idempotência e rollback.
São 2450 recursos/2120 relações, 245 mapeamentos/242 fontes e 220 revisões.
firewalld.conf é ghost sem digest RPM; não se declara conteúdo conforme.
[Resultados e limites](VALIDATION.md#ambiente-persistente-e-restantes-namespaces-da-sessão--22-10-2026).

A fonte 119a25a68e69c90887c88850afd8150bf6fe8e15 passou 1397 testes nativos
sem skips e Fedora 44 isolado com 29 skips, gate/scanners, índice e Ruff dos
172 Python alterados. As quatro novas decisões de preservação GTK3/GTK4/systemd/
sysworkspace conservam os gestores dos subconjuntos e todos os recursos desejados;
o catálogo recusa campos de aplicação desconhecidos. São 2448 recursos/2114 relações,
245 mapeamentos/242 fontes e 225 revisões pendentes. A comparação RPM autenticada
dos nove inputs libvirt passou, sem adoção ou consulta de workloads.
[Resultados e limites](VALIDATION.md#namespaces-partilhados-e-verificação-rpm-libvirt--22-10-2026).

A fonte 4c94e2721791615d941b636133a5f523307d53cf passou 1394 testes nativos
sem skips e Fedora isolado com 29 skips. O check S0ix deriva o valor da fonte
existente e lê um escalar do driver; fonte+runtime passaram nativamente sem
carregar módulos ou testar suspensão. Diferença runtime, falta de leitura e
efeitos físicos continuam distintos. Catálogo: 2445 recursos/2105 relações;
mapeamentos/fontes e 229 revisões conservam-se.
[Resultados e limites](VALIDATION.md#fonte-e-parâmetro-s0ix-nvidia--22-10-2026).

A fonte 3805419da5f8a3b676a4ebc829b4244683a50e8a passou 1384 testes nativos
sem skips e Fedora isolado com 29 skips. O parser firewalld real passou no Fedora
anfitrião isolado de rede/configuração privada; no contentor mínimo é indisponível.
A sonda CLI nativa de oito opções globais passou sem sudo, com owner estável e
completude limitada aos campos suportados, sem criar desejado. O plano network
passou sem aplicar. Bubblewrap está declarado; conservam-se 229 revisões e
245 mapeamentos/242 fontes, em 2444 recursos/2104 relações.
[Resultados e limites](VALIDATION.md#sonda-nativa-de-opções-globais-firewalld--22-10-2026).

A fonte e0647646ec2a0f553507bb04ef6bbc4ceceeb787 passou 1366 testes nativos
sem skips e 1366 Fedora 44 isolados com 28 skips, scanners e Ruff. A CLI recusa
seletores incompatíveis antes de delegar; o percurso MIME portable passou em
HOME temporário com segunda aplicação e rollback. A auditoria privilegiada
atual passou as cinco sondas e renovou a data, sem diferenças nos campos públicos.
[Resultados e limites](VALIDATION.md#responsabilidades-seletores-cli-e-restauro-selecionado--22-10-2026).

A revisão de netmap expõe pedidos de ativação confirmados e guias relacionados,
sem declarar enablement ou autorização. A leitura nativa dos três membros e dos
dois drop-ins vendor é datada; drift devolveu seis ok e um Polkit unknown, sem
alterações. Cinco políticas de preservação reduziram só a revisão administrativa
dos namespaces conhecidos: nessa revisão ficaram 229 pendências, 43 políticas e os mesmos
245 mapeamentos/242 fontes desejadas. Os conteúdos privados, configuração efetiva
e reconstrução dos restantes inputs conservam os seus procedimentos separados.
[Netmap](../domains/networking/DIAGNOSTICS.md#pedidos-de-ativação-e-observação-de-22-10-2026),
[políticas](adr/0013-application-local-state.md#sessão-editor-e-periféricos--22-10-2026).

O ensaio [PAM com identidade sintética](../domains/security/AUTHENTICATION.md#comportamento-pam-com-identidade-sintética)
passou na fonte 28c103e4704a7b8ab9840f6b6e5d3761ec42c57c: password correta/incorreta,
recusa sem inscrição e acct_mgmt nos casos positivos, repetidos após reboot.
Recuperou as tabelas ativas de contas, authselect/ficheiros e baseline de pacotes.
A suite passou 1355 testes nativos/Fedora; o login completo e fatores reais
continuam fora dessa prova. [Resultados](VALIDATION.md#chamadas-pam-sintéticas-na-vm--22-10-2026).

O cenário [authentication](../domains/security/AUTHENTICATION.md#dependência-pam-no-cenário-descartável)
prepara dependências Fedora assinadas apenas no guest. O primeiro ensaio da
extensão passou três arranques, loader/digest/contexto do módulo e recuperação
dos pacotes iniciais: só pam-u2f foi acrescentado e depois removido. O checkpoint
recusa alterações independentes, sem alargar o runtime Python comum ou gerir
pacotes no anfitrião. É prova de pré-requisitos e recuperação, não de login/U2F.
O ensaio final da fonte c6f7cb83e4b11cc2f1aa40f720e2c3062d015961 confirmou
também a identidade RPM antes do DNF e passou as três fases. Nesse marco a suite completa
tinha 1347 testes; [resultados e âmbito](VALIDATION.md#pré-requisitos-pam-na-vm--22-10-2026).

A revisão dos [inputs libvirt](../domains/containers/HOST.md#inputs-libvirt-e-ativação-observada-em-22-10-2026)
identifica os providers de nove caminhos e confirma sockets QEMU modulares ativos
no âmbito system, sem contactar a API. A leitura autenticada inicial falhou; a
comparação posterior com o verificador RPM confirmou conteúdo e metadados dos
nove ficheiros selecionados. Preservar os defaults DNF/RPM não prova configuração
efetiva, contexto SELinux, origem histórica ou intenção de enablement. A localização
cliente global continua consultável, sem novos ficheiros desejados ou writers.

[libvirt-usb-access](../domains/containers/LIBVIRT-USB.md) preserva uma regra USB
local pública como fonte opt-in do gestor system, com capture=false e sem ações
de dispositivo. A política está separada de montagens/guests e da resolução de
ACL uaccess, que a ordem 99 não prova. O plano compara os metadados do ficheiro;
as revisões dos restantes âmbitos não são encerradas por esta declaração.
O catálogo passa a 2438 recursos/2091 relações e 245 referências/242 fontes;
as 234 revisões da baseline permanecem. O plano nativo e o parser passaram sem
mudanças, com um recurso ok em drift quando o grupo é selecionado explicitamente.

A [integração opcional do SSD](../domains/storage/OPTIONAL-SSD.md) tem referências
de reconstrução consultáveis e templates Ansible com parâmetros privados. Esses
candidatos não são fontes desejadas nem entram em apply. Os binds observados de
aplicações/projetos não são adotados; Coucou/vfoc e dados permanecem separados.
O ensaio central ansible-render exige o renderer real e usa só checkout/UUID/HOME
sintéticos, incluindo idempotência, backups, check e recusas sem escrita nativa.
O catálogo tem agora 2435 recursos/2088 relações. Os três templates são referências
MANUAL separadas das 244 referências/241 fontes desejadas; a fila conserva 234
recursos. Não se infere reconstrução nativa ou recuperação dos dados a partir do render.

[SSH local](../domains/security/SSH-LOCAL.md) reúne socket gerado, alias runtime,
template vendor e inputs externos. A consulta explícita de alias cobre o caso em
que show de um template não devolve propriedades; não o trata como ausente nem
carrega uma instância para inspecionar. Boot seleciona apenas a opção pública
ssh_auto; endpoints e credenciais não são recolhidos. Esta extensão não encerra
as revisões de política, ativação e autenticação.

A [revisão RPM compartilhada](../domains/services/PROVENANCE.md#copropriedade-de-um-fragmento-vendor)
confirma os dois providers e SHA256 do fragmento network-generator. As origens
publicadas são 935 únicas e uma compartilhada, sem escolher um instalador. A fila
de origem/responsabilidade passa a 234 recursos (76 configurações, 66 pacotes,
40 unidades, 52 nomes de executáveis), com zero associações RPM ainda ambíguas.
Política completa, ativação, runtime e instalador histórico não são provados por
essa revisão. O catálogo continua com 2433 recursos/2081 relações.

[Políticas DNF](../domains/packages/POLICY.md) têm agora fonte física em packages
e dois verificadores derivados. libdnf5 resolve as listas e bypass em sandbox,
sem adotar padrões adicionais ou instalar repos por existir uma secção. O catálogo
tem 2433 recursos/2081 relações; as 244 referências/241 fontes, 38 políticas locais
e 235 revisões da baseline permanecem. Três recursos nativos ok não provam uma
transação DNF ou configuração com plugins/flags runtime.

[FAB global](../domains/development/FABRIC-CLI.md) acrescenta uma fonte JSON parcial
em development e um pedido Python uv explícito. Plano nativo zero e dois recursos
ok não provam reinstalação/autenticação/cloud. O catálogo passou a 2429 recursos,
2075 relações, 244 referências/241 fontes e 38 políticas locais; as 235 revisões
da baseline continuam abertas, sem inventar uma observação FAB retroativa.

[Ollama global](../domains/services/OLLAMA.md) reúne origem manual, candidato
upstream fixado, serviço base e afinação. prepare --artifact verifica arquivo e
um membro regular em sandbox, sem instalação. O cenário Fedora ollama-bundle
reconstrói os 19 regulares/nove links, confere o cliente e duas recuperações de
geração em UID1000. Os 28 nomes públicos nativos coincidem em hash/destino;
quatro diretórios de bibliotecas inspecionados não tinham nomes adicionais. Não
prova instalador histórico, root/SELinux, durabilidade, daemon/GPU ou modelos.
Naquela etapa mantinham-se 235 âmbitos pendentes; a fila atual é consultada em
coverage. Modelos e integrações dos projetos são externos.
O cenário foi depois estendido com prova do daemon nativo em UID1000: versão,
tags/ps vazios, dois arranques e listener fechado, com HOME/modelos novos e sem
rede externa. Não inclui systemd, conta ollama, inferência/GPU ou instalação root;
não fecha automaticamente as revisões acima. [Resultado posterior](VALIDATION.md#daemon-ollama-sem-modelos-no-contentor--23-10-2026).
A [prova VM posterior](../domains/services/OLLAMA.md#reconstrução-privilegiada-em-vm)
passou bundle root/SELinux, conta sintética, unidade system e API vazia, com três
boots, Enforcing, rollback/recover e baseline de contas/RPM reposta. Não é um
instalador de produção nem prova upgrade, durabilidade do bundle, GPU, modelos
ou a conta/drop-ins existentes na estação. As revisões permanecem explícitas.
O fragmento base tem [fonte opt-in e validação nativa](adr/0020-ollama-base-service.md)
no gestor system, com backup/rollback/recover e capture=false. O PATH público
fixo difere do herdado local; o plano não foi aplicado. Não gere conta, runtime
ou ativação e não prova o ambiente efetivo dos drop-ins externos.

Os outputs DMS de cores/cursor usam criação inicial em domains/desktop/seeds/,
sem captura ou reconciliação de conteúdo/modo posteriores. O catálogo distingue
output DYNAMIC e responsabilidade bootstrap-file. A prova usa HOME temporário,
concorrência/rollback e geração Matugen real isolada. O input de atalhos
binds-user.lua tem include, captura e reconstrução isolados. Layout/regras e o
arranque integral da sessão continuam pendentes. [Contrato](../domains/desktop/GENERATED.md).

Os dois temas Neovim passam também a seeds, fisicamente em
domains/development/seeds/nvim/. A prova nativa isolada exige seis outputs;
os ficheiros existentes da conta são preservados, sem captura ou alteração.
Execução do editor/base46/lualine e a incompatibilidade do caminho de preferências
no template instalado não estão provadas. Coucou/Mochi ficam fora desta
reconciliação por instrução do utilizador; o projeto e componentes ativos ficam
intocados. O [contrato de entrega](DELIVERY.md) regista essa fronteira.

A [migração física](adr/0002-complete-source-domains.md) abrange onze domínios.

O [mapa AI Local](../domains/containers/AI-LOCAL.md) relaciona os dois serviços user,
Ollama e a localização externa 90-ai-local.conf com a autoridade documental dos
projetos. O override de afinação continua no gestor system; outras configurações
e origens dos serviços permanecem por rever. A referência não encerra essas
revisões nem prova a versão dos artefactos instalados ou os workloads.

A [conciliação revista](adr/0003-reviewed-reconciliation.md) incorpora as fontes
anteriores de d5e1da6, preserva fixes de main e acrescenta integração global sem
copiar código/ambientes dos projetos. Os históricos originais permanecem intactos.
Há **243 referências de fontes, 240 origens distintas e três variantes portáteis**,
zero fontes legadas ou órfãs. A contagem inclui receitas de proveniência; partilhas
intencionais Copilot/Gemini e do seed GTK3/GTK4 não são cópias independentes.
Os manifestos são autoritativos.

A CLI global foi instalada seletivamente nos dois alvos declarados, com backup e
verificação fora do checkout; a reaplicação foi idempotente. As fontes conciliadas
agora estão preparadas no worktree. O launcher foi depois reforçado com Python
isolado e reaplicado só nesse destino, com backup e idempotência; o apontador ficou
inalterado. O utilizador autorizou entretanto commits assinados e publicação das
etapas estáveis, continuando o desenvolvimento depois de cada publicação.
Essa autorização foi entretanto suspensa: as etapas seguintes ficam locais até
o utilizador pedir novamente os commits; os ensaios continuam.
As restantes fontes conciliadas não foram aplicadas em massa.

A auditoria tem **43 sondas explícitas**, mais cinco diagnósticos privilegiados
fixos de leitura. A baseline confirma origem RPM para **935 unidades de 226 pacotes**,
sem publicar caminhos HOME/projetos. Templates e providers repetidos são tratados;
85 consultas de propriedades ficaram indisponíveis, separadamente da origem RPM.
RPM owner/summary não prova propriedade de overrides nem intenção de ativação.
A observação foi repetida e conserva as mesmas 935 origens únicas. Acrescenta um
caso ambíguo separado: systemd-network-generator.service associa-se a systemd-networkd
e systemd-udev. Ambos são apresentados sem escolher um owner ou adotar configuração;
Esse caso foi revisto em 22-10 por digests coincidentes com ambos os registos:
rpm_origin_shared=1 e ambiguous_rpm_origins=0, preservando os candidatos, o âmbito
datado e os restantes desconhecidos. A evolução das contagens e as
correções de origem/razão DNF estão nas auditorias
[de 20-10](AUDIT-2026-10-20.md) e [de 21-10](AUDIT-2026-10-21.md). Disposição de
família não atribui instalador histórico nem transforma External User em requisito.

As 34 [políticas de preservação](adr/0013-application-local-state.md) abrangem
32 nomes observados, distinguindo campos não selecionados de namespaces restantes.
Os subconjuntos HOME conservam gestores e classificação privada; application-local
não prova criador, bytes ou reprodução do restante estado. dms/dsearch sem observação
não são inventados como instalados. Resolução efetiva MIME, efeitos Atuin e efetividade das
aplicações conservam revisão própria; a captura integral Atuin permanece desativada.

O componente externo [accounts](../domains/system/ACCOUNTS.md) localiza seis inputs
de identidade. A sonda existente distingue grupos locais/do processo e subuid/subgid
do UID selecionado, sem NSS ou adoção. Leitura local completa não certifica login,
privilégios, backend subid, conflitos globais de ranges ou reconstrução de contas.
O [ensaio accounts](../domains/system/ACCOUNTS.md#ensaio-isolado-de-recuperação-de-identidade)
passou três arranques: identidade sintética bloqueada, colisão recusada, dados/ACL
conservados e recuperação parcial por ferramentas nativas. Não restaura a pessoa,
fatores ou workloads e não torna essas identidades desejadas.

DBeaver e Docker Sandbox têm candidatos RPM fixados em receitas dos seus domínios.
prepare verifica o artefacto explícito sem instalar; manual-artifact-candidate não
declara requisito, integridade instalada ou origem histórica. Essas revisões mantêm-se.
As duas receitas adicionais não acrescentam alvos HOME/system.
[Procedimento e limites](../domains/packages/MANUAL-RPM.md).

configuration_query_aliases identifica os dois nomes observados que correspondem
exatamente a alvos HOME completos. As consultas observed-config:user-dirs.dirs e
observed-config:projetos.example.toml resolvem os recursos home: já existentes;
não são recursos novos nem uma adoção do observado. A captura continua a ter
113 nomes. Fragmentos INI/JSON, diretórios, links e classificações privadas/externas
conservam recursos separados e revisão do estado restante. Nenhuma presença ou
integridade live é inferida dos nomes; o drift continua pelo gestor HOME.

Há 202 nomes de executáveis. Destes, 200 têm metadados sanitizados explicitamente
capturados em manifests/observed/executables.json e 150 têm os âmbitos publicados
revistos. Cinquenta conservam origens por confirmar e dois nomes novos ainda não
têm essa captura. Os nomes vêm das declarações
ou de observações publicadas; não significam 200 programas instalados. A captura
produz 160 relações de fornecedor e 55 distribuições Python observadas, sem adotar
instalações. `binary` obtém evidência live; só `--write` publica a seleção sanitizada.
`coverage --pending --json` lista IDs, dimensões e a consulta sugerida.
Nos 52 nomes pendentes, 28 já têm responsabilidade de ficheiro declarada: 24
no gestor HOME e quatro no gestor system. O contrato configuration_responsibilities
é derivado das fontes existentes e distingue localização e âmbito. Esses gestores
não são desconhecidos; continuam por confirmar origem histórica e outras entradas
com o mesmo nome. A comparação selecionada de 21-10 encontrou 27 ficheiros iguais
e uma diferença revista no desktop-doctor: a fonte preparada já classifica Coucou
e pet-desktop como wrappers declarados, enquanto o diagnóstico nativo conserva
a classificação externa anterior. Não houve aplicação ou captura dessa diferença.
Os [procedimentos para pacotes observados](../domains/packages/OBSERVED.md) explicam
base/instalador/bootstrap, hardware e origens manuais. A baseline RPM atual tem
3379 registos; 1080 identificadores opacos ficam installer-origin-unconfirmed e
53 origens ficam unknown. Isto não mede assinaturas nem disponibilidade dos repos.

A captura selecionada generated-units de 21-10 publica **25 unidades**: sete
entradas fstab, 16 autostarts e duas sem SourcePath. A leitura foi completa e fresh
nesse instante, sem daemon-reload; mudaram fresh do Coucou, o agregado e a data.
As referências Documentation identificam quatro generators, sem provar execução
histórica. As saídas confirmadas conservam DYNAMIC.

Quatro inputs HOME completos têm gestor, fonte e intenção literal derivados do Git:
Coucou, imsettings, Proton VPN e Solaar. As condições XDG não são avaliadas, nem
se afirma ativação ou igualdade live. KeePassXC usa agora apenas criação inicial:
[ADR 0019](adr/0019-private-autostart-seed.md). O seed não prova a política do
ficheiro privado existente, pelo que essa revisão continua aberta. Alterações
parciais, perfis, fontes desconhecidas, metadados stale/incompletos ou generator
não confirmado também conservam revisão. paths localiza o input reportado sem
expandir apply/capture/drift. [Contrato](../domains/services/README.md#política-dos-inputs-autostart-declarados).

A fila tem **159 recursos reportados: uma configuração, 66 pacotes, 40 unidades e
52 nomes de executáveis**. A copropriedade do fragmento foi revista; as restantes
responsabilidades conservam os seus limites. O catálogo tem agora
2466 recursos/2196 relações, 245 referências/242 fontes e zero fontes legadas/órfãs
ou relações por resolver. As cinco decisões seguintes preservam nvim/uwsm/portais/
cava/solaar pelo contrato existente, sem novos alvos ou requisitos.
A revisão do seed KeePassXC reabriu uma intenção privada não demonstrada; quatro
decisões seguintes fecharam apenas a responsabilidade dos namespaces Ark/Okular e
Yubico, sem captura ou nova configuração desejada. As quatro decisões seguintes
preservam namespaces containers/libvirt/Boxes/virt-viewer no domínio containers,
sem adotar ligações, autenticações ou workloads. [Âmbito e recuperação](../domains/containers/HOST.md#namespaces-da-conta-e-restauro-privado).
Coucou/Mochi ficam fora desta
reconciliação conforme instrução do utilizador. O autostart privado KeePassXC é
preservado, sem reconciliar o seu conteúdo
ou modo. Nenhuma destas decisões prova efeitos de login/autenticação ou conclui
a entrega integral.

`inspect --live` acrescenta atribuição lexical de FragmentPath/DropInPaths aos
destinos declarados, sem abrir conteúdos. A revisão dirigida das outras 21 unidades
obteve metadados de caminhos completos para 20, incluindo duas máscaras; dez
fragmentos/máscaras e três drop-ins corresponderam a declarações. Ficaram 28
referências não inspecionadas: 17 vendor, quatro system-local, seis account/external
e uma runtime. As categorias são locais de caminho, não prova de origem RPM.
Quatro snapshots de relações permaneceram incompletos (template, máscaras e unidade
não encontrada); isso não prova ausência de configuração. Não houve declarações
não reportadas nas unidades loaded com metadados completos. As revisões continuam
abertas: correspondência lexical não valida conteúdo nem a política restante.

As cinco sondas privilegiadas passaram numa chamada autenticada autorizada:
tabelas nftables, campos SSH selecionados, nomes Polkit, sintaxe sudo e resumo de
módulos SELinux. A baseline sanitizada em manifests/observed/security.json é datada;
não substitui uma verificação live nem prova todas as regras/autorizações efetivas.
Sem credenciais em cache, a consulta comum continua indisponível, sem abrir diálogos.

## Aceitação e limites

Consultar: list/inspect/paths/dependencies, com JSON e grafo. Comparar: drift
selecionado com unknown/excluded. Simular: planos e dry-run dos gestores.
Recuperar: [RECOVERY](RECOVERY.md), backups/journals legados e testes de conflitos.
HOME regista agora fases duráveis e exclusão de escritores novos; recover não
atribui propriedade por bytes desejados nem altera alvos ainda pending.
[Contrato, dry-run e migração](adr/0009-durable-home-recovery.md).
O [journal HOME schema=3](adr/0010-home-inode-metadata.md) inclui ownership,
contexto SELinux, ACL de acesso e user.* dos alvos selecionados. A VM enforcing
passou default de novo executável, contextos personalizados de ficheiro/link,
conflitos de metadados e recuperação após dois cortes. Não inclui diretórios,
timestamps, flags/capabilities/assinaturas nem atributos históricos ausentes de
journals antigos. Xattrs sem suporte permanecem indisponíveis; o estado observado
preservado no backup não se torna intenção no Git. Não houve aplicação nativa
do novo protocolo nesta etapa.
Pacotes MANUAL, como Coucou, são preservados e requerem restauro próprio antes de
apply quando ausentes ou incompatíveis em modo locked; presença não prova build.

O [ensaio rootless Fedora 44](../automation/testing/README.md) comprova restauro
portable, idempotência, launcher, rollback, construção de 32 payloads privilegiados
sem instalação e suite. A [VM Fedora](../automation/testing/VM.md) acrescenta
instalação real de journald, persistência após reboot, rollback HOME/sistema e
recover de uma interrupção de processo seguida de novo reboot, com renovação do
serviço ativo. A falha encontrada e a correção estão no [ADR 0004](adr/0004-recovery-after-reboot.md).
O cenário adicional performance aplica os dois ficheiros e verifica parâmetros
efetivos, persistência e recuperação após reboot/interrupção. Encontrou uma falha
na recuperação de valores que ficaram sem atribuição persistente; o snapshot
privilegiado dos escalares e a proteção de conflitos têm prova separada no
[ADR 0005](adr/0005-sysctl-runtime-recovery.md). As fontes de performance continuam
opt-in e não foram aplicadas ao anfitrião.
O cenário home-recovery passou dois cortes abruptos, em apply e rollback antes
dos checkpoints, num HOME sintético Btrfs. Confirmou progresso retomável e
preservação de um alvo pending independente com bytes iguais aos desejados.
Não se emitiu sync global entre interrupções e cortes; não prova corrupção física.
O cenário network-routing passou o helper real num namespace dummy dentro da VM,
incluindo conflitos entre as prioridades próprias, idempotência concorrente,
encaminhamento IPv4 e remove preservando o restante fixture. Um controlo negativo
confirma a dependência do kill switch externo. A extensão posterior passou TCP
marcado em veths entre namespaces próprios: LAN/VPN, timeout com dummy, WAN sem
ele e política IPv6 independente. Links/regras do guest foram preservados; não é
prova da VPN, firewall ou DNS reais. [Contrato e limites](../domains/networking/ROUTING.md).
O cenário network-dns passou depois um boot com resolved/dnsmasq, domínios
root/split, A/AAAA, transporte IPv6, seleção nativa/diagnóstico e limpeza dos
fixtures. O inventário RPM voltou à baseline, sem prova de todos os efeitos de
scriptlets, DNSSEC/TLS, persistência após reboot ou fugas reais. [Contrato](../domains/networking/DNS.md).
Resultados e contagens datados ficam na auditoria, evitando apresentar uma suite
anterior como prova do código atual. Não valida PAM efetivo, drivers, bootloader,
contas/storage nem todos os grupos; não toca nas políticas críticas do anfitrião.

## Próximas provas necessárias

1. Rever origem, finalidade e propriedade dos recursos pendentes. Não promover
   observações automaticamente a estado desejado.
2. Completar relações systemd efetivas e verificadores determinísticos das regras
   próprias de rede/segurança, distinguindo política persistente de runtime.
3. Preparar/provar procedimentos de reconstrução e recuperação de boot, contas,
   armazenamento e hardware; inscrições e identidades conservam gestão privada.
4. Alargar a instalação real dos grupos por perfil/hardware na VM descartável,
   incluindo falhas e recuperação; journald/HOME portable já têm essa prova limitada.
5. Ansible de escrita apenas para recurso global concreto sem gestor adequado,
   com plan/backup/rollback e sem concorrência. UI/monitorização exigem benefício medido.

Detalhes datados e resultados de cada etapa estão na [auditoria](AUDIT-2026-10-20.md).
Diferenças contra qualquer branch não autorizam restaurá-la indiscriminadamente
na máquina em utilização. Merge e mudanças críticas continuam sem autorização.

A [proveniência das unidades](../domains/services/PROVENANCE.md) distingue a
autoridade Git de deployment de fragmentos/máscaras da origem histórica. inspect --live --origins associa caminhos vendor selecionados
a RPMs sem ler conteúdos; confirmações, ambiguidades e limites permanecem explícitos.
Não fecha a política restante nem reduz revisões por inferência.

As cinco [autoridades externas AI Local](../domains/containers/AI-LOCAL.md#autoridades-por-responsabilidade-revistas-em-21-10-2026)
separam fragmento, ativação e implementação, com referências Git fixadas e hashes.
São contratos administrativos consultáveis; não alteram os gestores dos ficheiros
declarados, a seleção de deployment ou os desconhecidos dos artefactos instalados.

As seis decisões seguintes de [preferências partilhadas](../domains/desktop/PREFERENCES.md)
resolvem a política do restante estado MIME/Qt/Proton/rclone, mantendo fontes,
classificações e gestores. MIME e Qt têm componentes de consulta; plan --component
exige --layer home e só delega os alvos HOME declarados. Não resolve handlers,
plugins ou configurações privadas efetivas. As associações MIME selecionadas
tiveram dois resultados ok numa leitura nativa, sem alterações ou aplicação.

## Ciclo de vida dos pacotes observados

As [decisões base/installer](../domains/packages/OBSERVED.md#ciclo-de-vida-nativo-e-âmbitos-ainda-por-rever)
identificam DNF/RPM como responsável pelas transações de 14 nomes observados,
sem fixar versões, declarar instalações ou atribuir a gestão de ficheiros/boot.
inspect e coverage --pending mostram esta responsabilidade junto dos âmbitos
installation-origin, configuration-ownership e rebuild-recovery ainda abertos.
Os 245 casos de revisão permanecem; a política não prova instalação histórica,
saúde atual, integridade ou reconstrução integral.

A extensão de 23-10 acrescenta quatro regras condicionais para 39 observações
external-native. Os 40 nomes revistos incluem wireguard-tools, que conserva o
provider RPM externo existente, sem duplicação. Com base/installer há 53 decisões
de lifecycle, ainda sem requisitos de instalação ou gestor de configuração.
A razão/disposição têm de coincidir em todos os registos do TSV publicado;
classe isolada ou snapshot ausente/discordante não bastam. [Contrato](../domains/packages/OBSERVED.md#ciclo-de-vida-externo-condicionado-à-evidência--23-10-2026).
As contagens atuais mantêm 159 revisões, incluindo 66 pacotes; a extensão não
fecha origem, configuração ou recuperação desconhecidas.

O [ensaio Docker/NVIDIA](../domains/containers/DOCKER-CONFIG.md) acrescenta prova
nativa do parser, rejeição de opções/tipos/conflitos e composição idempotente com
preservação de settings/runtimes alheios em Bubblewrap. Um candidato equivalente
ao JSON revisto passou sem alteração do ficheiro ativo; isso não declara intenção,
política carregada, funcionamento GPU/OCI ou recuperação dos dados. Uma revisão
posterior seleciona os quatro campos numa fonte completa opt-in, com escritor
system exclusivo e captura proibida antes da leitura. O plano/preflight validam-na
em sandbox; fixtures temporárias cobrem transação/rollback/recover. Não se aplicou
o alvo nativo, nem se provaram ativação, atributos SELinux ou workloads. As 245
revisões não são fechadas pelo teste ou pela adição desta fonte.

## Estado local e caminhos de ferramentas globais

As políticas Semgrep/Poetry/Bruno fecham apenas a responsabilidade de preservação
dos três namespaces observados: a fila passa de 238 para 235 (76 configurações,
66 pacotes, 41 unidades, 52 nomes). Não são adotadas preferências, credenciais ou
instalações; SENSITIVE/OBSERVED conservam os valores publicados. A ferramenta
Semgrep global mantém tooling; Poetry/Bruno não ganham requisitos de instalação.
[Procedimentos e fronteiras](../domains/development/GLOBAL-TOOL-STATE.md).

paths acrescenta application_local_locations derivado dos contratos validados,
sem source/deployment ou resolução do HOME. Marca ausência de observação publicada
com null; mantém scopes de subconjuntos geridos e não alarga apply/capture. As 37
políticas são consultáveis mesmo quando uma aplicação não tem targets HOME.
