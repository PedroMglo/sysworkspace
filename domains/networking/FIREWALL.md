# Firewall: fontes, validação e recuperação

`manifests/system.json` é o mapa autoritativo das duas zonas deste domínio.
As fontes em files/etc/firewalld/zones/ são instaladas em /etc/firewalld/zones/
pelo gestor system, root:root 0644, grupo network. Firewalld lê a configuração
permanente e gere a sua representação carregada. NetworkManager e as aplicações
VPN conservam as atribuições e políticas dinâmicas que lhes pertencem. Não existe
um segundo escritor Ansible ou outro mapa de deployment.

FedoraWorkstation declara serviços DHCPv6/Samba client/mDNS, aceita SSH/Syncthing
da LAN IPv4 revista na fonte e rejeita a porta 8767 TCP/UDP nas duas famílias.
O elemento forward também é explícito. A zona tailscale declara SSH e a interface
tailscale0. Isto descreve os inputs: definições dos serviços, seleção de zona,
policies, regras de outros runtimes e contexto de cada pacote também condicionam
o efeito. A rejeição 8767 não é uma garantia sobre todo o tráfego dessa porta.
O [contrato VPN](VPN.md) mantém o kill switch externo separado destas zonas.

## Inputs globais fora das zonas geridas

O componente externo firewalld-platform, incluído em firewall, usa o contrato
existente de configuration_locations. inspect/paths localizam os inputs abaixo,
sem lhes atribuir uma fonte desejada, confirmar presença ou acrescentar deployment.

| Input | Responsabilidade e limite |
| --- | --- |
| /etc/firewalld/firewalld.conf | Opções globais do daemon; administrador/interfaces nativas ou ficheiro de distribuição. Origem e valores locais por rever. |
| services/ em /usr/lib/firewalld e /etc/firewalld | Definições vendor e overrides locais; um nome na zona não fixa por si os ports/destinations/helpers que serão usados. |
| zones/ nesses dois diretórios | Defaults e outras zonas fora das duas fontes explícitas; não capturar o diretório inteiro. |
| policies/ nesses dois diretórios | Políticas adicionais externas às zonas selecionadas; conteúdo/efeitos por rever. |
| /etc/firewalld/direct.xml e ipsets/ | Outras superfícies de configuração persistente, quando existentes; referência não prova utilização. |

O [contrato de diretórios](https://firewalld.org/documentation/configuration/directories.html)
distingue defaults vendor de overrides /etc. A
[configuração global](https://firewalld.org/documentation/man-pages/firewalld.conf.html)
e as [definições de serviços](https://firewalld.org/documentation/man-pages/firewalld.service.html)
têm responsabilidades próprias. Não editar /usr/lib para substituir políticas:
as atualizações RPM podem repor os ficheiros. A sintaxe e os caminhos convencionais
não identificam quem criou um override concreto, quando foi carregado ou todos
os efeitos do daemon; as referências não são uma lista exaustiva dos inputs.

Na revisão de 22-10-2026, cinco nomes foram derivados dos próprios XML, incluindo
rich rules: dhcpv6-client, samba-client, mdns, ssh e syncthing. As cinco definições
regulares vendor, lidas sem seguir symlinks e com metadados estáveis, coincidiram
com os digests SHA-256 da base RPM local de firewalld 2.4.4-1.fc44.noarch. Não se
exportaram conteúdos ou se adotaram novas fontes/requisitos. A associação/digest
não comprova assinatura do artefacto, instalador histórico ou ausência de overrides.

O acesso aos quatro caminhos /etc selecionados de configuração global, services,
policies e direct.xml estava indisponível porque o diretório não permite travessia
à conta. Não se recolheram regras privadas ou se alteraram permissões. Esses
resultados ficam unknown; não se assume default conforme, diretório vazio, recurso
ausente ou igualdade entre as definições vendor e as carregadas. A comparação
dos próprios XML desejados pelo parser permanece uma prova separada.

Uma consulta posterior à [API D-Bus firewalld](https://firewalld.org/documentation/man-pages/firewalld.dbus.html)
obteve apenas os metadados dos cinco objetos permanentes: getServiceByName e
Properties.Get de path, filename, builtin e default. Todos reportaram a pasta
/usr/lib/firewalld/services, o basename esperado e builtin/default=true.
As consultas foram dirigidas ao mesmo owner único, confirmado antes/depois,
com auto-start e autorização interativa desativados. Não se chamaram getSettings,
set/update/reload ou APIs de workloads; não se recolheram regras ou definições.

Isto confirma a origem reportada naquele modelo permanente, sem elevar a conta
ou presumir acesso aos ficheiros protegidos. Não é uma comparação atómica com o
disco: o daemon pode manter dados anteriores e as consultas são sequenciais.
Não prova ausência de outros ficheiros/overrides, igualdade de bytes carregados,
definições runtime, ruleset ou tráfego. Os objetos são efémeros; não fixar os seus
IDs no Git. Para localizar o objeto atual de SSH, a consulta nativa de leitura é:

```sh
busctl --auto-start=no --allow-interactive-authorization=no --timeout=5 --json=short \
  call org.fedoraproject.FirewallD1 /org/fedoraproject/FirewallD1/config \
  org.fedoraproject.FirewallD1.config getServiceByName s ssh
```

A consulta de Properties.Get deve usar o objeto devolvido e a interface
org.fedoraproject.FirewallD1.config.service, mantendo as mesmas restrições.
Erro/indisponibilidade não significam serviço ausente nem justificam ativá-lo.

### Verificação autenticada dos caminhos selecionados — 23-10-2026

A leitura autorizada dos nove caminhos fixos confirmou que as duas zonas próprias
coincidem com as fontes Git em bytes, tamanho, modo 0644 e ownership root:root.
Não se seguiram symlinks, exportaram conteúdos ou alteraram regras/permissões.
Esta observação fecha o desconhecimento anterior desses atributos dos dois XML;
não acrescenta uma prova de SELinux, atributos estendidos ou tráfego.

direct.xml e os cinco overrides /etc dos serviços acima estavam ausentes nessa
observação. A contagem imediata encontrou zero entradas em services e ipsets,
uma em policies e cinco em zones. Não foram recolhidos nomes ou conteúdos das
entradas adicionais: as suas finalidades e efeitos permanecem por rever.
firewalld.conf tem um tipo diferente de ficheiro regular; a leitura recusou
segui-lo. Não se inferem destino, conteúdo, defaults ou ausência desse recurso.

Os resultados são sequenciais e datados, separados da consulta API anterior.
Não foi feito reload, escrita, contacto com VPNs ou teste na rede ativa.
As regras carregadas, o kill switch e o DNS conservam os seus âmbitos próprios.

Uma leitura suplementar autorizada esclareceu os metadados: firewalld.conf é
um symlink relativo para firewalld-workstation.conf. Este último consta do
cabeçalho firewalld 2.4.4-1.fc44 com digest e flags config/noreplace. Uma leitura
posterior pelo path exato confirmou o hash, root:root 0644 e 4697 bytes, sem
seguir o symlink ou exportar o conteúdo. A igualdade é com o cabeçalho local,
sem prova da assinatura do RPM ou do instalador histórico. O link ghost e o alvo
empacotado têm contratos distintos.
As cinco entradas de zones são os dois XML próprios, dois backups .old e docker.xml;
policies contém docker-forwarding.xml. Só XML regulares foram reduzidos a hashes,
sem exportar regras; backups e alvos de symlinks não foram lidos ou eliminados.

### Integração Docker e objetos firewalld

A [documentação Docker](https://docs.docker.com/engine/network/packet-filtering-firewalls/#integration-with-firewalld)
descreve a criação condicional da zona docker e da policy docker-forwarding quando
firewalld e as opções apropriadas estão ativos. Esse contrato global pertence
ao runtime e à sua integração; não aos Compose ou dados dos projetos.
O catálogo relaciona docker-host com firewalld-platform por may-create-firewalld-objects,
com condição explícita e effective=false. paths firewalld-platform localiza os inputs.

Os nomes/hashes observados não provam o escritor histórico, igualdade com o
contrato upstream, interfaces, regras carregadas ou backend efetivo desta máquina.
As consultas RPM dos dois caminhos ficaram sem acesso; isso não significa ausência
de provider. Não copiar esses outputs para o gestor system, alterar iptables/ip6tables,
apagar regras ou criar outro writer Ansible para os reconciliar. Uma mudança
deliberada exige plano do runtime, backup/recuperação e validação separada da rede.

### Oito opções globais pela CLI

```sh
sysworkspace audit --probe firewalld_configuration --json
```

A sonda está no framework de auditoria existente e no âmbito networking; o
componente firewalld-platform indica este observation_command. Consulta somente
DefaultZone, FirewallBackend, FlushAllOnReload, CleanupOnExit, IPv6_rpfilter2,
StrictForwardPorts, NftablesTableOwner e LogDenied na interface config. São
escalares do modelo API, classificados DYNAMIC, sem estado desejado. As allowlists
do código validam formato/valores suportados, não preferências a reconciliar.

Há no máximo dez chamadas fixas: owner inicial, oito Properties.Get e owner
final, com timeout busctl de 5 s e watchdog do executor existente. Os pedidos
vão ao owner único, sem auto-start, autorização interativa ou sudo. Respostas
acima de 8 KiB ou com tipo/formato/valor desconhecido ficam unknown, sem erros
brutos. Sucessos de outras propriedades permanecem visíveis; mudança/falha na
revalidação do owner invalida todos os valores. Não há fallback, GetAll, leitura
de ficheiros privados, publicação automática no Git ou reconciliação.

available=true só confirma que há um relatório; complete_in_supported_scope
cobre as oito leituras suportadas com owner estável, não toda a política. A
automação deve consultar esses campos e o status de cada propriedade. O código
de saída da auditoria, como nas outras sondas, não certifica completude.
O relatório local é observação datada; ausência de acesso e falha do serviço não
significam política em falta. Não se criam timers ou custos de monitorização.

Na consulta nativa de 22-10-2026, as oito leituras passaram:

| Propriedade da API | Valor observado |
| --- | --- |
| DefaultZone | FedoraWorkstation |
| FirewallBackend | nftables |
| FlushAllOnReload | yes |
| CleanupOnExit | yes |
| IPv6_rpfilter2 | loose |
| StrictForwardPorts | no |
| NftablesTableOwner | yes |
| LogDenied | off |

O getter runtime getDefaultZone também devolveu FedoraWorkstation na consulta
exploratória separada; não é parte desta sonda de oito propriedades. O valor
StrictForwardPorts=no deve ser entendido no contrato nativo de integração DNAT
com outros runtimes, não como prova de exposição de um container concreto.
Não foram contactadas APIs Docker/Podman/guests. Estes valores não provam os
bytes em /etc, que o backend ativo coincide com o configurado, o ruleset completo,
proteção VPN/DNS/IPv6 ou os efeitos de um futuro reload.

### Associação RPM e conteúdo gerado

Na consulta de metadados de 22-10-2026, /etc/firewalld/firewalld.conf pertence
a firewalld 2.4.4-1.fc44.noarch com flags cng: config, noreplace e ghost.
O cabeçalho não contém digest desse ficheiro e FILEVERIFYFLAGS não habilita todas
as verificações. A [semântica RPM](https://rpm.org/docs/6.0.x/manual/spec.html#ghost)
de ghost distingue associação/atributos de conteúdo incluído no pacote;
as flags de verificação também podem excluir propriedades. Um rpm -V sem
diferenças não provaria que este conteúdo coincide com um default distribuído.
O caso difere dos nove inputs libvirt verificados com digest e flags completos.

A [implementação firewalld 2.4.4](https://raw.githubusercontent.com/firewalld/firewalld/v2.4.4/src/firewall/core/io/firewalld_conf.py)
dispõe de escrita do ficheiro por temporário, preservação .old e modo 0600.
É uma capacidade do software, sem atribuição do criador histórico ou prova de
que foi usada nesta máquina. Preservar interfaces/administração nativas como
responsáveis externos até uma seleção explícita de opções e escritor único.
Não copiar defaults ou adicionar outra fonte Ansible/Python para o mesmo recurso.

Esta consulta não leu o ficheiro protegido, pediu nova autenticação ou executou
o parser/escritor. O conteúdo em disco continua unknown; as oito propriedades
API acima mantêm o seu âmbito de modelo permanente, separado de bytes e runtime.
Recuperação exige backup revisto e atributos/SELinux antes de qualquer mudança;
reinstalar o RPM ou recuperar metadados não reconstrói automaticamente esse conteúdo.

## Ensaio descartável das duas zonas

```sh
sysworkspace test --environment vm --scenario firewall-zones --json
# Depois de rever/stage e validar o índice; só a VM é alterada:
sysworkspace test --environment vm --scenario firewall-zones --execute --fetch
```

O [cenário VM](../../automation/testing/VM.md#cenário-firewall-zones) deriva apenas
os dois XML e o reload já declarados, conservando o motor system e os seus
journals. Não aplica os restantes recursos do grupo network. O bundle assinado
de seis pré-requisitos é exclusivo da fixture; DNF protege a baseline do guest.
O firewalld 2.4.0 da release Fedora 44 de teste é distinto do 2.4.4 observado no host.

Os listeners/clientes sintéticos e veth/netns ficam inteiramente no guest:
TCP/UDP 8767 nas duas famílias devem ser bloqueados; SSH e Syncthing TCP devem
ser aceites na LAN IPv4 e recusados fora desse âmbito, com a exceção SSH da zona
tailscale. A interface de teste tailscale0 é veth, sem chave, túnel ou peers reais.
Controlos positivos na zona public antes/depois confirmam que listeners e caminhos
funcionam. Os ports/assignments runtime são descartados por reload e as interfaces
removidas no fim; não se acrescentam fontes desejadas ou outro escritor à estação.

Os três arranques exercitam persistência, rollback e uma publicação parcial
consumida por reboot antes do reload. Recover deve repor ficheiros/defaults e
reaplicar esse reload pendente. A baseline RPM é recuperada separadamente por DNF,
sem remover pacotes preexistentes; falhas preservam estado para revisão.
Não prova a política VPN/kill switch, DNS/fugas, regras externas, encaminhamento,
Syncthing UDP ou o tráfego real da estação. A configuração nativa permanece intacta.

Em 22-10-2026, a fonte 09c51e02f0c5a001933c8df7afb53b8abddf4c95 passou os
três arranques/dois reboots, com SELinux enforcing. Os quatro checks e os testes
de tráfego/controlos passaram; o XML parcial foi consumido pelo arranque e recover
reaplicou o reload pendente, restaurando defaults em disco/runtime. As tabelas nft
voltaram ao conjunto inicial vazio e os seis RPMs acrescentados foram removidos,
preservando a baseline preexistente. A regressão authentication com o helper
partilhado também passou três arranques. Não houve alteração no anfitrião.
[Resultados e limites](../../docs/VALIDATION.md#firewall-real-na-vm-e-bundles-partilhados--22-10-2026).

## Consultar e alterar

```sh
sysworkspace inspect firewall --json
sysworkspace paths firewall --json
sysworkspace drift --component firewall --system-group network --json
sysworkspace plan --layer system --system-group network --json
# Executa o plano e os validadores; não aplica nem pede sudo:
sysworkspace plan --layer system --system-group network
python3 -m unittest discover -s tests -p test_firewalld_preflight.py
```

A prévia JSON só mostra o encaminhamento. O plano normal também compara os
outros ficheiros/ações do grupo network; não é uma seleção exclusiva de firewall.
Erros de leitura dos destinos continuam ROOT?/unknown, sem concluir ausência.
O drift existente compara as zonas permanent/runtime derivando a expectativa
dos XML e omite interfaces dinâmicas não declaradas no âmbito runtime.
[Contrato do drift](README.md#verificação-das-políticas-próprias).

Editar os XML autoritativos, rever a LAN, os consumidores e o plano completo do
grupo antes de qualquer aplicação crítica. Não copiar dumps nft ou perfis VPN
para os XML, nem promover o estado runtime com runtime-to-permanent durante a
auditoria. O reload previsto no grupo network afeta o firewalld carregado e tem
de ser revisto em conjunto com a conectividade e os outros gestores da máquina.

## Validador oficial em sandbox

Plan e preflight usam a mesma função verify_firewalld_zones de
[system_root.py](../../scripts/system_root.py), sem imports privilegiados do
repositório. O lote contém apenas os XML selecionados para a transação; não lê
as zonas ou serviços privados instalados em /etc/firewalld. O
[firewall-offline-cmd --check-config](https://firewalld.org/documentation/man-pages/firewall-offline-cmd.html)
valida XML e semântica, incluindo referências às definições vendor de serviços.
Não reimplementamos o parser firewalld.

O processo corre num namespace Bubblewrap novo com rede/PID/IPC/mount isolados,
ambiente limpo, capabilities retiradas, /usr e candidato read-only. /tmp e /run
são privados; não há HOME, sockets ou bus da estação. A única entrada adicional
de /etc é a tabela pública /etc/protocols, necessária para resolver os nomes de
protocolos dos serviços vendor. --uid/--gid 0 identificam root dentro do namespace
e permitem usar o cliente offline sem sudo no plano; não concedem root no anfitrião.
Há uma firewalld.conf sintética DefaultZone=public só para o parser. Não é uma
fonte desejada, nem consulta ou altera o default da máquina.

Máximo de 32 zonas, 1 MiB por XML, 4 MiB no lote e timeout de 30 s. Nomes de
zona seguem o [limite nativo de 17 caracteres](https://firewalld.org/documentation/man-pages/firewalld.zone.html); XML inválido, DTD, entidades e NUL
são recusados antes de executar o parser. Cópias temporárias têm modo 0600 em
diretório 0700 e são removidas; o relatório não reproduz regras ou erros brutos.
Rejeição, ferramenta/namespace indisponível ou timeout bloqueiam a transação
inteira antes dos destinos e backups. Não há fallback fora da sandbox.

Bubblewrap passa a requisito explícito de packages/gestao; firewalld já pertence
a desktop-base. Não houve instalação de pacotes na estação. A versão bubblewrap
registada em installed tem observação própria de 22-10-2026; não renova a data
dos restantes RPMs ou garante que aquela versão estará disponível no futuro.

O validador usa as definições vendor atualmente instaladas. Serviços/policies
privados adicionais não são incorporados; uma referência que dependa deles pode
ser rejeitada até haver um contrato explícito. Aceitação não prova a semântica
de todos os overrides da estação, ruleset nft compilado, comportamento de pacotes,
atribuição de interfaces, conectividade, VPN, DNS ou ausência de fugas. O cliente
offline não é executado sobre a configuração ativa, mesmo com firewalld a correr.

## Recuperar e evidência

Conservam-se backups, locks, journals e rollback/recover do
[gestor system](../../docs/SYSTEM.md#apply-transação). A nova validação só impede
novas escritas: não é executada para bloquear a recuperação de um backup antigo.
Uma edição posterior continua protegida pelo estado kept e requer revisão.
Reposição de XML/reload não recupera sessões de rede, estado privado das VPNs
ou políticas pertencentes a outros daemons. Rever os
[procedimentos de recuperação](../../docs/RECOVERY.md) antes da adoção nativa.

O ensaio nativo Fedora 44 aceitou as duas fontes e recusou serviço inexistente,
porta fora do intervalo e a mesma interface explícita em duas zonas. Os testes
temporários também verificam bloqueio de toda a transação, falta de ferramenta,
timeout, limites, isolamento, backup 0600, rollback e interrupção/recover.
Não houve reload, escrita /etc ou alteração de regras da estação. Esta é uma
prova do candidato/parser e do contrato transacional simulado, sem ensaio do
firewall carregado na VM ou tráfego real.
