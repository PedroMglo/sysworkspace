# Infraestrutura doméstica inteligente — 04-11-2026

## Estado inicial e fronteiras

A implementação começou no checkout main limpo, referência 8569d33. O utilizador
confirmou que a LAN observada corresponde à casa NOS: router no ATI e três
ligações Ethernet diretas para sala, suíte e escritório, sem switch dedicado.
O gateway observado foi 192.168.1.1 e a LAN 192.168.0.0/23. O modelo/firmware do
router não foram identificados. Uma consulta HTTP sem credenciais devolveu redirect
para a interface local, sem demonstrar capacidades VLAN/DHCP/multicast.

Existiam 22 containers Docker e dois Podman em execução, interfaces Proton,
kill switch, Tailscale e bridges Docker. Os gestores system/HOME, catálogo,
verificadores, drift e recuperação existentes foram preservados. O diagnóstico
network/rede já fornecia routing/DNS/firewall e histórico; foi reutilizado.
Não se instalou pacote global, alterou DHCP, criou VLAN ou configurou o router.

A arquitetura mantém sources/manifestos e integração global em sysworkspace.
O workload Home Assistant e os seus dados pertencem ao novo repositório
~/home-infrastructure, com fontes próprias, imagem imutável, hooks e Git. Esse
projeto não é capturado pelos gestores HOME/system nem reconciliado pelo catálogo.

## Auditoria e desenho

- Gateway respondeu a ping; Internet IPv4 e IPv6 e query DNS responderam nas
  sondas pontuais. Os dois route get externos consultados escolheram proton0.
- Ethernet tem IPv6 link-local/global; Avahi ativo e adesão aos grupos mDNS
  IPv4/IPv6. Quatro anúncios em cache, de um tipo de serviço local. Isso não
  prova passagem de multicast entre Wi-Fi/Ethernet nem funcionalidade Matter.
- Resolved não anuncia mDNS na Ethernet; Avahi é outro consumidor de mDNS.
  Não se ativou um segundo mecanismo nem alterou accept_ra ou resolvers.
- Tailscale reportou Running, um peer online e zero avisos na auditoria inicial.
  Esta tarefa não mudou ACLs, anúncios, contas ou os mecanismos de acesso.
- As quatro sub-redes candidatas não se sobrepuseram às rotas e redes Docker/
  Podman consultadas. Redes VPN ainda não anunciadas e configuração privada do
  router permanecem fora dessa prova; validate exige observar novamente.
- O exportador existente foi atualizado explicitamente para verificação final:
  todas as cinco fontes rc=0. Regras nft normalizadas coincidiram com o export
  anterior; a normalização exclui contadores/estado transitório e não avalia pacotes.

```mermaid
flowchart TD
    NOS[Router NOS no ATI] --> SALA[Sala]
    NOS --> SUITE[Suíte]
    NOS --> PC[Escritório / Fedora]
    PC --> SW[Sysworkspace: inventário e diagnóstico]
    PC --> LAB[Podman rootless: laboratório manual localhost]
    NOS -. futuro .-> HA[Home Assistant OS em anfitrião permanente]
    HA -. mesma LAN inicialmente .-> MATTER[Matter Wi-Fi / Thread Border Router]
    HA -. futuro .-> ZIGBEE[Coordenador Zigbee]
```

Produção: HAOS num anfitrião permanente ainda não atribuído. A alternativa VM
pressupõe hypervisor permanente, integração LAN e eventual USB revistos. O Fedora
não foi convertido em servidor. Inicialmente o controlador, dispositivos Matter
e border router ficam na mesma LAN. As redes personal/iot/services/guests e as
políticas de isolamento são apenas intenção candidata; não segmentam a casa.
O guia operacional compara HAOS dedicado/VM, Container e ambiente temporário.

## Implementação e experiência diária

`sysworkspace home status|doctor|inventory|plan|validate` partilha o módulo de
observação com o ecrã Casa inteligente da TUI. `inspect household` integra a
pesquisa e documentação do catálogo. Abrir o ecrã não executa tráfego ativo nem
contacta APIs de containers. Foi também impedida a consulta resolvectl numa
vista passiva quando o serviço resolved está inativo, evitando a sua ativação
por D-Bus. A presença de endereço IPv6 ou de anúncios em cache não aprova Matter.

`--workloads` consulta explicitamente redes dos runtimes. `doctor --active` faz
sondas limitadas. Os códigos distinguem conforme (0), problema (1) e incompleto
(2). Matter fim a fim e capacidades externas mantêm desconhecidos, mesmo quando
as sondas de conectividade passam. Os dispositivos registados começam numa
lista privada vazia; vizinhos observados não foram adotados automaticamente.

`home lab plan|start|status|stop|backup|restore` delega no projeto próprio.
Mutações exigem --execute; restore seleciona --backup exato. A imagem oficial
2026.10.4 ficou fixada pelo digest registado no lab.json do workload. Rede interna
10.203.0.0/24 validada, execução rootless, 2 CPUs/2 GiB, publicação exclusivamente
127.0.0.1:18123, sem autostart, USB, sockets do anfitrião, host networking ou modo
privilegiado. O seed não inclui default_config, descoberta LAN ou cloud.
Uma dependência emitiu aviso zeroconf relativo ao IPv6 interno; não se interpretou
isso como validação de protocolos da casa, nem se relaxou a rede para o eliminar.

## Evidência real e não regressão

1. Uma instância descartável, usando a mesma imagem/rede, respondeu por localhost
   apenas após falharem as tentativas de saída para gateway LAN, Internet IPv4 e
   Internet IPv6. O Home Assistant só arrancou depois dessa prova.
2. A interface HTTP Home Assistant respondeu 200. Parou-se o laboratório e criou-se
   backup privado com checksum/imagem. O restauro criou outra salvaguarda, repôs os
   dados e manteve o serviço parado. Após arranque manual, HTTP voltou a responder.
3. No fim, o laboratório ficou parado e a porta 18123 fechada. A comparação nativa
   confirmou os mesmos 22 IDs Docker e dois IDs Podman em execução, os mesmos
   estados dos cinco serviços selecionados e rotas/regras IPv4/IPv6 iguais após
   excluir apenas metadados voláteis. Não se exercitaram todas as aplicações.
4. Os testes unitários usam fixtures sintéticas/temporárias, sem representar
   dispositivos ou resultados operacionais reais. A prova do laboratório acima
   é distinta desses testes e está guardada em local/household.

Validações executadas: check.py; Ruff dos Python alterados; suite completa com
2063 testes e 28 skips; 13 testes focados domésticos; 11 testes focados da CLI de
rede após a proteção de resolved; teste headless de navegação Casa inteligente;
e 11 testes existentes de regressão TUI no ambiente opcional. O projeto do
laboratório passou oito testes de backup, restauro, exclusão e contratos, além
do ensaio operacional descrito. Skips não contam como validações executadas.
A primeira suite falhou porque fixtures Git não incluíam ainda fontes novas;
após preparar os ficheiros no índice, a repetição integral passou.

## Classificação da entrega

| Funcionalidade | Estado | Limite |
|---|---|---|
| CLI, inventário privado, conflitos e diagnóstico | IMPLEMENTADO E VALIDADO | Equipamentos desligados ou redes não anunciadas não são inventariados integralmente |
| TUI Casa inteligente e pesquisa/catálogo | IMPLEMENTADO E VALIDADO | Navegação headless, sem ensaio visual manual da sessão |
| Laboratório HTTP, isolamento, backup e restauro | IMPLEMENTADO E VALIDADO | Ambiente experimental; terminou parado |
| Novo arranque manual do laboratório | PREPARADO PARA ATIVAÇÃO | Requer comando explícito; não é serviço permanente |
| Home Assistant OS de produção | BLOQUEADO POR HARDWARE | Anfitrião permanente ainda não atribuído; não implica compra se já existir um adequado |
| Reservas DHCP/DNS e segmentação NOS | BLOQUEADO POR CONFIGURAÇÃO EXTERNA | Modelo e capacidades por confirmar, sem login automático |
| VLANs/switch/APs | BLOQUEADO POR HARDWARE | Sem infraestrutura confirmada; nenhuma segmentação aplicada |
| Matter fim a fim | BLOQUEADO POR CONFIGURAÇÃO EXTERNA | Apenas pré-requisitos consultados; integração real depende de controlador/dispositivo |
| Thread/Zigbee | BLOQUEADO POR HARDWARE | Coordenador/border router e dispositivos não confirmados |
| Monitorização contínua e acesso remoto a HAOS | ADIADO COM JUSTIFICAÇÃO | Sem servidor permanente nem necessidade operacional atual |

## Expansão e recuperação

O [guia operacional](../../domains/networking/HOUSEHOLD.md) descreve os comandos,
modelo do inventário, backups e responsabilidades. Resultados brutos, topologia
privada, volumes e autenticação não entram no Git. O README do workload documenta
a remoção apenas dos seus recursos, sem prune nem intervenção nos restantes.
A recuperação do anfitrião continua pelos journals existentes; nenhuma alteração
de rede ativa foi preparada como se a reversibilidade teórica bastasse.

Antes dos primeiros dispositivos: confirmar modelo NOS, capacidades Wi-Fi/mDNS e
reservas DHCP; atribuir anfitrião permanente quando necessário; escolher apenas
dispositivos com integração local demonstrada. Thread exige border router se não
houver um compatível existente; Zigbee exige coordenador próprio quando usado.
Switch/APs VLAN só fazem sentido com segmentação concreta e gateway compatível.
Não foram efetuadas compras nem escolhidos produtos por defeito.

Na última consulta ativa, gateway/DNS/IPv4/IPv6 responderam e o Avahi devolveu
quatro anúncios da Ethernet. A validação com cobertura dos dois runtimes não
encontrou conflitos; todos os checks disponíveis estavam ok, exceto Matter fim
a fim, mantido unknown. O HTTP do laboratório já estava indisponível por ter sido
parado intencionalmente; não é uma regressão de rede.
