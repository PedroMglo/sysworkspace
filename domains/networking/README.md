# Rede

Este domínio reúne as fontes privilegiadas de rede em `files/`. Os caminhos
abaixo de `files/` correspondem aos destinos Linux; o campo `source` de
`manifests/system.json` é o mapeamento autoritativo. O gestor é `system.py`.
Preferências HOME da app Proton e o painel `rede` ficam em `home/` deste domínio e usam o mesmo mapa de deployment;
`./sysworkspace inspect protonvpn` localiza-as, sem criar uma segunda cópia.

| Componente | Finalidade / origem | Validação |
| --- | --- | --- |
| `files/usr/local/sbin/proton-tailscale-routing` | regras 5190/5200, tráfego marcado Tailscale, tabela Proton 245447468 | testes com `ip` simulado; `rede` no anfitrião |
| serviço e dispatcher NM em `files/etc/` | reaplicar a integração no arranque e eventos NM | ordenação no unit file e testes de idempotência |
| `files/etc/firewalld/zones/` | zonas persistentes FedoraWorkstation e tailscale | testes XML; leitura privilegiada só numa revisão autorizada |
| `files/etc/systemd/resolved.conf.d/` | LLMNR desligado | comparação da fonte; DNS runtime é dinâmico |
| drop-in Cockpit | socket em localhost | `inspect cockpit`; não abrir acesso remoto |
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
