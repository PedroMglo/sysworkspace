# Armazenamento e rede · 21 de novembro de 2026

## SSD interno e sistema de ficheiros

O controlador Micron 2400 PCIe [1344:5413], modelo MTFDKBK1T0QFM-1BD1AABGB, usa o driver nvme e firmware V3MA101. O sysfs mostra estado live, ligação negociada e máxima de 16 GT/s ×4, blocos lógicos/físicos de 512 B, escalonador none, read-ahead de 128 KiB e 1023 pedidos configurados na fila. Existe um único disco físico visível. A EFI ocupa uma partição FAT de 600 MiB (3%), o boot ocupa ext4 de 2 GiB (48%) e o Btrfs ocupa 951,28 GiB. O subvolume de /home usa noatime, compress=zstd:3, ssd, discard=async e space_cache=v2. O /tmp está em tmpfs.

| Indicador | Observação local |
|---|---|
| Btrfs no anfitrião | 673,95 GiB usados, 271,76 GiB livres estimados, 261,26 GiB por alocar, 0 B de dispositivos em falta |
| Perfis | Dados single. Metadados e sistema DUP no mesmo disco físico |
| Contadores persistentes Btrfs | Escrita, leitura, flush, corrupção e geração a zero |
| Scrub / TRIM | Sem registo de scrub disponível. fstrim.timer ativo, última ativação do timer a 18 de novembro |
| SMART via UDisks2, amostra 11:20:54 UTC | 6% de desgaste estimado, 100% de reserva, limiar 5%, 34,86 TB decimais escritos, 2608 h de funcionamento |
| Erros e energia SMART | 0 media_errors, 3 entradas no log de erros, 85 unsafe_shutdowns em 4865 ciclos de alimentação. Sem aviso crítico ativo |
| Temperatura | Sensor composto 50,85 °C. 0 minutos em warning e critical, limiares do sensor 86,85 e 89,85 °C |
| Estabilidade nos dois boots visíveis | 0 correspondências para erro de bloco, reset/falha do NVMe ou aviso/erro Btrfs nas 1723 e 1971 linhas de kernel disponíveis |
| Indexação | localsearch-3.service e tracker-miner-fs-3.service inativos na observação |

O acesso direto a SMART como utilizador falhou por permissões. O UDisks2 expôs os atributos acima sem autenticação interativa. O campo «device missing» da vista Btrfs confinada refletia a inacessibilidade do nó de dispositivo. A mesma consulta no anfitrião devolveu 0 B em falta.

Três intervalos passivos de dois segundos anteriores ao ensaio registaram 3,6%, 11,7% e 6,6% de tempo ocupado segundo o contador do dispositivo. A fila em voo no fim de cada intervalo tinha 0, 1 e 0 operações. O PSI I/O full cresceu 3,7, 24,1 e 12,0 ms, respetivamente. O tráfego de outras aplicações continuou ativo. Estes dados suportam ausência de saturação continuada naquela janela.

### S01 · Histórico de desligamentos e erros do controlador

**CONFIRMADO**, de gravidade indeterminada. Os 85 desligamentos inseguros e três entradas de erro são contadores históricos. A causa específica e a data do último incremento estão por determinar. A confiança é alta nos contadores e baixa numa atribuição a desgaste, perda de energia ou driver. Nenhuma corrupção foi observada pelos cinco contadores Btrfs. Recolher novamente os mesmos valores após uma retoma e um encerramento normal; um incremento delimita o intervalo a investigar. Pode justificar-se então leitura autorizada do log de erros NVMe. Impacto atual e benefício de uma intervenção por demonstrar. Estado antes e após a auditoria sem intervenção.

### Ensaio de ficheiro temporário

O primeiro ensaio escreveu 64 MiB de dados em quatro segmentos de 16 MiB; o segundo escreveu 16 MiB num novo ficheiro. A atividade física total inclui metadados Btrfs e escritas de outras aplicações. O utilitário usa diretório privado em /home, psync, QD1, direct=1, buffers reenchidos e end_fsync na escrita. Confirma espaço livre de 1 GiB, limita cada job a cinco segundos de I/O e vinte segundos de processo e interrompe se encontrar o sensor composto NVMe a 75 °C antes/depois de um job. Os ficheiros foram eliminados após cada execução. A temperatura observada antes/depois dos jobs da primeira série variou entre 47,85 e 48,85 °C.

O primeiro job de cada tipo serviu de aquecimento. A tabela mostra as três repetições seguintes em ordem de execução. Cada passagem sequencial leu o mesmo ficheiro inteiro. Cada passagem aleatória leu 512 blocos de 4 KiB na mesma sequência pseudoaleatória.

| Primeiro ensaio | Repetições | Mediana [mín, máx] |
|---|---|---|
| Escrita sequencial 1 MiB, 16 blocos/job (MiB/s) | 1231, 842, 1000 | 1000 [842, 1231] |
| Leitura sequencial 1 MiB, 64 blocos/job (MiB/s) | 6400, 5818, 5818 | 5818 [5818, 6400] |
| Leitura aleatória 4 KiB em 64 MiB (IOPS) | 51200, 2032, 46545 | 46545 [2032, 51200] |
| Média clat da leitura aleatória (µs) | 18,0, 490,4, 19,3 | 19,3 [18,0, 490,4] |
| p95 clat da leitura aleatória (µs) | 65,3, 268,3, 67,1 | 67,1 [65,3, 268,3] |

A primeira série sequencial demorou apenas 10–11 ms por leitura na zona repetida; os rácios de fio incluem o comportamento da cache, sistema de ficheiros, estado energético e granularidade do relógio estatístico de fio. A atribuição da primeira taxa de leitura aos chips NAND exigiria contadores físicos simultâneos. A duração também é insuficiente para esgotar a cache de escrita do SSD ou avaliar rendimento sustentado. Não extrapolar estes resultados para leitura de grandes modelos.

### S02 · Cauda intermitente de latência de I/O

**CONFIRMADO** no caminho de leitura de ficheiros. Uma das três passagens de 512 leituras demorou 252 ms, contra 10 e 11 ms nas outras. Para testar se a cauda se repetia, foi criado um novo ficheiro de 16 MiB e medidos p99, máximo, contadores globais do dispositivo e PSI. filefrag indicou 11 extents e não sinalizou extents encoded neste segundo ficheiro. O protocolo manteve QD1 e 512 leituras aleatórias de 4 KiB por passagem.

| Segundo ensaio, após uma passagem de aquecimento | Repetição 1 | Repetição 2 | Repetição 3 |
|---|---:|---:|---:|
| Leitura aleatória (MiB/s) | 54,05 | 12,35 | 57,14 |
| p95 / p99 de conclusão (µs) | 73,22 / 448,51 | 78,34 / 337,92 | 77,31 / 134,14 |
| Maior latência de conclusão (ms) | 1,043 | **75,349** | 0,654 |
| Leituras / setores de 512 B no disco | 512 / 4096 | 512 / 4096 | 512 / 4096 |
| Escritas de fundo / busy ms do disco | 264 / 64 | 88 / 332 | 83 / 35 |
| Crescimento de PSI I/O full no host (ms) | 3,09 | 53,10 | 1,22 |

As janelas dos contadores abrangem o processo fio completo (aprox. 0,40 / 0,65 / 0,40 s), incluindo o arranque. O acréscimo de setores de leitura coincidiu com o volume pedido nas três repetições. A lentidão coincidiu com I/O físico e pressão no anfitrião. Na leitura sequencial do segundo ficheiro, os resultados foram 1455, 1333 e 1333 MiB/s; a diferente dimensão, disposição de extents e tráfego de fundo limitam comparações com o primeiro ensaio. Os máximos absolutos e tempos de fio incluem qualquer espera durante a conclusão da chamada síncrona, incluindo reescalonamento da thread.

Gravidade potencial moderada para workloads síncronos sensíveis à cauda. O alcance em aplicações reais continua por medir. Confiança alta na reprodução de pelo menos um extremo nas duas séries, baixa na causa-raiz; contenção, firmware/gestão energética, sistema de ficheiros e scheduling continuam possíveis. Para distinguir, recolher latência por fase bloco submit/complete e tempos de escalonamento durante repetição consentida, com uma carga de fundo conhecida. Antes: as duas séries acima; depois e regressões: sem alteração de escalonador, montagem ou configuração energética. O segundo ficheiro é uma investigação causal e não um ensaio de melhoria.

Executar em série e passar explicitamente um diretório no SSD interno aprovado. O nome de bloco identifica apenas o contador sysfs da segunda série.

```sh
python3 scripts/benchmarks/storage_baseline.py "$HOME"
python3 scripts/benchmarks/storage_baseline.py "$HOME" --tail-check nvme0n1
```

## Interfaces e caminho dos pacotes

A ligação física ativa era Wi-Fi. O controlador MediaTek MT7925 [14c3:7925] utilizava mt7925e do kernel 7.3.4-200.fc44 com firmware identificado por 20260605184805. A 5180 MHz, o RSSI era −48 dBm, 2 fluxos VHT e canal de 80 MHz, com taxas físicas instantâneas RX/TX de 702,0/866,7 Mbit/s. O driver reportou RX checksum e GRO ativos, TSO e TX checksum inativos. A estação reportou 5285 retries de rádio, 0 transmissões falhadas e 9 rx drop misc acumulados. Estes contadores têm períodos e semânticas distintos dos drops do netdev. As interfaces classificadas como Ethernet pelo NetworkManager eram veth virtuais. O duplex Ethernet é inaplicável nesta ligação.

| Verificação | Medida |
|---|---|
| Interfaces e MTU | Wi-Fi 1500, proton0 1420, tailscale0 1280, interface virtual pvpnksintrf1 1500 |
| Caminho IP | Consultas de rota para um endereço público IPv4 e IPv6 escolheram proton0. Um prefixo Tailscale consultado em cada família escolheu tailscale0; apenas foi testada a seleção da rota |
| Policy routing | 11 regras IPv4 e 8 IPv6, com defaults em tabelas distintas. Os prefixos de Wi-Fi, bridges e Tailscale não apresentaram sobreposição IPv4. As sobreposições IPv6 eram link-local com âmbito de interface |
| DNS | systemd-resolved ativo. Proton tem a preferência DNS por omissão e o domínio de roteamento raiz. Tailscale anuncia domínios específicos. A consulta não revelou os nomes privados |
| Contadores netdev iniciais | Na Wi-Fi, RX com 0 erros/drops em 447819 pacotes, TX com 0 erros e 14 drops em 203930. Em Proton e Tailscale, os quatro contadores a zero |
| Janela de 5,67 s | Os erros e drops das três interfaces mantiveram-se. A pilha TCP enviou 8116 segmentos sem incremento das retransmissões ou timeouts. No início havia 12287 retransmissões e 3060 timeouts acumulados no namespace do anfitrião |
| Gateway local via Wi-Fi | 10 pings, 0% perda, RTT min/média/máx/desvio 0,795 / 1,134 / 2,996 / 0,635 ms |
| 1.1.1.1 via Proton | 10 pings, 0% perda, RTT 21,574 / 23,400 / 25,773 / 1,048 ms |
| DNS de example.org (A), 5 por condição | Cache local contornada, mediana 29,54 ms (28,98–30,68); cache permitida após aquecimento, 6,28 ms (5,93–7,08). Cinco sucessos em cada condição, tempo de parede incluindo processo e IPC |

A diferença entre RTT local e remoto inclui toda a rota, o túnel e o destino. O custo isolado da VPN permanece desconhecido. A cache do resolvedor a montante também pode servir as consultas. Sem endpoint iperf3 autorizado, a taxa TCP utilizável e o impacto de PMTU sob fluxos longos ficam em aberto. Os ensaios mantiveram a conectividade ativa.

### N01 · Reassociação Wi-Fi após suspensão

**CONFIRMADO** em uma de seis retomas s2idle observadas. O intervalo do evento kernel de retoma até associação ao AP foi 3,82 e 3,47 s neste boot, e 3,48, 3,52, 5,05 e **22,92 s** no anterior. No caso mais lento, a primeira autenticação começou aos +3,27 s. Dois grupos de três tentativas de associação terminaram em timeout aos +4,27 e +13,85 s. O terceiro grupo concluiu a associação aos +22,92 s. A sequência explica o atraso antes do estabelecimento do enlace e coloca essa parte do atraso antes de DNS ou VPN.

Gravidade baixa a moderada para a responsividade: uma aplicação que necessite da rede após acordar pode esperar pelo menos este intervalo. Confiança alta na fase responsável; rádio, AP e driver continuam hipóteses para a perda de resposta. Uma resolução de DNS e uma transferência fim a fim imediatamente após retoma não foram medidas. Próximo teste: numa retoma de utilização normal, correlacionar os tempos de associação, ativação IP, ativação do túnel e primeira consulta DNS. Para distinguir equipamento e condições de rádio, repetir em local estável com um segundo AP conhecido. Antes: um atraso de 22,92 s em seis amostras. Depois, melhoria e regressões: sem alteração de configuração ou nova suspensão induzida.

## Comandos para repetir as observações

Os comandos que dependem de netlink, do bus de sistema ou dos dispositivos reais devem correr na sessão local do anfitrião. Para reproduzir os tempos DNS, medir o processo completo com relógio monotónico e reter os cinco resultados de cada condição.

```sh
lsblk -o NAME,TYPE,SIZE,ROTA,TRAN,MODEL,FSTYPE,FSUSE%
findmnt -T /home -o TARGET,FSTYPE,OPTIONS
btrfs filesystem usage -T /home
btrfs device stats /home
btrfs scrub status /home
systemctl list-timers fstrim.timer
cat /sys/block/nvme0n1/stat /proc/pressure/io
cat /sys/class/nvme/nvme0/device/{current_link_speed,current_link_width}
iw dev wlp195s0 link | rg 'freq:|signal:|bitrate:'
iw dev wlp195s0 station dump | rg 'tx retries|tx failed|rx drop misc|signal avg'
ethtool -k wlp195s0
ip -j -s link show | jq '.[]|{ifname,mtu,stats64}'
ip -j route get 1.1.1.1 | jq '.[].dev'
ip -j -6 route get 2606:4700:4700::1111 | jq '.[].dev'
resolvectl default-route
nstat -azs | rg '^Tcp(OutSegs|RetransSegs|InErrs|ExtTCPTimeouts)'
ping -nq -c 10 -i 0.3 -W 1 -w 7 1.1.1.1
resolvectl query --legend=no --type=A --cache=no example.org >/dev/null
resolvectl query --legend=no --type=A --cache=yes example.org >/dev/null
journalctl -b -1 -k -o short-monotonic -g 'PM: suspend exit|wlp195s0: (authenticate|associate|association)'
```

O gateway local foi obtido da rota default da interface Wi-Fi e recebeu a mesma série de pings. Para SMART, selecionar o objeto do disco na árvore UDisks e consultar os atributos em cache pelo comando abaixo. O caminho do objeto pode conter o número de série; conservá-lo apenas na sessão local.

```sh
busctl --system --allow-interactive-authorization=no call \
    org.freedesktop.UDisks2 "$disk_object" \
    org.freedesktop.UDisks2.NVMe.Controller SmartGetAttributes 'a{sv}' 0
```

Versões observadas: fio 3.40, btrfs-progs 7.1, smartmontools 7.5, nvme-cli 2.16, UDisks2 2.11.2, iproute 6.17.0, ethtool 7.2, NetworkManager 1.56.1, iw 6.17, iputils 20250605 e Tailscale 1.104.7.
