# Proton VPN após um reinício normal

O launcher Hyprland começou aos +35,749 s. O utilizador abriu a aplicação aos +60,553 s e o NetworkManager declarou o túnel ativo aos +63,659 s. O chronyd selecionou uma fonte aos +73,474 s. Aos +74,155 s o launcher automático encontrou a aplicação já aberta e terminou normalmente. Noutro boot, esgotou 120 s de espera e o túnel ficou ativo antes da primeira seleção de fonte. [Issue #46](https://github.com/PedroMglo/sysworkspace/issues/46)

A alteração permite iniciar o controlador quando há uplink físico e evidência de continuidade do relógio num reinício recente. O RTC que inicializou o relógio do kernel tem de concordar com a hora do sistema até cinco segundos. O journal do boot anterior tem de conter uma seleção de fonte do chronyd e a chegada de PID 1 a `shutdown.target`, por esta ordem, com intervalos real e monotónico que concordem até cinco segundos. A diferença entre o fim desse boot e a hora de início estimada do atual tem de estar entre zero e 120 s. A janela limita esta inferência a reinícios recentes. A tolerância de cinco segundos admite a resolução do RTC e pequenas correções e rejeita saltos de relógio como os documentados após perda de bateria. O TLS continua a validar os certificados através da biblioteca Proton. O helper lê a hora e devolve o motivo e a duração da espera.

Sem provas de continuidade, o launcher conserva a espera por NTP e o limite que permite iniciar a VPN quando o túnel é pré-requisito para a sincronização. Uma paragem longa, journal inacessível, RTC recuado ou relógio muito adiantado caem neste caminho. A comparação local estabelece plausibilidade. A hora absoluta, a disponibilidade do servidor e o instante de estabelecimento do túnel exigem medições próprias.

| Condição com relógio simulado | Antes | Depois |
| --- | ---: | ---: |
| Uplink disponível, RTC plausível e NTP aos +37,725 s | 38 s | 0 s |
| Uplink disponível, RTC plausível e NTP bloqueado | 120 s | 0 s |
| RTC recuado e NTP aos +37,725 s | 38 s | 38 s |
| RTC recuado e NTP bloqueado | 120 s | 120 s |
| Dock fornece rota aos +37 s, RTC plausível e NTP aos +90 s | 90 s | 38 s |
| Journal inacessível ou paragem longa e NTP bloqueado | 120 s | 120 s |
| Uplink indisponível e NTP já pronto | 120 s | 120 s |

As unidades são segundos simulados até à libertação do controlador pelo helper. No boot de referência, a leitura posterior reproduziu uma diferença estimada de 12,833 s entre o shutdown anterior e o início do boot atual. A comparação entre relógios no intervalo de 88,977 s do chronyd até ao shutdown anterior divergiu em cerca de um microssegundo. O RTC observado após a sincronização concordava com a hora real. A leitura do RTC no instante do login e a confirmação da via rápida aguardam o próximo arranque natural.

A aplicação local seleciona apenas `.local/bin/protonvpn-app-session` através de `scripts/manage.py apply --target .local/bin/protonvpn-app-session`. O backup da transação permite repor o helper anterior com `scripts/manage.py rollback --backup <identificador>`. A fonte versionada, o seletor da aplicação e o backup são suficientes para esta intervenção. O cliente que já está ligado continua a executar o respetivo processo.

Na próxima sessão, conferir o motivo `rtc-continuity`, `ntp` ou `deadline` e o tempo no evento `Autostart readiness` da unidade. A métrica funcional é o intervalo entre uplink elegível e ativação de proton0 sem abertura manual. Conferir um único proprietário GTK e a ligação através do túnel. O tempo de libertação do helper pode ser confirmado mesmo onde faltar um destino autorizado para DNS/TCP.
