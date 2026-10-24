# DNS: fontes, runtime e recuperação

O componente dns reúne o input LLMNR declarado, o serviço systemd-resolved e o
seu verificador. Não representa todos os resolvers, perfis de rede ou clientes
da máquina. A configuração de servidores/domínios recebida por DHCP, VPNs e
NetworkManager permanece dinâmica ou externa; não é promovida a estado desejado.

## Onde alterar e quem gere

| Recurso | Autoridade e responsabilidade |
| --- | --- |
| 10-no-llmnr.conf em /etc/systemd/resolved.conf.d/ | Source deste domínio em files/, mapeamento único em manifests/system.json, gestor system; controla apenas a opção declarada. |
| Manager.LLMNR carregado | Propriedade D-Bus observada; check:resolved:llmnr deriva o esperado do source, sem segunda cópia do valor. |
| Servidores, domínios e DefaultRoute por link | Clientes/gestores de rede e resolved; são runtime, não ficheiros a copiar para Git. Preferir os inputs do gestor responsável antes de alterar um valor por resolvectl. |
| /etc/resolv.conf | Input/link cuja modalidade efetiva precisa de consulta; não forçar um destino ou symlink sem rever consumidores. |
| Perfis NetworkManager e estado autenticado Proton/Tailscale | Gestão privada dos clientes; restauração exige o procedimento seguro da VPN/conta. Não capturar perfis, tokens ou ficheiros recursivamente. |
| DNS de aplicações, browsers e containers | Pode seguir caminhos próprios; não inferir uso exclusivo do resolved pelo estado global. Workloads conservam o seu projeto. |

```sh
sysworkspace inspect dns --json
sysworkspace paths dns --json
sysworkspace dependencies dns --json
sysworkspace drift --component dns --system-group network --check --json
sysworkspace drift --component check:resolved:llmnr --system-group network --check --json
```

Paths resolve a origem autoritativa do input. O drift distingue bytes persistentes
do valor global carregado; erro de acesso continua unknown. A leitura D-Bus do
check tem auto-start e autorização interativa desativados, sem resolver nomes ou
iniciar o serviço. Um resultado conforme não demonstra ausência de fugas.

O diagnóstico rede usa o [contrato de seleção do resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html):
domínios de routing mais específicos prevalecem para o nome correspondente. Para
nomes fora desses domínios, generic_dns_links distingue root domains de
DefaultRoute/servidores globais e conserva empates. É análise de configuração,
sem consulta DNS; não atribui um vencedor histórico nem cobre clientes que a contornem.

## Alteração e recuperação

Editar apenas a origem selecionada, rever consumidores, precedência e plano antes
de instalar. O grupo system network tem outros recursos críticos: não o aplicar
integralmente só para ajustar DNS. A pré-visualização JSON mostra comandos, não
efeitos. A adoção exige plano revisto, backup, acesso de recuperação e seleção
compatível com os gestores existentes; não executar restart/reload durante auditoria.

O [rollback system](../../docs/RECOVERY.md) recupera apenas a sua transação de
ficheiros/ações. Restaurar o input não recompõe automaticamente configurações
runtime, perfis privados, DHCP ou autenticações. resolvectl revert afeta todo o
estado por link e não constitui rollback geral da estação; não o usar na rede
ativa para testar este procedimento. Recuperar os inputs privados pelo gestor
responsável e validar os efeitos autorizados, com conectividade de recuperação.

## Validação nativa isolada

```sh
sysworkspace test --environment vm --scenario network-dns --json
# Depois de rever/stage e validar o índice; apenas o guest é alterado:
sysworkspace test --environment vm --scenario network-dns --execute --fetch
```

O [cenário e os limites](../../automation/testing/VM.md#cenário-network-dns) usam
resolved e dnsmasq nativos com servidores/nomes sintéticos. Não se implementa
um protocolo DNS próprio nem se instala dnsmasq no anfitrião. A prova passou em
23-10-2026: domínios root/split, A/AAAA, transporte DNS por IPv6 e a seleção genérica
do diagnóstico. Os estados DNS/links anteriores e o inventário RPM do guest foram
repostos. No controlo reforçado, retirou-se também o endereço IPv4 do peer antes
de resolver um registo A através do servidor IPv6. O registo contém um endereço
IPv4 como dado; a família do transporte para o servidor é uma verificação distinta.
Os fixtures, pacotes acrescentados e ficheiros locais de credenciais de controlo
foram removidos. A VM foi desligada; overlay e logs privados permanecem para
inspeção até à limpeza explícita do ensaio. Não prova a restauração de todos os efeitos de
scriptlets RPM, DNSSEC/TLS, VPNs reais, persistência após reboot ou ausência de fugas.
