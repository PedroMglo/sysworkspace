# Integração de agenda: laboratório Freqtrade

Revisão de 22/11/2026 para o pedido do proprietário. O workload pertence ao projeto
`/home/pmglo/Projects/tradingview-crypto-lab`: Compose, imagem oficial fixa, estratégias,
dados, relatórios, dependências e estado permanecem nesse projeto. Não são promovidos
a pacotes globais, unidades geridas pelo manifesto HOME ou dados deste repositório.

As fontes revistas das quatro unidades são do projeto, em `systemd/`:

- `crypto-research.service`: `lab update-test`, apenas dados públicos e backtests nativos.
- `crypto-research.timer`: segunda-feira 06:15 Europe/Lisbon, atraso até 5m, Persistent.
- `crypto-variants.service`: proposta Codex isolada, condicionada a `runtime/variants-enabled`.
- `crypto-variants.timer`: terça-feira 07:15; deixado desativado por defeito.

O primeiro ciclo foi concluído: treino/validação e avaliação final reservada, com
freeze antes do holdout. Ambas as estratégias ficaram rejeitadas na validação.
Nenhum resultado promove um bot a trading. Na instalação inicial só o webserver FreqUI ficou ativo,
publicado por Docker exclusivamente em `127.0.0.1:8088`. Sem credenciais Binance.

## Aplicação delimitada e estado observado

A alteração de sessão pretendida é ligar as unidades de projeto ao gestor systemd
do utilizador e ativar somente `crypto-research.timer`. Procedimento concreto:

```sh
cd /home/pmglo/Projects/tradingview-crypto-lab
./scripts/install-timers.sh
systemctl --user show crypto-research.timer -p ActiveState -p NextElapseUSecRealtime
systemctl --user list-timers crypto-research.timer crypto-variants.timer --all
```

O instalador verifica os recibos do primeiro ciclo, usa `systemctl --user link`,
recarrega o gestor e ativa apenas o timer de testes. Não habilita lingering, não
altera Docker/SELinux/rede ou serviços existentes e não instala ferramentas globais.

**Aplicação confirmada em 22/11/2026:** o proprietário concluiu `lab update-test`,
`lab propose` e o instalador no anfitrião. Os exemplos seguintes de ativação e
suspensão foram executados consecutivamente, deixando os timers desligados.
Com o acesso da sessão atualizado, foram novamente ligados os quatro ficheiros
de unidade e ativado **apenas** `crypto-research.timer`. O timer de variantes
permanece inativo, sem dependência em timers.target e sem `runtime/variants-enabled`.

As quatro unidades passaram `systemd-analyze --user verify`. O gestor confirmou
`crypto-research.timer` ativo/enabled, com `NextElapseUSecRealtime` em
**23/11/2026 06:16:43 WET**. O ciclo pelo serviço concluiu às 14:26:50 WET, com `Result=success` e saída 0,
no run `20261122T142457803245Z_development`. O recibo efetivo está em
`reports/systemd-observed.json` do projeto. A rotina não voltou a usar o holdout.
O utilizador já tinha `Linger=yes`; essa configuração não foi alterada.

A limitação de permissões da sessão inicial foi resolvida pelo novo contexto;
não era falha do bus ou da YubiKey. O estado anterior continua no histórico Git.
O horário observado inclui a aleatoriedade do timer e pode mudar se for reiniciado.

## Acesso visual preparado no FreqUI

Em 22/11/2026, o proprietário não conseguia consultar os resultados. Na sessão
Brave existente, a interface estava sem autenticação e mostrava `No bot selected`.
Foi ligada a API local com a conta de investigação já configurada, usando a
password privada do projeto sem a imprimir ou versionar. Não foram instaladas
aplicações nem alteradas preferências globais do browser.

Foram carregados os resultados nativos de validação base das duas estratégias
do ficheiro `backtest-result-2026-11-22_14-25-49`. Confirmaram-se visualmente a
comparação, métricas, curva acumulada, saldo e lista de trades. O browser ficou
aberto em `http://127.0.0.1:8088/backtest`, na vista `Compare results`.

A autenticação nativa persistiu após refresh; os resultados carregados em memória
não persistiram nessa versão da UI. Os ZIPs mantêm-se no histórico nativo, e a
comparação foi restaurada antes da entrega. Perfil autenticado, tokens e capturas
permanecem privados e não entram no repositório. O recibo textual sanitizado está
em `reports/frequi-browser-verification.json` do projeto.

Não existe uma espera obrigatória pelo próximo timer: os testes e a proposta já
foram executados no próprio dia. A repetição de segunda-feira é a agenda semanal
pedida. Os exemplos da documentação foram separados por ação para evitar executar
ativação e suspensão consecutivamente. Não foi alterada a agenda nem ativada a
geração recorrente de propostas nesta preparação visual.

## Limites e recuperação

Um lock comum no projeto recusa corridas simultâneas. Testes: 2h, contentores
2 CPU/4 GiB; propostas: 600s, contentor 1 CPU/2 GiB e no máximo uma. Só dados e
resultados dev são montados no agente; holdout e relatórios finais não são montados.
A rotina semanal nunca volta a usar a avaliação final já consumida.

```sh
systemctl --user disable --now crypto-research.timer
systemctl --user stop crypto-research.service
rm -f /home/pmglo/Projects/tradingview-crypto-lab/runtime/variants-enabled
systemctl --user disable --now crypto-variants.timer
systemctl --user stop crypto-variants.service
```

Se for necessário remover esta integração após aplicação, parar/desativar as
unidades, confirmar que são links para estas fontes de projeto, remover apenas
esses quatro links e fazer daemon-reload. Não remover histórico de investigação,
dados nativos, credenciais locais ou outras unidades. O FreqUI é parado pelo
`lab ui-stop`, independentemente dos timers.

Esta revisão é o registo sanitizado da integração do anfitrião. O projeto conserva
as fontes e recibos de execução. Trabalhos alheios no checkout principal não foram
alterados; a revisão foi preparada num worktree separado. Hooks e assinatura
YubiKey permanecem ativos. Push/merge não fazem parte deste pedido.

## Extensão autorizada: observação demo e analista

Ainda em 22/11/2026, o proprietário pediu um agente que investigue, analise e
opere, usando fontes públicas e integrações existentes sem novas despesas. O
âmbito anterior exclusivamente demo foi preservado. Foi criada uma observação
prospectiva separada, não uma reclassificação das estratégias históricas rejeitadas.

O workload adicional é do projeto: `compose.forward.yaml`, classe
`DemoReference2010`, API/FreqUI em `127.0.0.1:8089` e SQLite nativa Freqtrade em
`forward/trades.dryrun.sqlite`. Sem novas aplicações globais ou credenciais de
corretora. Docker e o serviço existente não foram reconfigurados. Capital fictício
EUR1000, alocação nativa EUR900 e reserva EUR100; risco nominal EUR5 por sinal,
até duas posições Spot BTC/EUR/ETH/EUR 4h. Cooldown, StoplossGuard e MaxDrawdown
são proteções nativas; não garantem perda monetária máxima. A classe recusa live,
credenciais de corretora, outros pares e aumento do capital/posições configurados.

Foram ligados `crypto-analyst.service` e `crypto-analyst.timer` do `systemd/` do
projeto. O mecanismo reproduzível é `scripts/install-analyst.sh`. O timer verifica
às hh:05/20/35/50 Europe/Lisbon; uma revisão do modelo só ocorre quando há mudança
na evidência ou na revisão diária. O lock é partilhado com as rotinas anteriores;
uma execução concorrente é recusada. Limites: rotina 15min, serviço 16min, chamada
Codex 600s e contentor 1 CPU/2 GiB. O modelo não recebe socket Docker, passwords
da API, dados finais, nem capacidade de alterar código/ordens. Freqtrade é o único
executor determinístico. Variantes recorrentes continuam desativadas.

A auditoria derivada dos ZIPs nativos reconciliou 195 trades de desenvolvimento
(115 referência, 80 variante). Foram aprovados 17 testes e verificações de lint e
unidades. Saídas do modelo com contagens contraditórias foram recusadas e preservadas;
contagens estruturadas estão também restringidas ao ledger nativo no schema.
O último relatório válido é indicado em `reviews/LATEST.md`, sem promover propostas.
Os recibos sanitizados estão em `reports/forward-runtime-verification.json` e
`reports/analyst-runtime-verification.json` do projeto. A execução de `crypto-analyst.service` terminou com sucesso às 14:57:50 WET;
a repetição manual sem mudanças devolveu SKIP. Às 14:58 WET, os próximos disparos
eram 22/11 15:05:00 WET (analista) e 23/11 06:16:44 WET (testes semanais).
Os valores atuais devem ser consultados nesses recibos/systemd; a agenda
semanal continua ativa, sem esperar por amanhã para executar manualmente.

A nova janela Brave foi autenticada localmente na demo e verificada com gráfico,
saldo e tabelas nativas. No primeiro recibo havia zero posições/trades: aguarda-se
um sinal fechado, sem fabricar operações. Passwords, perfis, capturas e SQLite
permanecem locais. Não foram alteradas preferências globais do browser.

O contexto macro/notícias/empresas/discursos ainda exige identidade e refs PIF
aprovadas. Pedido de provisionamento em `https://github.com/PedroMglo/PIF/issues/20`,
além da issue 19 para dados nativos. Não foram criados scrapers paralelos, alterado
o core PIF, reutilizadas identidades de outros projetos ou contratadas fontes pagas.
A falta de cobertura é declarada explicitamente nos relatórios.

Suspender apenas a extensão:

```sh
cd /home/pmglo/Projects/tradingview-crypto-lab
./lab demo-stop
systemctl --user disable --now crypto-analyst.timer
systemctl --user stop crypto-analyst.service
```

Retomar a demo com `./lab demo-start` e ligar novamente o timer com
`systemctl --user enable --now crypto-analyst.timer`. Para remover a integração,
confirmar os alvos e remover apenas os dois links crypto-analyst após os parar;
não apagar as bases/histórico ou links das outras rotinas. Esta documentação é o
registo da integração de sessão, e não uma captura dos dados/ambientes do projeto.

## Implementação do plano aprovado: watchdog conservador

Em22/11/2026, o proprietário aprovou implementar promoção automática apenas em
demo com gates, investigação15m/1h/4h e risco conservador: EUR2porentrada, EUR5
agregado, perda diária1% e drawdown5%. Continuam sem corretora/keys reais.

As novas fontes de `systemd/crypto-risk.{service,timer}` são do projeto e foram
ligadas ao gestor user, verificadas com systemd-analyze e ativadas. Verificação
a cada minuto, serviço oneshot50s/128MiB/CPU25%, independente do lock/tempo Codex.
Lê a API nativa local demo; em breach grava latch, pausa entradas, cancela ordens
de entrada e submete saídas nativas. Não simula fills nem mantém ledger de trades.
Faltando heartbeat por120s, callbacks recusam novas entradas e preservam stops.
Retoma só pelo comando explícito do proprietário `lab risk-resume --ack-resume`,
com carteira flat; nem meia-noite nem recuperação de preço removem o latch.

O workload Compose/estratégia/estado operacional permanece no projeto. A referência
histórica não foi editada; o perfil novo ConservativeDemo2010 foi aplicado somente
com carteira demo verificada flat. NativeCLI e SQLite permanecem os oficiais.
Nenhuma dependência/daemon global foi instalado ou reconfigurado.

Reproduzir: no projeto, systemctl--user link das duas unidades, daemon-reload,
enable--now crypto-risk.timer e start crypto-risk.service. Suspender o watchdog
com disable--now crypto-risk.timer deixa entradas bloqueadas quando o heartbeat
expira; parar a demo é uma ação separada `lab demo-stop`. Não remover histórico
ou outros serviços. A integração é registada neste worktree, preservando mudanças
alheias no checkout principal, com hooks e assinatura ativos.


## Agenda da campanha prospetiva v2

A implementação aprovada acrescenta `crypto-campaign.service` e
`crypto-campaign.timer`, com fontes no projeto. O instalador revisto é
`scripts/install-campaign.sh`: verifica e liga apenas as quatro unidades de risco
mais campanha e ativa os dois timers. O workflow diário corre às 07:35
Europe/Lisbon, com atraso até três minutos; oneshot limitado a 2h, CPU100%,
512MiB, cleanup dos jobs nativos e lock comum da investigação. Não interfere com
o watchdog por minuto. Sem fontes/calendário PIF aprovados, termina com recibo
WAITING_APPROVED_DATA_AND_CALENDAR, sem inventar períodos ou executar variantes.

A campanha só fixa os seus 90/30/30 dias depois de validar os datasets frescos
15m/1h/4h e o calendário. Só a variante selecionada pode abrir a avaliação final.
Após aprovação requer ainda pelo menos 30 dias e 50 trades em demo shadow
nativa separada; promoção/reversão usa RPC nativo e carteira flat. Não existem
novos serviços SQL, simuladores ou dependências globais. A proposta recorrente
Codex permanece desligada: exige o marcador de projeto
`runtime/campaign-investigator-enabled`; o instalador não o cria. O antigo timer
crypto-variants mantém-se desativado. A análise regular Codex continua independente.

Aplicar: `./scripts/install-campaign.sh` no projeto. Correr hoje:
`systemctl --user start crypto-campaign.service`. Suspender:
`systemctl --user disable --now crypto-campaign.timer` e
`systemctl --user stop crypto-campaign.service`. Para suspender geração, remover
apenas o marcador referido. O risco é uma rotina separada: parar a campanha não
remove o watchdog nem altera posições; parar o watchdog faz expirar o heartbeat
e bloqueia entradas. Retoma de uma pausa por risco exige reconhecimento explícito
do proprietário, nunca é feita por esta agenda. Não alterar lingering ou outros
serviços. Resultado efetivo e próximo disparo ficam no recibo sanitizado
`reports/implementation-runtime.json` do projeto.
