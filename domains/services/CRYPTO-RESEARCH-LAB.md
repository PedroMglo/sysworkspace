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
Nenhum resultado promove um bot a trading. Só o webserver FreqUI está ativo,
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

**Estado desta sessão:** fontes preparadas; aplicação não confirmada. A ferramenta
de execução rejeitou `systemctl --user link` com `Operation not permitted`, e a
política granular recusou elevação. A consulta autorizada `systemctl show --user`
conseguiu ler a versão 259.10-1.fc44 do gestor. Isto é uma limitação de autoridade
da sessão do agente, não evidência de falha do bus do anfitrião. A seleção do
utilizador para ajustar permissões não tornou o comando de escrita disponível na
verificação repetida. Não declarar timer ativo ou próximo disparo efetivo.

Agenda prevista, sem ativação confirmada: 23/11/2026 às 06:15 Europe/Lisbon,
acrescida do atraso aleatório. O próximo disparo real deve vir da propriedade
`NextElapseUSecRealtime`, depois de a instalação ser executada com acesso adequado.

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
