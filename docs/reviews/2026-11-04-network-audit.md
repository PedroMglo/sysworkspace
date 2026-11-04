# Auditoria de rede — 04-11-2026

## Âmbito, arquitetura e preservação

Checkout main; antes da tarefa existiam dois documentos não versionados de outras
sessões, preservados: revisões pdkp NVIDIA e tailnet HTTPS de 02/03-11.
A implementação reutiliza workstation.py, catálogo, drift e network_checks.
O painel `rede`, exportador `netmap-dump`, timer existente e verificadores já
cobriam grande parte da auditoria. Faltavam uma entrada central e medições de
performance estruturadas com comparação; não se criou outro gestor de política.

System gere fontes explícitas em domains/networking/files: helper de integração,
serviço/dispatcher NM, zonas firewalld, LLMNR, Cockpit local, exportador e Polkit.
HOME gere o diagnóstico e preferências selecionadas Proton; tokens, perfis NM,
regras dinâmicas das aplicações e redes dos projetos não são configuração a copiar.
Sysctl de performance existente trata memória, sem tuning TCP declarado nesse
ficheiro. Docker daemon tem grupo separado; workloads permanecem nos projetos.
Planos, backups/journals, locks e recuperação dos gestores conservam os contratos.

## Observações reais

- Fedora/kernel observado: driver r8152, kernel 7.2.11-200.fc44.x86_64;
  firmware rtl8156b-2 v3 10/20/23. Ethernet USB a 5000M por hubs SuperSpeed,
  partilhando topologia com armazenamento. Isso não prova contenção USB.
- NIC anuncia 2,5 Gbps; parceiro até 1 Gbps; negociação 1000/full/autoneg.
  Não se inferiu tarifário NOS nem capacidade de outras portas/router/cablagem.
- MTU Ethernet 1500, Proton 1420, Tailscale 1280. Rings RX atual 100, máximo
  reportado 4096; canais indisponíveis no driver. EEE enabled/inactive.
  Checksum/TSO/GSO/GRO ativos, LRO fixo desligado. Sem fundamento para desligá-los.
- Estatísticas driver sem erros, missed, alinhamento ou colisões reportados.
  Nas janelas medidas: zero erros/drops nos contadores das interfaces
  selecionadas. Requeues cumulativos da qdisc Ethernet não provam perda física.
- CUBIC; disponíveis reno/cubic; default e qdiscs Ethernet/Proton/Tailscale
  fq_codel. ECN=2; buffers TCP observados, sem alteração. Forwarding IPv4 ativo,
  compatível com containers; não é por si prova de exposição.
- IPv4 normal e marcado Tailscale consultados apontam proton0/tabela Proton.
  Nesta sessão IPv6 normal aponta proton0; marcado aponta dummy do kill switch.
  A diferença de famílias é real e não se corrige por analogia. As regras próprias
  5190/5200 precedem 5210, preservando rotas LAN não default e restante tráfego
  marcado pela tabela Proton. Tabela 52 mantém caminhos tailnet. Uma consulta
  isolada não representa todas as aplicações, protocolos ou destinos.
- NM tem VPN ativa e perfil dummy permanente; Proton e kill switch mantiveram-se.
  A interface proton0 é reportada como tun; não presumir WireGuard pelo nome.
  Não foi feito ensaio de queda da VPN, logo proteção em falha não foi provada.
- Resolved em modo stub; Proton tem ~. e DefaultRoute; Tailscale tem domínios
  específicos e reversos, sem DefaultRoute. Ethernet sem DNS próprio reportado.
  Query example.com respondeu via DNS em 6,8 ms. Isso não testa DoH de browsers,
  todos os clientes ou ausência de fugas. Sem mudança de resolvers.
- Export atualizado explicitamente pelo serviço existente, todas as cinco fontes
  rc=0: oito tabelas nft, firewalld, filtro/NAT IPv4/IPv6, raw e mangle.
  Regras dinâmicas Docker/Tailscale coexistem com zonas persistentes. Zona física
  tem exceções LAN SSH/Syncthing; tailscale permite SSH; Docker usa ACCEPT e
  política forwarding própria. Duplicações entre famílias/hooks não demonstram
  redundância. Não se demonstrou regra obsoleta que pudesse ser removida.
- 22 containers reportados no inventário, sem restart/interrupção por esta tarefa.
  Não foram exercitadas todas as aplicações. Peer Tailscale online respondeu a
  tailscale ping (~5 ms); isso verifica aquele peer, não todo o tailnet.
- DF IPv4 com pacote total 1420 pelo túnel: 3/3 respostas, média 3,440 ms.
  Total 1500: erro local Message too long. Comportamento coerente com MTU 1420,
  sem evidência suficiente de blackhole PMTU ou necessidade de MSS clamp.

## Medições e interpretação

Servidor Ookla 52533, Virtual Technologies and Solutions, Lisboa; túnel proton0
explicitamente selecionado, sem bypass. Horas UTC. Valores efetivamente medidos:

| Métrica | Prévia fornecida pelo utilizador | 00:02:40 | 00:03:37 |
|---|---:|---:|---:|
| Download Mbps | 881,33 | 892,39 | 884,72 |
| Upload Mbps | 805,05 | 465,79 | 819,54 |
| Idle Ookla ms | 3,33 | 3,453 | 3,132 |
| Download IQM ms | 158,39 | 125,976 | 64,801 |
| Download máximo ms | 1019,10 | 459,667 | 320,340 |
| Jitter download ms | 53,16 | 56,615 | 41,393 |
| Upload IQM ms | 9,73 | 10,484 | 10,796 |
| Packet loss Ookla % | 0 | 0 | 0 |
| RetransSegs globais, delta | não recolhido | 277 | 193 |

A prévia não tinha ID/condições completas; não é comparação controlada. Nenhuma
configuração foi alterada entre as colunas: **não são ganhos de otimização**.
Dois novos testes transferiram aproximadamente 2,11 GB de payload total reportado.
Na primeira janela o pico por núcleo entre amostras foi ~31% busy: não indica
saturação sustentada de CPU nessa janela. A segunda coincidiu com a suite de
testes e teve um núcleo a 100%; é uma medição com carga concorrente, não serve
para atribuir saturação ao processamento de rede. Não repetir testes caros sem
antes remover essa condição e documentar o objetivo da repetição.

A inflação de latência durante download repetiu-se, sem repetir pico de 1 s.
A variação grande do upload exige cautela. Fila de acesso/router, caminho VPN,
servidor e tráfego concorrente permanecem hipóteses. Não se confirmou bufferbloat,
CPU como causa, falha de driver ou problema de MTU. Não houve alteração TCP,
qdisc, offload, rota, firewall, autenticação ou VPN para fabricar comparação.
A estabilidade de longo prazo não foi medida nesta sessão.

## Oportunidades priorizadas

| Oportunidade / evidência | Proposta / impacto | Risco / complexidade / recuperação | Estado |
|---|---|---|---|
| Diagnóstico disperso e benchmark sem histórico estruturado | Entrada network na CLI, JSON sanitizado e comparação; melhora operação | Baixo; sem escrita de política; reversão do commit | Implementado |
| Latência download repetida, causa desconhecida | Medição sem suite concorrente, depois servidor independente se necessário | Custo de dados; sem tuning; terminar teste | Método e recolha implementados; causa pendente |
| fq_codel já ativo; fila remota possível | Experiência SQM apenas após identificar gateway, serviço e backup local | Pode cortar acesso/reduzir throughput; exige aprovação e recuperação pelo router | Plano condicionado, sem aplicação |
| NIC/parceiro a 1 Gbps | Confirmar contrato e capacidade dos equipamentos antes de trocar porta/switch | Custo e interrupção física; repor ligação anterior | A investigar externamente |
| Ring RX pequeno mas zero drops | Manter; só ensaiar mudança se houver drops reproduzíveis | Pode afetar latência; guardar valor anterior por driver | Sem alteração justificada |
| Coexistência VPN/IPv6 dinâmica | Preservar writers; validação isolada de queda/recuperação antes de mudar política | Alto para privacidade/acesso; requer aprovação e acesso local | Sem mudança; teste disruptivo pendente |
| Export existente legível localmente e histórico detalhado | Rever permissões/consumidores antes de eventual endurecimento | Pode quebrar diagnóstico; não copiar dumps para Git | Registado; fora de tuning |

Não há uma alteração de parâmetros de rede de baixo risco sustentada por estes
dados. A melhoria aplicada é a capacidade operacional de medir, comparar e
encaminhar para os gestores atuais, sem segunda fonte de configuração. Não se
preparou uma configuração SQM arbitrária para equipamento/modelo desconhecido.

## Entrega e limites

[Guia operacional](../../domains/networking/PERFORMANCE.md). Resultados completos
ficam em local/network, ignorados pelo Git, com inventário e métricas privados.
O comando optimize é sempre observacional. Rollback encaminha para os journals
existentes e documenta o limite de recuperação runtime. Não se aplicou o grupo
network ou qualquer serviço/configuração Fedora. Não há novo daemon/periodicidade.
Próximos passos dependentes de aprovação: teste de falha do kill switch, bypass
comparativo de VPN e experiência de shaping. Próximos dados externos: modelo e
firmware do router/switch, tarifário e endpoint LAN iperf3 apropriado.

## Validação da entrega

`check.py` e ruff passaram; a suite completa passou 2045 testes (27 skips),
e os 10 testes focados de rede passaram após a revisão final. A consulta nativa
de drift devolveu {'ok': 23, 'drift': 0, 'unknown': 7, 'excluded': 17}; os unknown conservam-se explícitos,
sem elevar privilégios automaticamente. Os mesmos 22 IDs de containers estavam
presentes no inventário final; serviços de rede e decisões de routing mantiveram
o estado observado. DNS e um peer foram exercitados, não todos os serviços.

## Repetição sem suite concorrente

Às 00:08:12 UTC, após terminar a suite, repetiu-se o servidor 52533:
894,89 Mbps download; 469,09 Mbps upload; idle 3,149 ms; download IQM
107,254 ms, pico 548,173 ms, jitter 48,290 ms; upload IQM 10,554 ms;
perda Ookla 0%. Pico por núcleo entre amostras ~30,1%, sem erros/drops nas
interfaces selecionadas. RetransSegs global aumentou 971; não atribuir todas
as retransmissões ao teste nem confundir com perda reportada por Ookla.

Esta repetição removeu a suite como fator concorrente conhecido e voltou a
observar inflação de latência no download e upload perto de 469 Mbps.
Não confirma causa no router ou na VPN; não houve alteração de parâmetros.
As três medições novas consumiram aproximadamente 3,30 GB de payload total
reportado, pelo que não se fizeram mais testes nesta sessão. Baseline-1 e
baseline-3 são a comparação preferível; baseline-2 conserva a sua limitação.
