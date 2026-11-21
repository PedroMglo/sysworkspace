# Rede

[Perda de Internet com Proton em 25-10](../../docs/reviews/2026-10-25-dock-session-vpn.md):
falhas do agente e handshake confirmadas, sem causa atribuída automaticamente
às regras Tailscale/DNS. Serviço ativo não prova conectividade; ensaio de VPN
exige janela acordada e preservação das políticas de proteção.

Este domínio reúne as fontes privilegiadas de rede em `files/`. Os caminhos
abaixo de `files/` correspondem aos destinos Linux; o campo `source` de
`manifests/system.json` é o mapeamento autoritativo. O gestor é `system.py`.
Preferências HOME da app Proton e o painel `rede` ficam em `home/` deste domínio e usam o mesmo mapa de deployment;
`./sysworkspace inspect protonvpn` localiza-as, sem criar uma segunda cópia.

[Mapa e diagnóstico](DIAGNOSTICS.md) reúne o exportador, Polkit, ferramenta rede,
timer e serviços, com fontes, relações de chamada e procedimentos. A consulta
`inspect netmap` não executa o diagnóstico nem altera políticas de rede.

| Componente | Finalidade / origem | Validação |
| --- | --- | --- |
| `files/usr/local/sbin/proton-tailscale-routing` | regras 5190/5200, tráfego marcado Tailscale, tabela Proton 245447468 | validador de `rede` reutilizado pelo drift central; testes com `ip` simulado |
| serviço e dispatcher NM em `files/etc/` | reaplicar a integração no arranque e eventos NM | ordenação no unit file e testes de idempotência |
| `files/etc/firewalld/zones/` | zonas persistentes FedoraWorkstation e tailscale | parser oficial isolado em plan/preflight; comparar política permanente/carregada; erro de acesso continua unknown |
| `files/etc/systemd/resolved.conf.d/` | LLMNR desligado | comparação da fonte e propriedade global carregada no resolved; servidores/domínios são dinâmicos |
| drop-in Cockpit | socket em localhost | listeners configurados no systemd comparados com a fonte; não prova alcance de rede |
| netmap-dump, unidade e polkit | diagnóstico de rede já existente | testes de rede; não recolher dumps no Git |
| override de repositórios DNF | exclusões revistas dos providers | plano do gestor; origens de pacotes em `domains/packages/` |

O script de integração usa flock próprio. Para sockets marcados `0x80000/0xff0000`,
a regra 5190 tenta rotas não-default em main; 5200 usa a tabela Proton. Não remove
regras do kill switch. `Before=tailscaled` é ordenação, `Wants=NetworkManager`
é uma relação declarada. A dependência efetiva de DNS/firewall de todas as versões
da Proton não está modelada: desconhecida até revisão específica.
[Contrato de routing, caminhos, escritores e recuperação](ROUTING.md) reúne os
detalhes desta integração e os limites das duas regras próprias.
[Backends VPN e fronteiras de responsabilidade](VPN.md) relaciona o código RPM,
a unidade de boot e as consultas de routing, sem adotar o estado externo.
[DNS](DNS.md) reúne o input declarado, os escritores runtime/privados e a
prova isolada de root/split domains com resolved/dnsmasq nativos.
[Contrato firewall](FIREWALL.md) reúne fontes, escritores, validador oficial,
limites e recuperação das duas zonas, sem operar sobre o ruleset ativo.

```sh
./sysworkspace inspect routing
./sysworkspace dependencies routing --mermaid
./sysworkspace audit --output local/network-audit.json
./sysworkspace audit --domain networking --output local/network-domain.json --json
./sysworkspace audit --probe routing_decisions --json
./sysworkspace audit --probe firewalld_configuration --json
./sysworkspace drift --grupo rede --system-group network --component routing
./sysworkspace plan --layer system --system-group network
```

Alterar a fonte, rever o plano, validar testes e obter autorização antes de aplicar
mudanças críticas. As diferenças ROOT? pedem leitura autorizada; não significam
ficheiro ausente. Recuperação: [procedimento](../../docs/RECOVERY.md).
Perfis NM, estado Tailscale e contas Proton são privados. Rotas, interfaces VPN,
DNS negociado e nftables dos runtimes são DYNAMIC/EXTERNAL, sem captura de segredos.
A migração física está descrita no [ADR](../../docs/adr/0001-domain-management.md).

O [cenário VM network](../../automation/testing/VM.md#grupo-network-completo-com-serviços-nativos)
passou os onze ficheiros/ações com serviços nativos e três boots: sete checks,
listeners kernel limitados a loopback, dispatcher invocado explicitamente,
netmap sem exportação dos payloads, tráfego sintético, idempotência, rollback e
recover. O procedimento de recuperação de uma instalação nova inclui parar os
consumidores explícitos antes de remover unidades/execs; enable define o arranque,
sem start imediato ou paragem automática posterior. [Resultados e limites](../../docs/VALIDATION.md#onze-ficheiros-de-rede-e-serviços-nativos--23-10-2026).
VPN autenticada/kill switch real, sessão Cockpit e autorização Polkit local/ativa
permanecem fora da prova; não executar o ensaio na rede da estação.

## Verificação das políticas próprias

```sh
./sysworkspace list checks
./sysworkspace inspect check:routing
./sysworkspace drift --component check:routing --system-group network --check --json
./sysworkspace drift --component firewall --system-group network --json
./sysworkspace drift --component cockpit --system-group network --json
./sysworkspace drift --component check:resolved:llmnr --system-group network --check --json
```

O catálogo gera sete verificações a partir das fontes já declaradas: regras
IPv4 próprias, duas zonas em modo permanent/runtime, listeners Cockpit e LLMNR
global carregado. Não há
um segundo manifesto com cópias dessas políticas. O adaptador
[network_checks.py](../../scripts/workstation_core/network_checks.py) reutiliza
`rede.validate_integration` e confirma que os seus valores correspondem aos
comandos da fonte privilegiada. Nunca chama `rede.collect`, aplica routing,
atualiza netmap, reinicia serviços ou pede sudo/autenticação.

Zonas comparam serviços, portas, target, rich rules e outros campos suportados.
No runtime, interfaces físicas/VPN geridas pelo NM ficam fora da comparação;
uma interface explícita, como tailscale0, só exige a atribuição quando está presente.
No permanente, as interfaces explícitas fazem parte da política. Rich rules não
revistas e erros brutos não são exportados: o relatório usa hashes e nomes dos
campos divergentes. XML com DTD/entities é recusado; novos tipos de regra/campos
precisam de extensão explícita do adaptador, sem um falso resultado limpo.

Cada linha indica `comparison_scope`: persistent-policy, runtime-zone,
owned-kernel-rules ou effective-unit. `summary.drift` conserva o total; os campos
`persistent_drift` e `runtime_differences` separam esses casos. Diferença no
runtime não prova alteração do ficheiro persistente, nem autoriza reload/apply.
Os listeners são configuração efetiva do socket, sem teste de acesso remoto.
LLMNR é comparado com o valor derivado de 10-no-llmnr.conf através da propriedade
Manager.LLMNR na interface D-Bus documentada do resolved. A chamada Properties.Get
tem auto-start e autorização interativa desativados; não inicia o serviço parado,
não resolve nomes nem altera a configuração. Serviço/bus indisponível ou formato
não suportado é unknown. Uma divergência do valor carregado tem âmbito
effective-resolver-global e conta como diferença runtime; não prova que o ficheiro
persistente mudou nem autoriza restart. Quando o global é no, o resolved desliga
LLMNR mesmo com configurações por link permissivas; não é uma garantia sobre outros
resolvers da máquina. Novas opções no input exigem extensão revista do adaptador.
Nenhum destes checks comprova todas as políticas nftables, kill switch, serviços
referidos por nome, DNS negociado ou conectividade ponta a ponta.
O verificador de regras inclui conflitos potenciais entre as duas prioridades
próprias; só isenta a regra padrão local na prioridade zero. O cenário explícito
VM network-routing usa o instalador real em rede sintética para verificar o
fall-through e a dependência do kill switch externo. [Âmbito](ROUTING.md).

Para relações efetivas dos serviços, usar `dependencies tailscale --live` ou
`dependencies routing --live --reverse`. O grafo declarado mantém-se separado do
snapshot do systemd; os [contratos de serviços](../services/README.md#dependências-efetivas)
explicam aliases, cache, unidades não carregadas e a leitura limitada a um nível.

`dependencies service:user:rede-vigiar.service --reverse` mostra também o timer
de dez minutos como origem de trigger, derivado da fonte declarada. Acrescentar
--live consulta a relação carregada no systemd, sem iniciar unidades. A ligação
não declara enablement independente do serviço. O contrato de
[ativação por timer](../services/README.md#quem-pode-ativar-um-serviço-por-timer)
distingue default da fonte base, Unit= e overrides carregados.
As [decisões administrativas dos dois serviços de diagnóstico](DIAGNOSTICS.md#responsabilidade-de-ativação-pelos-pedidos-declarados--24-10-2026)
identificam os requesters e fontes já geridos, sem acrescentar enablement,
autorização ou ações de execução.

Testes: [test_network_checks.py](../../tests/test_network_checks.py), mais os
testes existentes de rede/drift. Só fixtures/mocks alteram regras ou simulações.
O ensaio live de leitura em 20-10-2026 passou os seis; o resultado privado fica
em local/network-checks-live.json e não é promovido a estado desejado.

O diagnóstico rede calcula a seleção DNS genérica para nomes que não correspondem
a domínios mais específicos: domínios raiz (~.) prevalecem sobre DefaultRoute e
servidores globais sem domínio correspondente; empates selecionam todos os scopes.
Na ausência de raiz, consulta os links DefaultRoute e o scope global. Não infere
que ausência de upstream explícito impede resolver: pode existir fallback. Os
domínios mais específicos, caches e aplicações que contornam o resolved ficam
fora dessa conclusão. O relatório não chama isso de teste de fugas. As rotas
IPv4/IPv6 consultadas também indicam o âmbito de um destino, sem enviar tráfego
ou comprovar o firewall. Alterar o diagnóstico não altera o helper de routing.

Contratos upstream: [firewall-cmd e permanent/runtime](https://firewalld.org/documentation/man-pages/firewall-cmd.html),
[ip rule](https://man7.org/linux/man-pages/man8/ip-rule.8.html),
[systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html)
e [handlers XML Expat](https://docs.python.org/3/library/pyexpat.html).
Resolver: [propriedades D-Bus](https://www.freedesktop.org/software/systemd/man/257/org.freedesktop.resolve1.html),
[LLMNR global/per-link](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html),
[seleção de rotas DNS](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html)
e [opções busctl](https://www.freedesktop.org/software/systemd/man/latest/busctl.html).

`audit --domain` reutiliza domain_observations do catálogo. `--probe` seleciona
nomes exatos da allowlist, pode repetir-se e é exclusivo com --domain. Seleções
vazias/desconhecidas falham antes de executar sondas. Sem filtro mantém a auditoria
completa. O resultado selected_probes explicita o âmbito; disponível não significa
que uma observação parcial esteja completa. A sonda routing_decisions preserva
sucessos por família e complete_in_supported_scope=false quando falta leitura de
rota/interface. É DYNAMIC, sem desejado, reconciliação, sudo, novo daemon ou polling.

## Casa inteligente

`sysworkspace home` integra inventário, arquitetura e diagnóstico doméstico.
[Operação, laboratório e limites](HOUSEHOLD.md). Os prefixos são candidatos;
workloads e dados Home Assistant permanecem no projeto próprio.
