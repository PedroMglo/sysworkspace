# Verificação no primeiro login após as correções

21 de novembro de 2026 · ASUS ProArt PX13 HN7306WV · Fedora 44 · kernel 7.3.4-200.fc44.x86_64 · boot `6d9f2ae9`. Os tempos de arranque são segundos desde o início deste boot. Os tempos da retoma referem-se à deteção do despertar pelo observador no boot anterior.

## Proton e primeira ligação após retoma

**A Proton iniciou a ligação pelo serviço de autostart e o túnel ficou ativo aos +34,798 s.** O Wi-Fi estava ativo aos +14,527 s e o serviço do launcher iniciou aos +29,561 s. Aos +29,979 s o helper confirmou uplink e continuidade do RTC após **0,261 s** de espera. O DNS da ligação Proton foi configurado aos +34,795 s e o chronyd selecionou a primeira fonte aos +44,922 s. Decorreram **5,237 s** entre o início do launcher e a ativação do túnel.

O processo principal da unidade dedicada, o dono do nome GTK no D-Bus e o recibo do launcher identificaram o mesmo PID, com zero reinícios. Aos +255 s, a resolução de `api.github.com` e uma ligação TCP à porta 443 passaram; a rota consultada para o socket TCP era `proton0`. O arranque anterior incluiu uma abertura manual e por isso não permite calcular a poupança real em segundos de login. **Conservar o launcher corrigido.** [Recibo do login](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/rede/arranque.json) · [Validação publicada na issue #46](https://github.com/PedroMglo/sysworkspace/issues/46#issuecomment-7067758631)

A sonda do boot anterior completou uma retoma após **1 169,624 s de suspensão**. A associação Wi-Fi ocorreu aos +4,473 s e a aquisição de IPv4 aos +4,606 s. Houve rejeições SetLinkDNS no link do kill switch aos +4,769 e +6,713 s. Seguiram-se configuração DNS na Proton aos +17,860 s, ativação do túnel aos +17,871 s e Tailscale DERP aos +18,747 s. Quatro sondas iniciais falharam durante a resolução. A primeira resolução observada completou aos **+20,265 s** e a primeira ligação TCP aos **+20,287 s**. Essa e as catorze sondas seguintes passaram até ao fim da janela de 180 s.

Os instantes dos testes dependem da grelha de amostragem. As falhas coincidiram com o restabelecimento da rede. A contribuição causal das rejeições SetLinkDNS permanece indeterminada. A medição DNS/TCP através deste destino representa uma transação da aplicação; DERP indica conectividade ao relay e não mede o acesso a outro computador. [Sequência e resultados individuais](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/rede/retoma.json)

## REA e energia da RTX

O REA respondeu diretamente pelo MCP do Codex depois deste reinício. A chamada `inspect_elf_notes` ao binário instalado do Coucou devolveu o Build ID `5a24583050a0b699e1121355bae84374ef89c1cc`, confirmado por GNU readelf. O SHA-256 `275faf40d00b7d3f83db3857928c4d8107e05787c827235fb61111604dac38a0` coincide com o executável revisto e com o executável do processo da sessão. **Conservar o caminho persistente do Node.** [Evidência da chamada MCP](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/rea-mcp.json)

Aos +144,831 s, antes de qualquer consulta desta verificação que pudesse acordar a GPU, o sysfs registava a função de vídeo RTX e o porto upstream ativos, e a função de áudio suspensa. O vídeo tinha `power/control=auto` e zero tempo suspenso acumulado. Esta leitura no ambiente gráfico acrescenta uma observação de sessão. A deteção do ramo que seleciona RTD3 na inicialização do módulo e a atribuição de watts à RTX continuam em aberto. [Amostragem passiva](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/plataforma.jsonl)

## Coucou na sessão pessoal e descarga

O autostart iniciou a **0.5.1-mochi.63** aos +24,045 s, com zero reinícios até à verificação. O executável em `/proc` corresponde ao binário da instalação revista. A unidade continha o processo principal, cinco processos WebKit Web e um WebKit Network. As duas janelas de medição duraram 150 s cada, com Hub oculto, duas janelas WezTerm, painel interno a 60,001 Hz e 96,87% de luminosidade. A potência média resulta da diferença de energia medida na bateria.

| Métrica | Sessão pessoal .62 | Sessão pessoal .63 |
| --- | ---: | ---: |
| CPU do cgroup inteiro, CPU-s/s | 0,938 | 0,609 |
| Processo principal, CPU-s/s | 0,207 | 0,175 |
| Processos WebKit, CPU-s/s | 0,686 | 0,394 |
| CPU ocupada no host | 14,77% | 15,71% |
| Descarga do portátil | 24,48 W | 29,47 W |
| Médias dos três intervalos consecutivos de 50 s | 24,05 / 24,12 / 25,27 W | 31,03 / 29,81 / 27,58 W |

Os processos já estão incluídos no total do cgroup. A nova janela começou aos +243 s deste boot e a anterior aos +2 440 s do respetivo boot. Na .63 a última das 31 amostras já tinha o perfil balanced após 30 em quiet. Na .62 as 31 tinham quiet. A carga concorrente variou e a RTX permaneceu ativa em ambas. Os valores mostram menor CPU do Coucou e maior descarga do portátil nas condições observadas. Para estimar o efeito da versão na autonomia falta um A/B com a mesma fase pós-login, perfil constante e atividade concorrente comparável. **Conservar a .63**, cujo ganho de CPU com o Hub visível já tinha sido demonstrado no ensaio controlado. [Identidade no cgroup](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/coucou/identidade.json) · [Duas janelas pessoais](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/coucou/resumo-partilhavel.json)

No recorte dos primeiros 145 s de cada janela, as 30 amostras estavam em quiet nas duas versões. O consumo do cgroup foi 0,936 e 0,605 CPU-s/s, a carga do host 14,83% e 15,62%, e a descarga 24,13 e 29,69 W, respetivamente. A diferença entre as janelas persiste ao retirar a amostra em balanced. O momento do boot e as restantes condições continuam diferentes. [Recorte em quiet](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/coucou/recorte-quiet-145s.json)

## Os dois casos de 2 GHz

**Neste boot, o teto acompanhou a política de poupança e desapareceu quando o perfil passou para equilibrado, com o portátil ainda em bateria.** No início da sessão, cada uma das 24 políticas tinha boost local desligado e `cpuinfo_max_freq` e `scaling_max_freq` a 2 000 000 kHz. O nominal CPPC era 2 000 MHz e o indicador global de boost estava em 1. O indicador local de cada política distingue este estado do teto histórico observado em AC/performance.

| Instante monotónico | Observação |
| --- | --- |
| +9,124 s | A captura única de boot foi saltada por falta do marcador, já consumido no ensaio anterior. |
| +10,962 a +29,857 s | A sequência incluiu Quiet no asusd, o início do power-profiles-daemon e a execução com sucesso do helper de perfil da sessão. |
| +144,831 s | Primeira leitura direta guardada dos 24 tetos, todos a 2 GHz. Bateria, perfil quiet. |
| +283,313 s | Nas 24 políticas, boost local 0, EPP power, máximos nominal e efetivo de política a 2 GHz. |
| +392,732 s | O asusd registou a mudança de perfil de plataforma e logo depois a seleção de BalancePower. |
| +393,311 s | Perfil balanced com AC0 ainda offline. Boost local 1 e EPP balance_power nas 24 políticas. Oito máximos efetivos de política a 5 157 000 kHz e dezasseis a 3 289 474 kHz. O indicador global continuou em 1. |
| +508,311 s | Regresso a quiet ainda em bateria. Nas 24 políticas, boost local 0, EPP power e `cpuinfo_max_freq=scaling_max_freq=2 000 000 kHz`. Leitura confirmada aos +529,549 s. |

O backend AMD do power-profiles-daemon 0.30 desliga o boost por política em power-saver; o driver amd-pstate deste kernel expõe então o máximo nominal. No perfil equilibrado o boost fica novamente disponível. O proprietário confirmou que selecionou o perfil equilibrado e voltou a selecionar poupança. A sequência poupança → equilibrado → poupança reproduziu a remoção e a reposição do teto sob a mesma alimentação. **A causa do teto nesta sessão está confirmada.** O operador selecionou o perfil, o backend AMD aplicou a sua política de boost e o kernel expôs o teto nominal. Os números descrevem tetos permitidos, e a frequência instantânea de execução pode ser inferior. A autoria humana das mudanças durante a sessão provém da confirmação do proprietário. O journal e o sysfs confirmam a sequência técnica. A primeira escrita durante este arranque, o PID do escritor e a chamada de sistema individual permanecem sem captura. [Confirmação final de poupança](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/regresso-poupanca.json)

Na ocorrência histórica em AC/performance, o boost **local estava ligado**, `cpuinfo_max_freq` permitia frequências superiores e `scaling_max_freq` estava a 2 GHz. A explicação deste boot não resolve essa ocorrência. **Conservar CPUFreq e os perfis.** Para atribuir o caso histórico, captar um pedido max/QoS e a alteração do máximo efetivo enquanto o boost local continua ligado. [Comparação e fontes do driver](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/cpu/resumo-partilhavel.json)

## Preferência final do proprietário para bateria

Depois do ensaio, o proprietário alterou a configuração para que o portátil use **equilibrado em bateria**. O asusd registou BalancePower aos +589,579 s e a mudança de perfil de plataforma aos +589,635 s. Aos +657,422 s, com AC0 offline, a plataforma já estava em balanced e as 24 políticas estavam com boost local ligado. Esta foi uma alteração de preferência confirmada pelo proprietário.

No ficheiro persistente do asusd, `platform_profile_on_battery: Balanced` e `change_platform_profile_on_battery: true` correspondem à escolha. O power-profiles-daemon guardou `Profile=balanced` e o helper pessoal guardou `perfil equilibrado`. Para uma futura seleção em AC, o asusd está configurado com Performance e mudança automática ativa. A aplicação dessa regra no próximo ciclo físico AC → bateria pode confirmar-se lendo estes estados após desligar o carregador. As configurações do anfitrião foram apenas consultadas nesta verificação. [Preferência persistida](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/preferencia-bateria.json) · [Leitura na sessão](../../../local/otimizacao-20261121/seguimento/reinicio-6d9f2ae9/leitura-final.json)

## Manutenção

A verificação deste arranque observou os componentes sem alterar políticas, serviços ou configuração. O rollback das alterações anteriormente aplicadas ao launcher da Proton, ao seletor do Coucou e ao registo do REA permanece no relatório da intervenção e no respetivo recibo privado. [Relatório da intervenção anterior](seguimento-controlado.md)
