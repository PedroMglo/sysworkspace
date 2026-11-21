# Rede e Proton após o reboot de validação PAM — 10-11-2026

## Sintomas e diagnóstico

O utilizador confirmou login por password à primeira após o reboot. Relatou
Ethernet ausente inicialmente, necessidade de ligar Wi-Fi e janela Proton que
reabria, com notificações repetidas FUMonitor. A autenticação não voltou a falhar.

A unidade `protonvpn-app.service` chegou a 48 reinícios por `SIGSEGV` (status 11).
A instância GTK visível, PID 19174, pertencia a um scope Hyprland separado e
continuava viva. O owner D-Bus de `proton.vpn.app.gtk` era esse mesmo PID. O
serviço iniciava instâncias adicionais; o entry point instalado cria o controller
Proton e os seus executores antes de GTK determinar se a aplicação é secundária.
Cada execução secundária reativava a janela existente e acabava em core dump.
Os frames do thread que falhou incluíam lookup de dicionário Python e FileIO;
não se atribui a falha nativa completa a uma linha específica sem backtrace Python.

A instância principal estável e o túnel existente foram preservados. Parar apenas
a unidade em ciclo conteve os reinícios; a rota Internet continuou em `proton0`.
FUMonitor não foi desligado nem as falhas históricas apagadas.

O gatilho corresponde também ao reporte upstream
[Proton GTK #187](https://github.com/ProtonVPN/proton-vpn-gtk-app/issues/187):
a instância secundária pode terminar enquanto threads do agente ainda usam
CPython. O nosso entry point instalado tem a mesma ordem de inicialização.
A guarda local evita esse gatilho; não é uma alteração à biblioteca nativa.

## Ethernet e dock

Tempos monotónicos do boot observado:

| Evento | Segundos após arranque |
| --- | ---: |
| bolt ativo e domínios Thunderbolt presentes | 9,9 |
| Dock Ugreen TBT5 descoberta | 92,2 |
| Autorização automática da dock concluída | 93,8 |
| Placa Ethernet aparece no NetworkManager | 97,0 |
| Carrier físico e início DHCP | 100,1 |
| IPv4/DHCP e ativação concluídos | 105,5 |

O utilizador esclareceu depois que ligou a dock apenas após o PC arrancar
completamente. Os 92,2 s são tempo desde boot, não uma latência de deteção
medida desde a inserção. Após a descoberta, a Ethernet ficou operacional em
13,3 s. Não houve espera por aprovação manual depois de detetada: `bolt` já funcionava e a autorização
`user` passou automaticamente em 1,6 s. Não se alterou o nível de segurança,
firmware, drivers, force-power ou autorização Thunderbolt. Não há evidência nesta sequência de uma avaria ou regressão de deteção
da dock; não se inventa um atraso de 92 s para justificar alterações de drivers. O DHCP, uma vez presente o carrier, terminou
em cerca de 5,4 s. As referências pessoais da ligação e IDs da dock não foram
copiados para Git.

A consulta encontrou Wi-Fi ainda associado, apesar da intenção de usar apenas
cabo. Após confirmar Ethernet e HTTPS via Proton, desligou-se o rádio Wi-Fi.
HTTPS voltou a devolver HTTP 200 pelo túnel com `eth0` conectado e Wi-Fi
`disabled`. O rollback preparado reativaria Wi-Fi se a verificação falhasse;
não foi necessário. Não se alteraram perfis, credenciais, DNS, rotas ou kill switch.

## Correção aplicada

O launcher consulta GetNameOwner no bus de sessão **antes** de qualquer import
Proton/controller. Se já existe uma aplicação, o autostart termina com sucesso
sem ativar a janela. Uma abertura explícita encaminha Activate ao nome único
observado, no endpoint GApplication revisto, com NO_AUTO_START e timeout de 2 s.
A consulta repete-se depois da espera de rede/relógio para cobrir abertura manual
nesse intervalo. Erros do bus não fazem fallback para criar outro controller.
`--check` conserva o percurso de verificação sem consultar o bus ou abrir a app.

A unidade limita três tentativas por 120 s e não reinicia após SIGSEGV/SIGABRT.
Avarias continuam visíveis e exigem diagnóstico; não são mascaradas por loops.
A VPN, a ligação automática existente, os cinco patches anteriores, certificados,
autenticação e permanent kill switch mantêm o respetivo âmbito.

O gestor HOME aplicou só `.local/bin/protonvpn-app-session` e
`.config/systemd/user/protonvpn-app.service`, preservando metadados:
`repo-20261110-231133-zdgmit6j`. Houve daemon-reload do utilizador e uma ativação
dirigida para validar a guarda. A unidade terminou legitimamente com sucesso,
sem reinícios; o owner GTK continuou PID 19174. Os templates de pacote não foram
editados. Recuperar só este journal pelo gestor HOME, depois de rever mudanças
posteriores; o Wi-Fi conserva gestão nativa pelo NetworkManager.

A interface foi fechada pelo controlo acessível `window.close` do frame Proton,
com nome e nó previamente inspecionados. A enumeração seguinte já não tinha
janela Proton. Nova execução autostart terminou com `existing application
retained` e não reabriu a janela. O túnel e a instância no tray continuaram vivos.

## Validação e limites

Passaram 17 testes dirigidos do launcher: ausência de criação de controller ao
reutilizar primary, guarda depois da espera, destino D-Bus único sem auto-start,
falha de bus sem fallback inseguro, prontidão e os cinco patches existentes.
O parser nativo `systemd-analyze --user verify` aceitou a unidade. Não se fizeram
atualizações de pacotes nem alterações no projeto PIF ou nos seus monitores.
A falha de fixtures da proposta PIF concorrente permanece separada desta tarefa.

A abertura explícita também passou: Activate reutilizou o PID 19174 e mostrou
uma só janela. O mesmo controlo window.close fechou-a outra vez. O autostart
não a reabriu, a unidade permaneceu sem reinícios e HTTPS por Proton com Wi-Fi
off continuou HTTP200. As capturas/árvores acessíveis não foram versionadas.

O único serviço user ainda failed é `pdkp-recovery.service`: Result=exit-code,
ExecMainStatus=1, Restart=no, NRestarts=0. O journal atual devolve status FAIL e
erro AssertionError, com detalhes privados; não é o ciclo Proton de 48 reinícios.
A comparação delimitada e somente de leitura do plano privado confirmou os
pins nativos PIF, protocolo, limites e origem owner-reviewed inalterados. A única
diferença na closure do consumidor é `scripts/production_databases.py`, já com
uma proposta local não commitada. O contrato `validate()` recusa esse hash antes
de entrar em manutenção. O journal consumidor existente continua status PASS e
recovery_complete=true; isso não transforma a execução atual recusada em sucesso.
A mesma divergência já consta da revisão de 09-11.

Não se alteraram fontes/planos do projeto, estado do backup, recuperação PIF ou
controlos para silenciar o aviso. A próxima intervenção deve rever a proposta de
production_databases no projeto consumidor e só depois preparar/adotar o plano
pelo coordenador oficial. Atualizar hashes apenas para suprimir o alerta aceitaria
código de produção sem essa revisão. Os nomes/booleans acima são a única evidência
extraída do estado privado; owner IDs, manifests e journals não foram publicados.
Não há evidência nova de perda de dados nesta verificação.

A suite completa isolada passou: **2083 testes, zero falhas, 28 skips** de
ambientes opcionais. Foram usados HEAD mais apenas os oito ficheiros desta tarefa,
com as ferramentas fixadas do projeto, preservando propostas de outras sessões.
Ruff dos Python alterados, check.py e diff-check passaram. Os hashes anteriores e
posteriores dos dois inputs HOME estão numa fixture de conteúdo própria; não se
substituiu a revisão concorrente de workspaces nem a proposta de contexto PIF.
