# Proton VPN, Tailscale e políticas externas

Este documento relaciona a configuração revista com os mecanismos externos. A
fonte das duas regras IPv4 próprias continua no [contrato de routing](ROUTING.md).
`inspect protonvpn`, `inspect routing`, `paths` e `dependencies` localizam os
destinos e gestores; não declaram o conteúdo completo das VPNs como gerido.

## Responsabilidades e fontes

| Recurso | Fonte / escritor | Alterar, validar e recuperar |
| --- | --- | --- |
| Preferências Proton selecionadas | `home/.config/Proton/VPN/`, mapeado em files.json; app e gestor HOME por campos | Rever o fragmento/plan HOME e aplicar só os alvos pretendidos; backup/rollback HOME. Contas e outros campos permanecem privados. |
| Integração IPv4 Tailscale/Proton | helper, serviço e dispatcher deste domínio; system.py | Plan do grupo network e testes; aplicação crítica exige autorização. Journals e limites em [RECOVERY](../../docs/RECOVERY.md). |
| Rotas, ligações NM e interfaces VPN | aplicações/NetworkManager; DYNAMIC/EXTERNAL | Consultas de leitura; não copiar perfis autenticados nem promover rotas transitórias a intenção. Recuperação pela aplicação responsável e procedimento revisto para a versão instalada. |
| Kill switch e proteção IPv6 | backend escolhido pela Proton; EXTERNAL | A presença de uma preferência, unidade, interface ou tabela isolada não prova proteção. Validar código/versão e políticas efetivas; não desativar na estação como teste. |
| Regras Tailscale e firewall de workloads | respetivos daemons/projetos | Não alterar netfilter-mode, firewall-mode ou recursos dos projetos durante inventário. Os seus estados não são requisitos sysworkspace. |

## Backends encontrados no RPM instalado

Em 21-10-2026, `python3-proton-vpn-api-core` reportou versão
0:5.8.7-1.fc44.x86_64. O RPM atribuiu-lhe os módulos abaixo, a ativação D-Bus
me.proton.vpn.kill_switch e a unidade proton-vpn-kill-switch-boot.service.
`rpm -V` terminou sem diferenças reportadas. Isso compara com a base RPM local;
não prova a origem histórica, a autenticidade do artefacto remoto, disponibilidade
futura ou igualdade com uma tag upstream. A leitura online dessa tag não foi
obtida nesta revisão. Não se importou nem executou o código da aplicação.

| Implementação encontrada | Comportamento expresso no código instalado | Limite da evidência |
| --- | --- | --- |
| `proton/vpn/backend/networkmanager/killswitch/default/nmkillswitch.py` | variante genérica NM solicita ligações full/routed ao handler; prioridade de implementação 100 | O validador tem dependências/condições próprias; não foi executado para descobrir capacidades e não confirma a variante ativa. |
| `proton/vpn/backend/networkmanager/killswitch/wireguard/wgkillswitch.py` e handler | solicita ligações NM dummy, com rotas/DNS de bloqueio; suporta WireGuard e protocolos protun | A existência do código e de uma interface com nome esperado não confirma a seleção ativa ou todas as políticas. |
| `proton/vpn/backend/firewall_kill_switch/fwks.py` | pede regras a um serviço D-Bus privilegiado; o validador exige protocolo suportado, feature flag explícita e serviço disponível | É uma alternativa condicional na versão instalada, não uma declaração de que esteja ativa ou seja a implementação padrão noutras versões. |
| `proton-vpn-kill-switch-boot.service` | oneshot executa `/usr/libexec/proton-vpn-kill-switch-service --apply-boot-rules`; ordena antes de network-pre.target | A instalação não exige ativação. A unidade estava disabled/inactive na consulta; isso não prova ausência de regras previamente aplicadas. |
| `me.proton.vpn.kill_switch.service` em dbus-1/system-services | ativa o helper root por D-Bus; não declara SystemdService | Não chamar métodos da API como diagnóstico: podem ativar/aplicar políticas. NameHasOwner no daemon D-Bus, sem auto-start, apenas informa se há owner naquele instante. |

Consultar os caminhos da versão atual através do RPM, sem fixar uma versão Python:

```sh
rpm -ql python3-proton-vpn-api-core
rpm -V python3-proton-vpn-api-core
rpm -qf /usr/share/dbus-1/system-services/me.proton.vpn.kill_switch.service
systemctl show proton-vpn-kill-switch-boot.service --property=LoadState,ActiveState,UnitFileState
```

O NameHasOwner observado foi false. Não se interpreta isso como kill switch
desligado: um backend NM pode existir, e regras de kernel podem sobreviver ao
processo que as instalou. A leitura direta nft -j list ruleset ficou indisponível
via sudo -n. Foi então reutilizado o exportador netmap-dump instalado, após confirmar
helper/unidade coincidentes com o Git, ownership root, alias de diretório Fedora
e drop-in global limitado a timeouts. A chamada sem autenticação interativa
terminou com sucesso e atualizou apenas o diagnóstico em /run/netmap. O export
registou oito tabelas nftables, com data própria; a leitura confirmou o status
inalterado antes/depois. É um snapshot datado, não uma avaliação de pacotes nem
prova atómica do estado atual. Contagens de linhas do parser textual são estimativas,
não número exato de regras nem atribuição comprovada de proprietário.
A versão backend ativa e a política completa
mantêm revisão explícita. Não se alteraram environment, unidades, ligações ou regras.

Quando a política local permitir esse diagnóstico existente:

```sh
systemctl start --no-ask-password netmap-dump.service
```

Uma recusa mantém o diagnóstico indisponível; não alterar Polkit/sudo para a
contornar. Validar timestamp e código de cada fonte antes de usar o export. Não
versionar nft.txt, wg.txt, ss.txt ou dumps; contêm detalhes privados de rede e
processos. O inventário Git mantém apenas metadados selecionados e revistos.

## Consultar decisões IPv4 e IPv6

```sh
sysworkspace audit --probe routing_decisions --json
sysworkspace audit --domain networking --output local/network-audit.json --json
```

A sonda usa os quatro destinos/marcas já definidos em rede.PROBES, através de
ip route get. Consulta também o tipo de interface reportado pelo kernel, sem
inferir o proprietário pelo nome. Omite endereços devolvidos, gateway, UID e
peers. Uma tabela/tipo omitidos não são inventados; falha/resultado não suportado
fica indisponível, incluindo pesquisas negativas que não devolvem JSON utilizável.
`complete_in_supported_scope` cobre essas leituras, não a segurança integral.
As consultas sequenciais podem observar momentos diferentes de uma transição.

Na leitura desta revisão, IPv4 normal/marcado escolheu proton0/tabela245447468 e
IPv6 normal/marcado escolheu pvpnksintrf1. Esse snapshot não declara intenção
de bloquear IPv6 para sempre e não comprova tráfego, firewall ou túnel. As duas
regras próprias são apenas IPv4; não criar regras IPv6 por analogia durante a
auditoria. Ensaios usam o [namespace da VM](../../automation/testing/VM.md#cenário-network-routing),
sem desligar VPNs, enviar tráfego externo ou usar identidades do anfitrião.

## Contratos upstream e desconhecidos

A documentação Proton explica a finalidade do
[advanced kill switch](https://protonvpn.com/support/advanced-kill-switch) e a
[opção IPv6](https://protonvpn.com/support/prevent-ipv6-vpn-leaks); não substitui
a inspeção da versão/backend instalado. O [repositório indicado pelo RPM](https://github.com/ProtonVPN/proton-vpn-api-core)
é referência de origem, sem prova de que uma revisão específica seja a instalada.

Tailscale distingue [modo netfilter](https://tailscale.com/docs/reference/netfilter-modes)
de [backend iptables/nftables](https://tailscale.com/docs/features/firewall-mode).
A filtragem interna da tailnet tem âmbito próprio. Não se atribuem regras de
outros runtimes à Proton nem se infere proteção integral de uma zona firewalld.
Continuam por provar a política efetiva completa, perda de VPN em isolamento com
os clientes reais, DNS/IPv6 de todos os fluxos e coexistência entre versões.
