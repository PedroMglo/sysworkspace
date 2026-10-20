# Rede

Este domínio reúne as fontes privilegiadas de rede em `files/`. Os caminhos
abaixo de `files/` correspondem aos destinos Linux; o campo `source` de
`manifests/system.json` é o mapeamento autoritativo. O gestor é `system.py`.
Preferências HOME da app Proton e o painel `rede` ficam em `home/` deste domínio e usam o mesmo mapa de deployment;
`./sysworkspace inspect protonvpn` localiza-as, sem criar uma segunda cópia.

| Componente | Finalidade / origem | Validação |
| --- | --- | --- |
| `files/usr/local/sbin/proton-tailscale-routing` | regras 5190/5200, tráfego marcado Tailscale, tabela Proton 245447468 | validador de `rede` reutilizado pelo drift central; testes com `ip` simulado |
| serviço e dispatcher NM em `files/etc/` | reaplicar a integração no arranque e eventos NM | ordenação no unit file e testes de idempotência |
| `files/etc/firewalld/zones/` | zonas persistentes FedoraWorkstation e tailscale | comparar XML e política permanente/carregada via consultas firewalld; erro de acesso continua unknown |
| `files/etc/systemd/resolved.conf.d/` | LLMNR desligado | comparação da fonte; DNS runtime é dinâmico |
| drop-in Cockpit | socket em localhost | listeners configurados no systemd comparados com a fonte; não prova alcance de rede |
| netmap-dump, unidade e polkit | diagnóstico de rede já existente | testes de rede; não recolher dumps no Git |
| override de repositórios DNF | exclusões revistas dos providers | plano do gestor; origens de pacotes em `domains/packages/` |

O script de integração usa flock próprio. Para sockets marcados `0x80000/0xff0000`,
a regra 5190 tenta rotas não-default em main; 5200 usa a tabela Proton. Não remove
regras do kill switch. `Before=tailscaled` é ordenação, `Wants=NetworkManager`
é uma relação declarada. A dependência efetiva de DNS/firewall de todas as versões
da Proton não está modelada: desconhecida até revisão específica.

```sh
./sysworkspace inspect routing
./sysworkspace dependencies routing --mermaid
./sysworkspace audit --output local/network-audit.json
./sysworkspace drift --grupo rede --system-group network --component routing
./sysworkspace plan --layer system --system-group network
```

Alterar a fonte, rever o plano, validar testes e obter autorização antes de aplicar
mudanças críticas. As diferenças ROOT? pedem leitura autorizada; não significam
ficheiro ausente. Recuperação: [procedimento](../../docs/RECOVERY.md).
Perfis NM, estado Tailscale e contas Proton são privados. Rotas, interfaces VPN,
DNS negociado e nftables dos runtimes são DYNAMIC/EXTERNAL, sem captura de segredos.
A migração física está descrita no [ADR](../../docs/adr/0001-domain-management.md).

## Verificação das políticas próprias

```sh
./sysworkspace list checks
./sysworkspace inspect check:routing
./sysworkspace drift --component check:routing --system-group network --check --json
./sysworkspace drift --component firewall --system-group network --json
./sysworkspace drift --component cockpit --system-group network --json
```

O catálogo gera seis verificações a partir das fontes já declaradas: regras
IPv4 próprias, duas zonas em modo permanent/runtime e listeners Cockpit. Não há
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
Nenhum destes checks comprova todas as políticas nftables, kill switch, serviços
referidos por nome, DNS negociado ou conectividade ponta a ponta.

Para relações efetivas dos serviços, usar `dependencies tailscale --live` ou
`dependencies routing --live --reverse`. O grafo declarado mantém-se separado do
snapshot do systemd; os [contratos de serviços](../services/README.md#dependências-efetivas)
explicam aliases, cache, unidades não carregadas e a leitura limitada a um nível.

Testes: [test_network_checks.py](../../tests/test_network_checks.py), mais os
testes existentes de rede/drift. Só fixtures/mocks alteram regras ou simulações.
O ensaio live de leitura em 20-10-2026 passou os seis; o resultado privado fica
em local/network-checks-live.json e não é promovido a estado desejado.

Contratos upstream: [firewall-cmd e permanent/runtime](https://firewalld.org/documentation/man-pages/firewall-cmd.html),
[ip rule](https://man7.org/linux/man-pages/man8/ip-rule.8.html),
[systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html)
e [handlers XML Expat](https://docs.python.org/3/library/pyexpat.html).
