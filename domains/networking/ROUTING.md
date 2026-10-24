# Integração de routing Proton VPN e Tailscale

O objetivo é conservar rotas locais específicas e encaminhar os restantes sockets
IPv4 marcados pelo Tailscale pela tabela da Proton. A configuração autoritativa
é [o helper](files/usr/local/sbin/proton-tailscale-routing), mapeado por
[system.json](../../manifests/system.json); o destino instalado é
/usr/local/sbin/proton-tailscale-routing. O gestor de deployment é system.py.
Não se movem os caminhos exigidos pelo Linux nem os perfis/identidades das VPNs.

O [serviço](files/etc/systemd/system/proton-tailscale-routing.service) aplica no
arranque/reload e remove em ExecStop. After/Wants relacionam NetworkManager;
Before ordena perante tailscaled, sem declarar a sua ativação. O
[dispatcher NM](files/etc/NetworkManager/dispatcher.d/90-proton-tailscale-routing)
reaplica nos eventos selecionados. O lock fixo /run/lock/proton-tailscale-routing.lock
serializa esses dois escritores. Não é o lock das transações de system.py.

## Contrato e fronteiras

Para a marca/máscara declarada pelo helper, 5190 consulta main com supressão da
rota default: rotas mais específicas podem satisfazer a pesquisa. Se a consulta
continuar, 5200 usa a tabela Proton. As prioridades, marca e tabela do verificador
rede são validadas contra os comandos do helper; não há segundo instalador.

Proton, Tailscale e NetworkManager continuam responsáveis pelas suas tabelas,
rotas e interfaces dinâmicas. As duas regras próprias não garantem por si só
ausência de fuga: se a tabela Proton não satisfizer a pesquisa, o kernel pode
continuar nas regras seguintes. O kill switch e o restante policy routing são
pré-condições externas a validar separadamente. DNS, IPv6, nftables e reachability
não ficam provados pela presença destas duas regras.

O verificador acusa regras próprias ausentes, duplicadas, modificadas ou com
seletores extra. Procura também conflitos potenciais antes da última regra
própria, incluindo o intervalo entre 5190 e 5200; só isenta o lookup local padrão
da prioridade zero. Outros seletores podem limitar o conflito: a classificação
é conservadora e não afirma que cada pacote será desviado. Regras posteriores
e políticas externas exigem as respetivas verificações.

O kernel percorre regras por prioridade e pode continuar quando a consulta não
resolve a rota; suppress_prefixlength rejeita resultados até ao comprimento
indicado. [Contrato ip rule](https://man7.org/linux/man-pages/man8/ip-rule.8.html).
[ip route get](https://man7.org/linux/man-pages/man8/ip-route.8.html) consulta a
decisão do kernel sem enviar os pacotes usados num teste de conectividade.

## Consultar e alterar

```sh
sysworkspace inspect routing
sysworkspace paths routing
sysworkspace dependencies routing --live
sysworkspace drift --component check:routing --system-group network --check --json
sysworkspace audit --probe routing_decisions --json
sysworkspace plan --layer system --system-group network
sysworkspace test --environment vm --scenario network-routing --json
```

Drift usa só ip rule de leitura e publica contagens, sem endereços/regras privados.
unknown significa que o formato ou a leitura não permitiu concluir. O âmbito é
owned-kernel-rules, distinguido do drift de ficheiros persistentes.
Rever a fonte, o contrato do verificador e os testes antes de qualquer mudança.
Plan do grupo também inclui firewall, resolved e Cockpit: não é autorização para
aplicar o grupo inteiro. Alterar a rede ativa exige autorização explícita.

## Recuperar e validar em isolamento

[RECOVERY](../../docs/RECOVERY.md) descreve os journals de ficheiros/ações e a
proteção de edições posteriores. Reverter Git não repõe regras de kernel. O
ExecStop/remove retira as regras que o helper reconhece; não é um snapshot de
todo o routing e não resolve automaticamente regras duplicadas/modificadas.
Confirmar a transação, conflitos, estado anterior e acesso de recuperação antes
de autorizar uma reposição na estação. O dispatcher pode reaplicar em eventos;
uma intervenção tem de coordenar todos os escritores. Nunca parar as VPNs ou
remover regras da rede ativa como teste.

O cenário [VM network-routing](../../automation/testing/VM.md#cenário-network-routing)
executa o helper revisto num namespace com interfaces dummy, sem ligação ao
namespace de rede principal do guest. Testa aplicação concorrente/idempotência,
rotas locais versus default, conflitos reais e remove. Uma perda simulada da
tabela VPN usa o dummy de kill switch; retirar também esse dummy permite a rota
WAN sintética. Este controlo negativo demonstra o limite das regras próprias.
Não instala os clientes, não autentica contas e não prova a VPN/firewall/DNS/IPv6
reais. Não envia tráfego externo. Testes unitários em
[test_network_checks.py](../../tests/test_network_checks.py),
[test_rede.py](../../tests/test_rede.py) e
[test_vm_network_routing.py](../../tests/test_vm_network_routing.py).

A sonda routing_decisions consulta os quatro casos já definidos em rede.PROBES:
IPv4/IPv6 normais e marcados, com metadados do tipo de interface. O ensaio do
namespace inclui agora IPv6: o helper IPv4 tem de preservar regras/rotas dessa
família, e uma política IPv6 sintética independente deve afetar apenas o caso
marcado. Ao retirar defaults IPv6, os resultados IPv4 continuam disponíveis e o
relatório fica parcial. Estas fixtures não são regras a instalar na estação e
não transformam uma consulta de routing numa prova de fugas ou de kill switch.

O cenário ganhou depois um [ensaio TCP sobre veths isolados](../../automation/testing/VM.md#extensão-de-tráfego-tcp-sintético).
Os clientes marcados têm de receber a identidade do peer LAN ou VPN esperado;
sem rota VPN ficam em timeout com o dummy presente. Retirá-lo permite receber
WAN mesmo com as duas regras próprias conformes. Controlos positivos e negativos
distinguem esse resultado de uma falha genérica de rede/listener. IPv6 tem tráfego
e política sintética independentes, sem alterar o âmbito IPv4 do helper.
O ensaio passou em 23-10, sem modificar as fontes/políticas de routing da estação.
Não comprova túneis, DNS, nftables ou kill switch dos clientes reais.
