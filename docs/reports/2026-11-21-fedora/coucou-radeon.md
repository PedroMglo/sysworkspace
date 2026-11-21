# Coucou no Radeon 890M com o Hub aberto

**Manter a versão 0.5.1-mochi.63 já instalada.** Com a página Geral do Hub visível e sem interação, a CPU consumida pela aplicação e pelos seus filhos caiu de **0,277 para 0,073 CPU-s/s** no ASUS ProArt PX13 em AC. A redução entre medianas foi de **73,7%**, cerca de 0,20 segundos de um núcleo por segundo neste cenário. O contador da animação do cabeçalho passou de 59,54 para 10,42 redesenhos/s. O utilizador beneficia enquanto mantém essa página aberta. A descarga da bateria e o comportamento com o Hub oculto precisam de condições próprias de medição.

## Série principal em 21 de novembro de 2026

Três passagens por binário, pela ordem .62, .63, .63, .62, .62, .63. Cada passagem arrancou com um novo perfil sintético, um compositor Sway e D-Bus privados, rede limitada ao loopback e o único nó gráfico permitido `/dev/dri/renderD128`. O teste verificou o SHA-256 do executável e a versão declarada pela aplicação. A página estava visível, com a mesma geometria em 1440×900, com som e companheiro desativados. Houve 5 s de aquecimento e 7 s de medição por passagem. O perfil de plataforma era performance. A bateria carregava entre 45% e 47%. Kernel 7.3.4-200.fc44, Mesa 26.2.7 e WebKitGTK 2.54.2.

| Métrica | .62, mediana [mín.–máx.] | .63, mediana [mín.–máx.] |
|---|---:|---:|
| Aplicação com descendentes, CPU-s/s | 0,277 [0,264–0,424] | 0,073 [0,070–0,076] |
| Processo Coucou, CPU-s/s | 0,084 [0,083–0,138] | 0,026 [0,024–0,027] |
| Processos WebKit Web, CPU-s/s | 0,193 [0,181–0,286] | 0,047 [0,046–0,049] |
| Compositor isolado, CPU-s/s | 0,017 [0,017–0,027] | 0,0043 [0,0043–0,0057] |
| Coletor, CPU-s/s | 0,00119 [0,00115–0,00208] | 0,00123 [0,00089–0,00128] |
| Redesenhos/s do cabeçalho | 59,54 [56,82–59,96] | 10,42 [10,42–10,42] |
| Ocupação global da CPU do host, % | 15,87 [10,40–66,77] | 15,00 [13,13–17,79] |

Em todas as amostras Sway identificou `AMD Radeon 890M Graphics (radeonsi, strix1, ACO)`. Os contadores DRM por cliente em `/proc/PID/fdinfo` registaram tempo crescente no motor `gfx` da Radeon tanto no compositor como em processos WebKit. O compositor usou uma saída virtual. A cadência do cabeçalho foi calculada a partir de duas limpezas de canvas por redesenho. Para medir frame pacing no ecrã físico são necessárias apresentações temporizadas no compositor habitual.

Os deltas de CPU abrangem os mesmos processos no início e fim de cada janela. Os quatro processos WebKit Web e um WebKit Network descendiam do Coucou e partilhavam o respetivo cgroup. O total da tabela soma tempo de CPU por processo uma vez. Compositor e coletor têm linhas próprias. As duas primeiras comparações adjacentes deram reduções de 73,5% e 73,7%. No terceiro par, a .62 coincidiu com 66,8% de ocupação global, contra 13,1% na .63. A redução desse par, 82,2%, tem esta interferência.

A repetição de controlo inverteu a ordem (.63, .62) e exigiu ocupação do host até 25% durante os 2 s anteriores ao arranque de cada instância. Na .62 a aplicação mediu 0,2984 CPU-s/s e 59,97 redesenhos/s. Na .63 mediu 0,0714 CPU-s/s e 10,28 redesenhos/s. A redução de CPU reproduziu-se em **76,1%**, com utilização global de 19,9% e 12,9%, respetivamente, e bateria a 49% nas duas janelas. As oito passagens confirmaram trabalho gráfico nos clientes da iGPU. O par de controlo é apresentado separadamente da série principal.

## Validação e recuperação

O Hub abriu e permaneceu na página Geral durante todas as passagens. A prova anterior em perfis sintéticos cobre sessões, notificações, interoperabilidade, restauro e recuperação da cadência com interação. A medição atual acrescenta o custo de CPU e a confirmação dos motores reais da 890M. A sessão pessoal mantém o seu próprio compositor, aplicações e perfil. O procedimento de rollback do seletor consta do relatório anterior. [Prova de regressão e rollback](seguimento-controlado.md) · [Verificação da .63 no login normal](verificacao-pos-reinicio.md) · [Medição Radeon publicada na issue Coucou nº 1](https://github.com/PedroMglo/coucou/issues/1#issuecomment-7068174467)

Na worktree local da auditoria, a pasta `local/otimizacao-20261121/integracao/coucou/` conserva as fontes `launch.py`, `isolated.py`, `series.py`, `confirm.py`, os JSON por passagem e o resumo. Para repetir, copiar os três scripts para uma pasta privada vazia e executar `python3 -IB series.py` nessa pasta, na estação, com os mesmos prefixos instalados, carregador ligado, 30% ou mais de bateria e o compositor de teste disponível. A execução requer namespaces de utilizador e acesso de renderização à iGPU.
