# Mapa e diagnóstico de rede

`sysworkspace inspect netmap` reúne o exportador privilegiado, autorização
Polkit, comando `rede` e as duas unidades da conta. O diagnóstico existe para
consultar a rede; não é o gestor de VPN, firewall ou routing. Os ficheiros
declarados mantêm as suas fontes em files/ e home/ deste domínio, através dos
mapeamentos autoritativos system.json e files.json. Não há cópias novas dos inputs.

## Responsáveis e fluxo

| Recurso | Responsabilidade confirmada nas fontes |
| --- | --- |
| netmap-dump.service | Unidade oneshot; invoca o exportador privilegiado; system.py gere o fragmento, sem ação enable declarada |
| netmap-dump | Exporta diagnóstico root para /run/netmap; dados observados, sem adotar políticas |
| Regra Polkit selecionada | Autoriza a operação de diagnóstico no âmbito do seu conteúdo; mudança de autorização exige revisão própria |
| rede | Ferramenta da conta gerida por manage.py; pode solicitar start do exportador quando load_netmap recebe refresh=True |
| rede-vigiar.service | Executa rede vigiar; não tem enablement independente declarado |
| rede-vigiar.timer | Configura o serviço de mesmo nome por default systemd; o link para timers.target é intenção de ativação HOME |
| protonvpn-app.service | Unidade de sessão distinta; invoca o wrapper Proton. Não faz parte do exportador nem autoriza gerir a conta VPN |

`invokes` e `may-request-start` têm evidência literal nas fontes revistas e
effective=false. A segunda é uma chamada condicional: não prova autorização,
sucesso, execução histórica ou execução em todas as consultas. O grafo de
dependências pode atravessar estas relações; não transfere ownership nem alarga
automaticamente a seleção de deployment. Alterar uma relação no catálogo não
altera a máquina. O [contrato de timers](../services/README.md#quem-pode-ativar-um-serviço-por-timer)
separa default da fonte, Unit= explícito e relação efetiva reportada pelo systemd.

Uma consulta pkcheck com detalhes unit/verb não executa a operação de unidade.
Na versão nativa inspecionada, a autoridade recusou esses detalhes a um chamador
não privilegiado. Isso não prova falha da regra nem ausência de autorização para
o pedido real do systemd. Não iniciar/reiniciar o exportador para contornar a
limitação, ativar agentes ou revogar caches como teste. O
[contrato pkcheck](https://polkit.pages.freedesktop.org/polkit/pkcheck.1.html)
distingue autorização, challenge e erro; uma leitura indireta não atribui a decisão
a um ficheiro nem exclui outras regras/autorização temporária.

### Comparação dirigida da regra instalada

Em 21-10-2026, uma leitura autenticada e limitada ao ficheiro declarado confirmou
o SHA256 dos bytes produzidos por system.wanted, incluindo @USER@, e root:root
0644. Verificaram-se pais root sem escrita de terceiros, ficheiro regular sem
seguir symlink final e metadados estáveis durante a leitura; só hash/stat/contexto
SELinux saíram do subprocesso privilegiado. O conteúdo não foi capturado.

O contexto observado era unconfined_u:object_r:etc_t:s0. matchpathcon com modo
file explícito indicou system_u:object_r:etc_t:s0: tipo, role e range coincidem,
mas o campo user difere. Não se alterou o label nem se atribuiu causa histórica.
O gestor system invoca restorecon -F quando escreve; igualdade de bytes/modo
neste diagnóstico não prova igualdade do contexto completo, política efetiva
SELinux ou comportamento de uma futura escrita/recuperação.

A tentativa separada de quatro consultas pkcheck através de sudo -n não devolveu
resultados estruturados; não há decisão allow/deny a atribuir aos casos. A leitura
do ficheiro também não prova que polkitd tenha carregado esses bytes, que a regra
tenha sido avaliada ou que todos os contextos active/local sejam autorizados como
pretendido. A limitação anterior do chamador não privilegiado permanece distinta.
Não se iniciou, reiniciou ou avaliou o exportador para obter esta evidência.

Em 22-10-2026, o lote autenticado com chamador root devolveu 0/0/2/2 para
netmap start, netmap restart, netmap stop e sshd start. O sujeito foi um processo
UID 1000 da sessão Wayland local ativa, confirmado pelo logind e identificado por
PID/start-time/UID; identidade e metadados de sessão mantiveram-se. Os dois primeiros
pedidos foram autorizados. O código 2 dos restantes indica autenticação/agente ou
interação necessária, não recusa absoluta. Não se passou --allow-user-interaction,
registou agente, revogou caches ou executou operações systemd.

A ajuda instalada anuncia --details, mas esse binário recusa-a com código 126;
--detail foi confirmado antes de repetir o lote. O primeiro lote inválido não
avaliou autorizações. Os resultados finais são decisões da autoridade para aquele
sujeito/instante; não isolam a contribuição de um ficheiro, excluem outras regras
ou provam contextos remotos/inativos/outros utilizadores. A autenticação sudo do
diagnóstico é distinta das decisões Polkit consultadas.

## Consultar sem executar o diagnóstico

```sh
./sysworkspace inspect netmap
./sysworkspace paths netmap --json
./sysworkspace dependencies netmap --mermaid
./sysworkspace inspect netmap --live --json
./sysworkspace dependencies service:user:rede-vigiar.service --reverse --live --json
./sysworkspace drift --component netmap --system-group network --json
```

As consultas do catálogo, systemctl show e drift não iniciam estes serviços.
`--live` relaciona fragmentos/drop-ins carregados com destinos declarados, sem
provar os bytes ou que todos os settings efetivos são conhecidos. Ficheiros sem
leitura ou com pais symlink recusados ficam unknown. Se o plano estrito de um
grupo falhar, drift compara separadamente os outros alvos selecionados através
do mesmo gestor, sem sudo. O alias Fedora exato /usr/local/sbin → bin tem agora
resolução restrita a diretórios root confiáveis; outros pais symlink continuam
recusados. O plano mostra o destino físico, sem migrar diretórios ou backups.
[Contrato e recuperação](../../docs/adr/0012-fedora-local-sbin-alias.md).
Um resultado parcial não é ausência de configuração nem autorização de apply.
Para atualizar o export, usar separadamente o procedimento de leitura já
revisto em [VPN](VPN.md), com os limites de autorização e frescura ali descritos.
Não executar rede collect/vigiar ou iniciar serviços como teste de catálogo.

Em 21-10-2026, uma consulta de leitura confirmou Triggers de rede-vigiar.timer
para rede-vigiar.service, com a unidade carregada e sem reload pendente. Essa
observação não muda a intenção do Git. As origens históricas e restantes
overrides das unidades continuam sob revisão; o catálogo não as declara RPM
nem presume propriedade integral por existir um fragmento versionado.

## Pedidos de ativação e observação de 22-10-2026

inspect de cada unidade apresenta activation.request_routes, derivado apenas das
relações confirmadas já existentes: timer, Wants/Requires, OnFailure ou pedido
condicional de código revisto. Inclui origem, condição e evidência; effective=false.
After/Before, WantedBy de [Install], hipóteses e observações live não entram nessa
projeção. A lista não é exaustiva, não atribui autorização e não gera uma ação
enable/disable. coverage mantém a revisão de intenção quando ela não está declarada.
related_procedures liga a unidade aos guias dos componentes que a incluem, sem
escolher outro writer ou ampliar os alvos de aplicação.

| Unidade | Consulta systemd selecionada | Contrato no Git |
| --- | --- | --- |
| netmap-dump.service, system | loaded, static, inactive/dead; nenhum TriggeredBy reportado | Fragmento system; rede pode pedir start com refresh=True; sem enable declarado |
| rede-vigiar.service, user | loaded, static, inactive/dead; TriggeredBy=rede-vigiar.timer | Fragmento HOME; o timer pode pedir execução; sem enable independente |
| rede-vigiar.timer, user | loaded, enabled, active/waiting; Triggers=rede-vigiar.service | Fragmento e link timers.target.wants HOME |

Os três reportaram NeedDaemonReload=no e RefuseManualStart/Stop=no. Estes campos
não provam autorização Polkit ou execução histórica. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)
distingue static de disabled; [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)
explica que [Install] só produz efeitos através das operações/links de enablement.
Não foi iniciado, parado, habilitado ou recarregado nenhum serviço.

Os dois serviços reportaram o drop-in comum service.d/10-timeout-abort.conf,
respetivamente em /usr/lib/systemd/system e /usr/lib/systemd/user. inspect --live
--origins associou ambos ao RPM systemd 259.10-1.fc44 x86_64. Uma leitura dirigida
desses dois ficheiros públicos coincidiu com os digests SHA-256 do RPM. Isso não
prova os settings mesclados, a versão carregada ou o instalador histórico dos
fragmentos locais. O timer não reportou drop-ins. Não copiar os defaults vendor
para Git nem atribuir os overrides locais ao pacote systemd.

O drift seletivo encontrou seis recursos ok, zero drift persistente, uma regra
Polkit unknown por falta de leitura atual e três unidades excluded por não terem
um enablement próprio declarado. O unknown não substitui a prova autenticada
anterior nem permite concluir conformidade atual ou ausência da regra.

## Alterar, validar e recuperar

Usar paths para localizar a fonte exata. Os ficheiros HOME/links usam manage.py
plan/apply por alvo, backups e rollback/recover existentes. O exportador,
fragmento root e Polkit usam o gestor system.py, com o seu plano, preflight e
transações. Preparar alterações no Git não autoriza aplicar o grupo network à
estação. Alterações de autorização ou políticas críticas exigem autorização
explícita; não usar a execução do diagnóstico para contornar essa fronteira.

Validar offline com check.py, a suite e o grafo. O ensaio VM prova a derivação de
triggers perante systemd real, usando unidades sintéticas inativas e um marcador
que não é criado; não executa o diagnóstico nativo. Os testes de rede já existentes
mantêm o isolamento. Recuperar apenas a transação afetada conforme
[RECOVERY](../../docs/RECOVERY.md). Os dados em /run e relatórios da conta não são
configuração desejada, não entram no Git e não são restaurados como política.

## Responsabilidade de ativação pelos pedidos declarados — 24-10-2026

A ativação de netmap-dump.service permanece controlada pelo pedido condicional
do comando rede; a ativação de rede-vigiar.service permanece controlada pelo
pedido do timer rede-vigiar.timer. Esta é a decisão administrativa explícita
para os dois serviços declarados, sem gestão independente do seu enablement.
As duas relações unit-request-activation-authority em manifests/catalog.json
são a fonte desta decisão; ficheiros, comandos, timer e link mantêm os seus
mapeamentos anteriores. Não existe uma nova ação enable/disable/start/reload.

inspect apresenta request_activation_review e activation.policy_authority,
incluindo requester, fonte autoritativa, gestor, rota com evidência, data e limites.
A revisão só se projeta com uma rota declarada confirmada e a fonte completa
do serviço e do requester, sem outro responsável de ativação. Uma relação
inferida, After/Before, um fragmento parcial ou um pedido isolado sem esta decisão
não fecham a revisão. Retirar a rota ou introduzir uma autoridade concorrente
faz falhar a validação; retirar só a decisão reabre a revisão administrativa.

O comando usa o gestor HOME; o timer, o seu fragmento HOME e link de ativação
continuam com manage.py. O fragmento root do exportador continua com system.py.
paths e dependencies permitem localizar essas fontes, sem aumentar a seleção
do plano de um serviço para os ficheiros do requester. O catálogo revê a
responsabilidade sobre o pedido, não a autorização Polkit, conteúdo carregado,
sucesso ou periodicidade efetivos, todas as rotas possíveis ou estado das
aplicações. activation.declared continua vazio para os dois serviços e
activation_intent conserva not-declared: não se inventou enablement próprio.

As regras systemd de [timers](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
e [unidades](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html)
explicam o pedido do timer e a separação de [Install]; não demonstram a política
carregada nesta máquina. Ollama, templates, generators e serviços de projetos
conservam as suas revisões separadas. Não se copiou configuração ou diagnóstico
nativo para esta decisão.

Para alterar o comportamento, editar a fonte indicada por paths e rever o plano
do gestor correspondente, com os testes e recuperação acima. Para alterar apenas
a decisão administrativa, rever a relação do catálogo e executar check.py e a
suite, sem aplicar configurações. Reverter a decisão reabre a fila; não restaura
nem altera estado de execução. Backups, journals, locks, permissões e destinos
Linux existentes mantêm os seus contratos.

## Performance e entrada central

`sysworkspace network status|diagnose|benchmark|routes|firewall|vpn|optimize|diff|validate|rollback`
integra consultas pontuais e medições sem outro gestor. [Guia e limites](PERFORMANCE.md)
e [auditoria de 04-11-2026](../../docs/reviews/2026-11-04-network-audit.md).

## Erros parciais e leitores do export — 21-11-2026 (#37/#41)

As consultas de default/active zones propagam agora o erro ao shell pai, mesmo
quando as consultas seguintes passam. O formato de sucesso é preservado.
O exportador recolhe com umask 077 e publica diretório 0750 e ficheiros 0640,
incluindo stderr/status. A unidade seleciona NETMAP_GROUP=@USER@, o grupo privado
da conta desta estação, confirmado antes da aplicação. Noutro anfitrião rever
esse grupo e os leitores; não assumir que o nome do grupo coincide com a conta.
Uma execução standalone sem NETMAP_GROUP conserva o GID do processo.

A política não produz resumo público: leitores sem autorização recebem ausência
de acesso, não um firewall vazio. A troca de diretórios conserva o mecanismo
existente; não oferece snapshot atómico a leitores que abram vários ficheiros
através de uma troca. Não altera regras de rede. Para recuperar, usar o journal
system da aplicação selecionada e voltar a produzir o export com a versão revista.
