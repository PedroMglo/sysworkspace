# Contrato de entrega integral do Fedora

**Missão atual:** a instrução posterior de 24-10 promoveu a usabilidade a objetivo
principal. Seguir [UX-DELIVERY](UX-DELIVERY.md): implementar interface e percursos,
sem voltar a adiar com base em P3. O contrato abaixo conserva a baseline técnica,
segurança e limites de recuperação; não é uma nova fila anterior à UI.
**Atualização de 25-10:** a [experiência diária foi publicada e adotada no checkout
canónico](reviews/2026-10-25-ux-adoption.md). A retoma autorizou commits assinados;
as referências abaixo à suspensão e a P3 conservam o contexto histórico.

O objetivo é gerir e compreender a configuração persistente do anfitrião e da conta,
com uma fonte Git por recurso. Dados, credenciais e ambientes de projetos conservam
a sua gestão. Este contrato conserva o âmbito integral enquanto as entregas progridem.
Um catálogo navegável, zero diferenças num subconjunto ou CI verde não provam a
entrega integral. `coverage.complete` refere-se apenas ao âmbito que o comando
declara, nunca à totalidade deste contrato.

**Continuação pedida em 24-10:** o utilizador confirmou que a organização física
local é parte do fecho. A aceitação anterior da plataforma e da adoção seletiva
não encerrava a incoerência entre a worktree usada pela CLI e o checkout principal
ainda antigo. A [migração local](reviews/2026-10-24-local-organization.md) foi
aplicada: o checkout principal contém os onze domínios, a CLI aponta para ele e
as seis alterações de outra sessão estão intactas numa worktree própria. Nove
caches antigos foram guardados em local/ sem apagar ficheiros. Os testes completos,
scanners e benchmark passaram; o registo final está preparado e sem commit por
suspensão explícita posterior do utilizador. A publicação/CI desta proposta ficam
pendentes. Não implica merge em main ou deslocar caminhos obrigatórios do Linux.
A PR #18 foi entretanto integrada remotamente em 7d7ff23, com b57f720. As
alterações locais posteriores não fizeram parte desse merge e estão preservadas
para continuação; não se reescreve o histórico integrado.

A baseline validada de 24-10 após a intenção de arranque Ollama tem uma revisão
bruta, Coucou, excluída pelo utilizador. Das dezasseis originais, catorze decisões
estão concluídas nos âmbitos documentados, incluindo sete entradas mantidas apenas
observadas por escolha do utilizador; duas têm exclusão atual.
SourcePath, origem histórica e recuperação funcional não se tornam verificados
por uma decisão administrativa. AI Local/Symbiont ficam ignorados e preservados.
O conjunto original está revisto/validado; os commits assinados e a atualização
normal do remoto ficam autorizados pela condição do utilizador. A entrega deve
preservar os commits/documentação remotos e não implica merge. A aceitação funcional
P1 ficou registada após a publicação c1110b8 e dez checks remotos aprovados; a
[revisão P2](reviews/2026-10-24-final-configuration-review.md) está concluída no
âmbito auditado. A [adoção final no Fedora ativo](reviews/2026-10-24-native-adoption.md)
aplicou seletivamente HOME, a política PAM e a unidade base Ollama autorizadas e
retirou a definição sysctl redundante, com backups e verificação posterior. Os
23 tipos SELinux também foram alinhados por autorização própria. A análise física
da dock fica como acompanhamento separado, sem bloquear esta entrega, por
instrução posterior do utilizador. Publicação/CI finais e os limites de cada prova
continuam explícitos. Nem a contagem nem esta aceitação certificam toda a máquina.
[Contrato e evidência](reviews/2026-10-24-ollama-startup.md).

## Critérios de aceitação

| Critério original | Evidência atual | Estado / prova ainda necessária |
| --- | --- | --- |
| 1. Consultar componentes | list/inspect/audit/owners, proveniência RPM/uv/pipx/npm/Python user, importação explícita uv Python, preservação manual por entrada e captura sanitizada datada em manifests/observed | sete entradas ficam apenas observadas por escolha do utilizador e duas têm exclusão atual; origens/finalidades manuais continuam não verificadas nesses âmbitos; metadados não provam bytes |
| 2. Encontrar ficheiros | paths, fontes em onze domínios, localizações datadas de executáveis nas seis raízes inventariadas, boot externo e inspect --live que relaciona caminhos carregados com destinos declarados | implementado para os declarados/documentados e entradas publicadas; presença atual e restantes caminhos mantêm-se não inspecionados |
| 3. Identificar o gestor | contratos em OPERATIONS; writers declarados, runtime systemd e decisões explícitas de preservação/observação/exclusão, incluindo os 16 casos originais | responsabilidades de triagem revistas nos âmbitos documentados; instaladores históricos, conteúdo e configuração efetiva não se tornam conhecidos por essa decisão; origem RPM não prova propriedade de overrides |
| 4. Consultar dependências | fontes com evidência e snapshots systemd por unidade/componente, entrada/saída e Mermaid | parcial: leitura limitada aos membros e propriedades selecionados; não atribui cada relação a um ficheiro nem cobre toda a máquina |
| 5. Identificar o versionado | manifestos e classes do catálogo | implementado no âmbito declarado; observação não é requisito |
| 6. Identificar observado sem gestor | discover, coverage --pending e listas separadas de preservação/exclusão | mecanismo implementado e 16 decisões originais revistas; Coucou mantém exclusão explícita; novas observações podem reabrir revisões |
| 7. Comparar desejado/real | drift HOME/sistema/enablement/pacotes/repos/Flatpak/tooling, sete checks de rede, dois sysctl e flag S0ix NVIDIA derivados das fontes | parcial: regras próprias/zonas/socket/LLMNR global carregado, escalares kernel e parâmetro NVIDIA selecionados; restantes políticas efetivas, boot/contas/storage continuam pendentes |
| 8. Simular alterações | gestores, seleção de camadas/grupos/alvos e dry-run privilegiado; CLI recusa seletores ignorados/HOME temporário com outras camadas | implementado com limites; JSON só mostra comandos; não garante efeitos futuros de pacotes/serviços |
| 9. Consultar rollback | RECOVERY, journals legados, conflitos e recuperação real após reboot/cortes; HOME schema=3 inclui ownership, SELinux, ACL de acesso e user.* | comprovado nos atributos suportados; journals antigos não recuperam atributos históricos ausentes; namespaces de privilégio/integridade têm procedimento próprio; pacotes/tooling têm recuperação própria |
| 10. Reconstruir em isolamento | contentor Fedora 44 com HOME/suite/35 ficheiros system construídos; provas VM por cenário em VALIDATION, incluindo os grupos de ficheiros/ações, HOME, rede sintética, boot, sessão, autenticação/conta sintéticas, repositórios, bundle/API Ollama, Zram e enablement Ollama com sleep | comprovado apenas pelos hashes, versões dos helpers e consumidores de cada cenário; não é uma execução conjunta da instalação inteira; login físico/YubiKey, VPN/DNS/firewall integrais, instalação de raiz/rescue offline, firmware/UKIs, identidades, storage/dados, dispositivos e runtime manual completo conservam limites próprios |
| 11. Evitar regressões | suite, scanners, CI Python 3.12/3.14 e benchmark | verificar em cada alteração; testes não provam sozinhos a entrega integral |
| 12. Extensibilidade | fontes por domínio, mapeamentos e metadados autoritativos | implementado para tipos existentes; novo tipo exige adaptador e testes |

## Cobertura do sistema e integração

O critério 10 inclui também [power e unit-states](VALIDATION.md#ativação-systemd-runtime-e-renovação-das-provas--23-10-2026):
módulo SELinux/tuned nativos, duas recuperações interrompidas e preservação da
ativação systemd temporária, incluindo journals versão 1. As nove provas integrais
de ficheiros/ações foram repetidas após a correção do gestor partilhado.
O [ensaio CDI](VALIDATION.md#cdi-nvidia-com-consumidores-sintéticos--23-10-2026)
acrescentou depois dois ficheiros/ações com consumidores sintéticos: dez grupos/17
dos 34 ficheiros system. O [ensaio network](VALIDATION.md#onze-ficheiros-de-rede-e-serviços-nativos--23-10-2026)
acrescentou os onze ficheiros com serviços nativos e recuperação após paragem
explícita dos consumidores novos: onze grupos/28 ficheiros. O [ensaio session](VALIDATION.md#seis-ficheiros-de-sessão-e-greeter-nativo--24-10-2026)
acrescentou os seis destinos e consumidores nativos, restore-gdm e recuperação
após habilitação interrompida: doze grupos/34 ficheiros. Esse contador exclui HOME, pacotes/tooling, VPN autenticada,
toolkit NVIDIA e efeitos físicos.

A preparação do [ensaio real de sessão](adr/0025-native-greeter-test-bootstrap.md)
acrescentou dispositivos gráficos emulados verificados e artefactos públicos
fixados/assinados. O [bootstrap offline](VALIDATION.md#bootstrap-real-do-greeter-e-recuperação--23-10-2026)
passou depois instalação/idempotência e recuperação do inventário, biblioteca
C++ e confiança após interrupção/reboot, só no guest. O cenário session passou
publicação/recuperação dos seis ficheiros e IPC/superfície Quickshell nos três
boots. Autenticação de utilizador, aparência e fatores físicos continuam separados.
A comparação readonly encontrou uma divergência PAM do greetd entre Git
e o anfitrião. O utilizador escolheu depois manter password-auth já no Git como
alvo de reconstrução. A adoção final posterior foi autorizada especificamente e
aplicada com backup, sem mudar sudo/inscrições ou terminar a sessão atual.
[Decisão e limites](../domains/security/AUTHENTICATION.md).

SO/kernel/boot, contas/permissões/PAM/Polkit, pacotes/aplicações manuais, rede e
DNS/VPN/firewall/routing, segurança/atualizações, containers/virtualização do host,
hardware/energia/storage e desktop/conta pertencem ao objetivo. [COVERAGE](COVERAGE.md)
separa gestão, observação e lacunas por área. Sondas privilegiadas selecionadas não
provam todos os efeitos de autenticação, firewall ou políticas SELinux.

HOME tem rollback com backups completos e proteção de edições posteriores. O
[ADR 0009](adr/0009-durable-home-recovery.md) acrescenta recover, progresso durável
e exclusão de escritores novos, preservando alvos pending independentes. A prova
de processo e o cenário separado de dois cortes em VM Btrfs passaram, com âmbito explícito;
a recuperação privilegiada e estes fixtures não provam toda a conta ou a estação.

A CLI global está instalada seletivamente e foi verificada fora do checkout. As
fontes reorganizadas não foram aplicadas em massa. Os commits locais anteriores e
outros worktrees estão preservados. As fontes de d5e1da6 foram conciliadas com
main por alvo/contrato, sem fazer merge dos históricos ou aplicar à sessão;
ver [ADR 0003](adr/0003-reviewed-reconciliation.md). O utilizador autorizou commits
assinados e publicação de cada etapa estável, com continuação do desenvolvimento
depois. A [PR 16](https://github.com/PedroMglo/sysworkspace/pull/16) conserva o âmbito
da entrega em progresso; publicação e CI não provam a conclusão integral.
A [proveniência por âmbito](../domains/services/PROVENANCE.md) deriva fontes de
deployment e acrescenta associação RPM vendor opt-in, separadas de histórico,
integridade e política efetiva. Naquela etapa, a revisão tinha 235 pendências; metadados
novos não fecham automaticamente esses âmbitos. A atualização atual da fila está
na ordem de conclusão abaixo.

As PRs 16 e 17 foram entretanto integradas pelo utilizador. A instrução seguinte
suspendeu novos commits até pedido explícito; a implementação e os ensaios locais
continuam, sem publicar as alterações seguintes durante essa suspensão.
Em 22-10, o utilizador autorizou a continuação e aplicação das mudanças deste
objetivo, mantendo a proibição de commits. Essa autorização permite avançar com
planos concretos, validação e recuperação; não substitui essas verificações.
O pedido posterior de 22-10 autoriza os commits assinados e o envio da branch
para o remoto, para prosseguir com a worktree limpa; não autoriza merge.
Depois da publicação assinada de 9d9808c, o utilizador voltou a suspender novos
commits. A instrução posterior autorizou commits assinados e atualização do remoto
quando as 16 revisões originais estivessem concluídas e validadas. Essa condição
foi satisfeita; a entrega Git está em curso, sem merge. Os 12 commits documentais
remotos até 7b93aab são preservados como antecessores, incluindo as instruções de
P1/P2/P3. A existência de commits antigos sem assinatura não autoriza reescrever,
eliminar ou reassinar o histórico do utilizador. A nova sequência mantém os hooks
e a assinatura YubiKey, cuja interação local continua necessária.

A preparação Coucou foi validada sem escrita na estação e com publicação de
ficheiros literais/ativação HOME/rollback em VM. Não equivale a reconstruir a
aplicação. Por instrução posterior do utilizador, a reconciliação Coucou/Mochi
fica excluída desta revisão enquanto o projeto evolui nesta máquina: não alterar
fontes, preferências, provider ou componentes ativos para os conciliar com snapshots
antigos. As limitações anteriores ficam registadas, sem constituírem uma condição
de conclusão da reconstrução suportada do anfitrião. Na baseline anterior, o catálogo
tinha 2486 recursos/2243 relações e 250 referências/247 fontes em onze domínios;
havia 17 revisões de propriedade/política reportadas (16 após a exclusão Coucou),
com 65 decisões de preservação nativa revistas separadamente. As 113 políticas locais
têm [fonte e âmbito explícitos](adr/0013-application-local-state.md),
sem captura do restante estado ou mudança dos gestores dos ficheiros declarados.
O novo [input Zram](../domains/hardware/ZRAM.md) eleva o suporte declarado para
13 grupos/35 destinos; tem aplicação isolada e sem ativação. A prova anterior dos
12 grupos conserva os seus hashes: payloads/defaults são iguais, mas não constitui
reexecução dessas VMs com o helper alterado. O cenário novo tem prova própria.
O [arranque Ollama](reviews/2026-10-24-ollama-startup.md) acrescenta depois o
14.º grupo, apenas com enablement e sem novos ficheiros; tem prova própria com
consumidor sintético. A baseline corrente é 2493 recursos/2265 relações e
253 referências/250 fontes; as contagens anteriores nesta secção são históricas.
`inspect ai-local` localiza as responsabilidades externas documentadas e o
override global de afinação. Os drop-ins por atribuir e as revisões dos artefactos
continuam pendentes; referências a projetos não são adoção dos seus workloads.
As autoridades de fragmento/ativação dos dois serviços user e a implementação
da telemetria têm agora cinco relações verificadas em fontes Git externas fixadas.
Isso não prova os bytes instalados nem encerra as revisões dos restantes âmbitos.

Os candidatos oficiais das versões observadas de DBeaver/Docker Sandbox têm
receitas e verificação CLI de bytes/cabeçalho, sem instalação. As relações são
manuais e não efetivas; origem histórica, intenção e recuperação dos dados continuam
pendentes. [Contrato RPM](../domains/packages/MANUAL-RPM.md).

O [Ollama global](../domains/services/OLLAMA.md) tem agora componente, receita de
candidato upstream fixada e verificação de arquivo/membro em sandbox. O executável
coincidiu com o membro oficial. O serviço base tem agora fonte opt-in no gestor
system, com PATH público fixo, capture=false e parser nativo em sandbox. A unidade
base foi depois adotada seletivamente com autorização específica, daemon-reload e
sem restart; o servidor manteve o mesmo MainPID. O bundle completo passou
reconstrução/cliente e recuperação manual de
gerações num prefixo Fedora UID1000; os 19 regulares/nove links coincidem com os
nomes nativos esperados. O cenário VM passou depois bundle root/SELinux, conta
sintética, gestor system, API vazia antes/depois de reboot e rollback/recover da
unidade, em Enforcing, com tabelas ativas de contas/inventário RPM repostos.
A extensão em quatro boots passou também o drop-in de afinação, try-restart
ativo/inativo e recuperação depois de outra interrupção; as quatro preferências
carregadas em systemd e a API vazia não provam efeitos em inferência/GPU.
Instalador de produção, durabilidade do bundle, upgrade entre releases, identidade
e efeitos completos dos drop-ins reais e GPU/modelos continuam por provar. Essas
provas não
declararam instalação ou arranque. A escolha posterior do utilizador declara só
o enablement opt-in no grupo separado; AI Local continua ignorado e preservado.

A extensão do ensaio Ollama passou depois as três APIs GET do daemon nativo,
com versão fixada e modelos vazios, dois arranques e limpeza no contentor sem rede.
Fecha esse controlo vazio em UID1000; conta/systemd, instalação privilegiada,
SELinux dos restantes destinos de produção e inferência/GPU continuam separados.
[Prova e limites](../domains/services/OLLAMA.md#ensaio-do-bundle-completo-e-recuperação-manual).

`inspect netmap` reúne as fontes e responsabilidades do diagnóstico de rede;
o grafo inclui chamadas condicionais e ativação por timer com evidência. A prova
VM confirma default, Unit= e override sem iniciar os serviços sintéticos.
Drift isola erros de leitura por ficheiro quando um grupo falha, mantendo o
plano/apply estrito. O [alias Fedora /usr/local/sbin](adr/0012-fedora-local-sbin-alias.md)
tem agora resolução exata, confiança root e pin físico em novos journals, com
recuperação legada preservada. Não foi migrada a topologia nativa nem aplicado
o grupo network. A leitura autenticada da regra Polkit confirmou bytes renderizados,
modo e dono; o contexto SELinux difere do default apenas no campo user.
O lote posterior consultou quatro decisões para um sujeito local ativo: 0/0/2/2,
sem ações; outros contextos Polkit e o contexto SELinux completo permanecem separados. Esta etapa
não fecha essas políticas ou origens.

Ansible é prioritário para recursos globais sem gestor adequado. O piloto de
observação está validado; uma role de escrita exige recurso concreto e recuperação
testada. Preservar HOME/transações e evitar gestores concorrentes. Terraform/OpenTofu
exigem recursos concretos. Cockpit conserva as restrições existentes; UI ou
monitorização nova precisam de benefício demonstrado. Comparação em [TOOLS](TOOLS.md).

## Ordem de conclusão

O [contrato de metadados HOME](adr/0010-home-inode-metadata.md) foi implementado e
provado com SELinux enforcing e dois cortes em VM. A aplicação nativa anterior
de rede mantém o journal antigo, sem contexto histórico anterior à substituição;
não foi migrada nem transformada numa prova que não tinha. Journals novos usam
schema=3 e as limitações de namespaces/filesystems permanecem explícitas.

Esta é a fila do objetivo integral, não apenas da última etapa. A revisão de
responsabilidades já começou. As contagens medem a baseline publicada; novos
diagnósticos podem encontrar recursos ainda desconhecidos. Encerrar uma revisão
exige uma decisão sustentada de gestão, preservação, exclusão ou procedimento
manual; não exige transformar tudo em MANAGED nem forçar o contador a zero.

1. **Responsabilidades e cobertura.** A triagem das 16 entradas originais está
   revista: catorze decisões nos seus âmbitos e duas exclusões atuais. Coucou
   mantém a exclusão explícita. Os casos e números descritos a seguir registam
   a evolução e os limites; não são uma nova fila para adotar estado privado ou
   contrariar escolhas do utilizador. A [autoridade manual da
   unidade SSD](../domains/storage/OPTIONAL-SSD.md#autoridade-manual-consultável--24-10-2026)
   e os seus candidatos estão consultáveis, sem prova de conteúdo, efeitos ou
   recuperação nativa. A [instância UWSM](../domains/desktop/UWSM.md) tem associação
   RPM datada própria e inputs agrupados, sem provar bytes, autoridade sobre
   overrides ou ativação efetiva. Os dois Python têm
   [relatório uv explícito cruzado com links locais](../domains/development/PYTHON-RUNTIMES.md),
   sem probes automáticos, autenticidade do relatório, origem histórica ou bytes
   certificados; não são requisitos ou novas instalações. As [65 decisões nativas
   revistas](../domains/packages/OBSERVED.md)
   preservam os payloads RPM/base compatível, aceitam instalador histórico
   desconhecido e documentam recuperação manual e inputs não verificados. Não
   provam configuração efetiva nem reinstalam tudo da captura. Dez decisões de
   preservação de ficheiros regulares — [quatro scanners](../domains/development/NATIVE-TOOLS.md)
   [três nomes auxiliares KeePassXC/YubiKey](../domains/security/KEEPASSXC.md#três-entradas-auxiliares-locais--24-10-2026),
   [Bruno](../domains/development/BRUNO.md), [Lazydocker](../domains/containers/LAZYDOCKER.md)
   e [Copilot](../domains/development/COPILOT.md) — aceitam origem
   histórica desconhecida e preservam entradas sem novo requisito ou provider;
   recuperação nativa e restantes consumidores continuam não provados. Bruno/Lazydocker
   têm depois receitas de candidato e prepare de ficheiro/tar.gz sem execução ou
   instalação; [contratos e migração](adr/0026-manual-file-and-gzip-review.md).
   O download Bruno ficou por comprovar após dois timeouts, embora o programa
   nativo coincida com o digest publicado; Copilot conserva versão/origem por rever.
   O [recibo pipx selecionado](../domains/development/PIPX.md) associa catt ao pacote
   global sem executar a aplicação, exportar fontes privadas ou adotar o ambiente.
   A associação datada não prova bytes, autenticidade do recibo ou reinstalação.
   Três [decisões de links nativos](../domains/development/NATIVE-CLIS.md) juntam-se
   às dez de ficheiros regulares, sem provider inferido ou adoção dos destinos.
   Claude tem um candidato de ficheiro e correspondência com manifesto assinado
   verificado separadamente; prepare só verifica bytes, sem assinatura ou execução.
   Codex/HF e a escolha PATH conservam os limites explícitos de inspeção e recuperação.
   O [Copilot](../domains/development/COPILOT.md) tem depois candidato histórico de
   arquivo completo por hash, sem parser novo ou aumento do limite de membros.
   O ELF atual difere em tamanho e os diagnósticos isolados não confirmaram versão;
   não se impõe o candidato ao cliente ou se amplia o alvo HOME da aplicação.
   As [28 associações
   de ficheiros executáveis](../domains/packages/README.md#ficheiros-próprios-e-fornecedor-observado--24-10-2026)
   já têm writers declarados em todos os locais pendentes da observação; não
   ganham providers ou prova de integridade por isso. Três nomes da exclusão DMS
   anterior entram nessa contagem de ficheiros, sem reconciliação do projeto ativo.
   Dez unidades têm depois [fonte e ativação com autoridades declaradas](../domains/services/README.md#revisão-das-autoridades-declaradas),
   sem atribuir instalador ou provar conteúdo/estado efetivo. Duas decisões de
   [ativação pelos pedidos declarados](../domains/networking/DIAGNOSTICS.md#responsabilidade-de-ativação-pelos-pedidos-declarados--24-10-2026)
   reveem depois os requesters de netmap-dump/rede-vigiar, sem enablement próprio,
   novas ações ou prova de autorização/execução. A Stack tem depois um
   [pedido de reinício do Ollama](../domains/containers/AI-LOCAL.md#pedido-de-reinício-do-ollama-global--24-10-2026)
   com fonte pública fixada; não fecha a autoridade de ativação do daemon.
   Outputs gerados, source isolada e drop-ins sem autoridade completa continuam
   na fila. Os onze
   inputs autostart vendor têm depois [preservação nativa explícita](../domains/services/PROVENANCE.md#preservação-dos-inputs-vendor--24-10-2026),
   sem literal de ativação ou requisitos novos. Os outros inputs/generators,
   conteúdo/overrides e estado atual mantêm a revisão própria. Sete saídas fstab
   conservam depois administração/parâmetros locais, e o bootstrap privado do
   KeePassXC revê apenas o contrato create-only/application_writer já declarado;
   [procedimentos](../domains/storage/RECOVERY.md#preservação-administrativa-do-input--24-10-2026)
   e [âmbito privado](../domains/security/KEEPASSXC.md). Não são novos mounts ou
   declarações de ativação; a política literal privada continua desconhecida. Confirmar
   finalidade, origem disponível, gestor e âmbito restante, a atualidade/completude
   das observações e referências systemd ainda não inspecionadas. A copropriedade
   [RPM do network-generator](../domains/services/PROVENANCE.md#copropriedade-de-um-fragmento-vendor)
   foi revista por hashes coincidentes de ambos os providers; deixou de ser uma
   ambiguidade de associação, sem provar instalador, política completa ou ativação.
   Não atribuir origem histórica por nomes, hashes ou journals sem essa evidência.
   Onze inputs autostart globais têm depois [papéis e bytes vendor revistos](../domains/services/PROVENANCE.md#inputs-autostart-globais-revistos--23-10-2026):
   dez regulares e o symlink/alvo público ABRT coincidem com os cabeçalhos locais.
   Isso não atribui instalador, overrides HOME, assinatura ou ativação efetiva.
   As 14 decisões de ciclo de vida base/installer distinguem DNF/RPM dos âmbitos
   ainda abertos de origem, configuração e recuperação; a fila não é encerrada
   por essa atribuição administrativa limitada.
   Seis decisões de preservação MIME/Qt/Proton/rclone ficaram revistas, com os
   gestores anteriores dos subconjuntos preservados. Isso não prova os bytes,
   handlers/plugins efetivos, configurações privadas ou instalador histórico.
   O componente [user-directories](../domains/storage/USER-DIRECTORIES.md) revê
   o marcador de locale e mantém pacote/mapa no âmbito anterior. A ordem nativa
   de inicialização antes do mapa passou num HOME descartável; não cria novos
   requisitos, copia dados ou prova outro idioma/versão.
   Por decisão do utilizador em 23-10, os dez namespaces de ambientes e interfaces
   alternativos conservam estado local observado. [Contrato](../domains/desktop/ALTERNATIVES.md),
   sem novos pacotes/targets, ativação de sessão, captura ou limpeza.
   As quatro políticas [GNOME de estado privado](../domains/desktop/PRIVATE-ACCOUNT-STATE.md)
   preservam dconf, GOA, Evolution e o marcador inicial, sem chaves/contas desejadas.
   Dconf deixa de ser classificado apenas como gerado: a base user partilhada
   conserva SENSITIVE, sem leitura/exportação ou alteração da data da captura.
   Quatro políticas adicionais preservam Go, Matplotlib, Jadx e Lazydocker,
   sem executar ferramentas, instalar requisitos ou adotar ambientes/workloads.
   [Responsabilidades, paths e recuperação](../domains/development/GLOBAL-TOOL-STATE.md#go-matplotlib-jadx-e-lazydocker--23-10-2026).
   A revisão seguinte preserva o stamp de teclado GNOME, IBus, monitors.xml e
   o perfil LibreOffice, sem copiar dados, iniciar daemons ou mudar dispositivos.
   [Políticas e recuperação](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#teclado-e-monitores).
   Mozilla, Chrome for Testing e Warp têm depois preservação privada revista,
   sem abrir perfis, instalar clientes ou adotar ambientes de testes dos projetos.
   As raízes/versões efetivas e o histórico continuam separados da decisão.
   O namespace ROG conserva depois preferências/outputs na aplicação, sem mudar
   os dois pacotes opt-in ou tocar em energia/firmware; hardware-asus passa a ter
   domínio hardware explícito. [Âmbito e recuperação](../domains/hardware/README.md#preferências-rog-da-conta).
   Swaync/nwg-displays e PDF Arranger conservam depois configuração local, sem
   mudar máscaras, monitores, documentos ou a exclusão DMS/Coucou. Os controlos
   offline preservaram todos os recursos declarativos e as restantes filas.
   KIO/reciclagem/widgets Baloo têm depois quatro políticas de preservação,
   distinguindo confirmações, limites e estado do worker sem tocar em dados.
   [Âmbito e recuperação](../domains/desktop/PREFERENCES.md#kio-reciclagem-e-apresentação-baloo).
   Procps/top e Enchant têm depois preservação de preferências/comandos e
   listas pessoais, sem consultar processos ou palavras e sem mudar os
   subconjuntos HOME dos agrupamentos diagnóstico/documentos.
   As duas listas XDG de terminais e menus têm depois preservação local e
   precedências documentadas, sem escolher consumidor/terminal ou executar launchers.
   O restante autostart conserva depois gestão local, sem mudar os sete inputs
   HOME, o seed privado KeePassXC ou a revisão das unidades geradas; os exemplos
   nativos usam Solaar, mantendo a exclusão DMS/Coucou.
   Imsettings relaciona depois o input autostart já declarado com a preservação
   da seleção local; o drift seletivo confirmou um target sem diferenças,
   sem instalar métodos, alterar ambiente ou iniciar aplicações.
   ABRT/sealert têm depois preservação local revista, com reporting, relatórios
   privados, preferências da interface e política SELinux em âmbitos separados.
   [Procedimento e limites](../domains/system/DIAGNOSTICS.md); não há recolha de
   crashes/AVCs, migração de inputs ou execução de sugestões de correção.
   QtProject.conf, Yelp e Xarchiver têm depois preservação administrativa, com
   fontes públicas revistas e seleção dos subconjuntos anteriores intacta.
   [Âmbito e recuperação](../domains/desktop/PREFERENCES.md#diálogos-qt-documentação-e-arquivos).
   Não se abriram seletores, favoritos ou arquivos nem se instalou uma aplicação
   por existir um namespace observado.
   Em 24-10 o utilizador cancelou a remoção do LinuxToys, anteriormente adiada.
   A instalação atual fica preservada manualmente, sem ação de remoção pendente,
   requisito de reinstalação ou delegação da gestão de outros recursos.
   [Decisão e procedimento](../domains/automation/LINUXTOYS.md). A atribuição
   exige a evidência RPM publicada User; não lê o registo de ações da aplicação.
   A consulta de metadados confirmou o pacote instalado; nenhuma transação ocorreu.
   Hyprshell e Crossnote têm depois preservação administrativa, com fontes
   upstream e fronteiras de launcher/notebooks documentadas; não se executam
   ações, previews, scripts ou geração. Os pacotes com esses nomes exatos não
   constam da consulta RPM, sem inferir ausência global ou promover instalações.
   O utilizador escolheu depois preservar os sete nomes restantes da conta apenas
   como estado observado. [Decisão e desconhecidos](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#sete-nomes-preservados-por-decisão-do-utilizador--23-10-2026).
   Não há novos requisitos, fontes ou captura; a única configuração ainda na fila
   é Coucou, excluída desta reconciliação. Naquela etapa, os 66 pacotes, 40 unidades
   e 52 nomes executáveis mantiveram as suas dimensões de revisão.
2. **Aplicações e geração.** Validar a integração gráfica suportada que os
   sandboxes não provam. Kitty é uma alternativa opcional, com fallback e input
   de tema manual, sem requisito de instalação ou ativação automática; a
   [decisão revista](adr/0014-terminal-theme-seeds.md#kitty-opcional-e-input-manual--22-10-2026)
   distingue ausência nos locais suportados de estado de outras sessões. Uma
   adoção futura exige seleção/parser próprios. A reconciliação
   DMS/Coucou/Mochi, incluindo versão/provedor, preferências e componentes ativos,
   está excluída por instrução do utilizador, sem constituir bloqueio deste objetivo.
   O [ADR 0015](adr/0015-dux-namespace-migration.md) prepara os 24 mapeamentos
   canónicos, preferências convertidas e helper compatível. Essa preparação
   histórica não é aplicada agora ao projeto em desenvolvimento.
   A comparação nativa anterior registou nove diferenças; a gramática Dux revista resolveu
   o unknown de layout e o plano dos 35 targets concluiu. Esses resultados mantêm
   o âmbito histórico e não originam reconciliação atual.
   Os dois temas Neovim têm agora seeds com escritor DMS/Matugen e geração real
   isolada; o plano nativo seletivo preserva ambos sem alterações. A execução do
   editor e a incompatibilidade de paths do template instalado continuam por validar.
   GTK3/GTK4 partilham um seed sem reconciliar outputs existentes; o target GTK4
   satisfaz o import versionado num HOME novo. O ensaio carrega CSS nativo no seed
   e nos dois modos gerados, sem provar aparência ou aplicação na sessão ativa.
   Preservar Coucou/Mochi sem reconciliação, conforme a exclusão acima.
   KeePassXC é um bootstrap sem captura/reconciliação
   do ficheiro privado existente; a fonte genérica não prova a sua política efetiva.
   Atuin/OpenLogi têm agora [fragmentos TOML parciais](adr/0016-partial-toml-preferences.md)
   preparados; o plano nativo seletivo encontrou zero diferenças nas folhas/modos,
   sem escrita necessária. O consumidor/parser Atuin 18.12 passou depois em
   sandbox com a composição real, controlo negativo de tipo, idempotência e
   rollback; não executa código gerado ou lê histórico. TUI/comandos/sync e os
   efeitos OpenLogi continuam por validar. A
   unidade/ativação OpenLogi já têm [escritor único na aplicação](adr/0017-application-service-ownership.md);
   origem do fragmento, restantes drop-ins e efeitos reais continuam por rever.
3. **Rede e segurança.** Completar relações efetivas e verificadores determinísticos
   das políticas próprias VPN/firewall, DNS e IPv6. A prova IPv4 não prova o kill
   switch externo; leitura DNS não prova ausência de fugas. Rever o âmbito persistente
   de PAM/sudo/SSH/Polkit/YubiKey/SELinux e procedimentos privados necessários,
   sem testar bloqueios de login ou desconexões na estação.
   O cenário routing passou depois tráfego TCP marcado em veths entre namespaces
   sintéticos: LAN/VPN, perda da rota com timeout, controlo WAN sem dummy e IPv6
   independente. [Prova e limites](../automation/testing/VM.md#extensão-de-tráfego-tcp-sintético).
   Não instala clientes nem prova a política VPN/firewall/DNS da estação.
   O cenário network-dns passou depois resolved/dnsmasq nativos no guest: domínios
   root/split, A/AAAA, transporte DNS IPv6 e seleção genérica do diagnóstico, com
   limpeza runtime e reposição do inventário RPM. [Âmbito](../domains/networking/DNS.md).
   Não prova a política VPN real, DNSSEC/TLS, persistência ou ausência de fugas.
   O [validador firewalld](../domains/networking/FIREWALL.md) agora verifica as
   zonas candidatas com o parser oficial isolado no plan/preflight. A aceitação
   nativa e os controlos negativos não provam ruleset carregado ou tráfego/VPN.
   A VM firewall-zones passou depois com os dois XML, nftables e tráfego sintético
   IPv4/IPv6, três arranques, rollback e recover de publicação parcial consumida
   antes do reload. Recuperou os seis pré-requisitos sem atualizar/remover a base.
   Isso prova aquele percurso no guest 2.4.0; não o kill switch ou todo o firewall
   2.4.4 da estação. O bundle PAM foi novamente ensaiado após partilhar o helper.
   firewalld-platform referencia os inputs globais/overrides pelo contrato
   externo existente. Cinco definições vendor coincidem com digests RPM locais;
   a leitura autenticada posterior de nove caminhos confirmou bytes/modo/owner
   dos dois XML e ausência de direct.xml/cinco overrides selecionados. A contagem
   revelou entradas adicionais em policies/zones sem lhes recolher conteúdo;
   o levantamento posterior distinguiu dois backups .old e os XML docker e
   docker-forwarding. O link firewalld.conf aponta para firewalld-workstation.conf;
   a leitura exata do alvo confirmou o digest RPM, modo e owner. As regras efetivas,
   o writer histórico e a integridade/assinatura do artefacto continuam separados.
   A API nativa reportou origem vendor/defaults dos cinco objetos permanentes,
   sem acesso root ou conteúdos; runtime, disco/overrides e regras efetivas
   mantêm verificação separada.
   audit --probe firewalld_configuration consulta oito escalares do modelo da
   API nativa, com valores/formato filtrados, owner estável e leitura parcial
   explícita. É observação DYNAMIC; não há configuração desejada, drift/reconciliação
   automática ou prova de todas as opções/efeitos do daemon.
   [SSH local gerado](../domains/security/SSH-LOCAL.md) distingue o socket AF_UNIX
   e o alias runtime do template vendor, com consulta de metadados explícita e
   inputs documentados no contrato v259. Não copia outputs para /etc, infere
   listener TCP ou declara intenção de ativação; políticas privadas continuam separadas.
   O [procedimento authselect](../domains/security/AUTHENTICATION.md) e a VM
   authentication provam os quatro inputs, preview/seleção nativos, dois históricos
   de recuperação e interrupção antes da ativação. A extensão de pré-requisitos
   instala pam_u2f assinado no guest, verifica digest/loader/labels e recupera a
   baseline de pacotes. O cenário estendido provou com pamtester Fedora chamadas PAM
   e identidade sintética: password correta/incorreta e ausência de inscrição,
   repetidas após reboot, incluindo acct_mgmt nos casos positivos e recuperação
   das tabelas ativas de contas, sem alterar a estação. A extensão SSH nativa
   passou depois em loopback isolado com password correta/UID esperado e recusa
   específica da errada antes/depois do reboot, preservando o requisito U2F de
   system-auth. [Âmbito e recuperação](../domains/security/AUTHENTICATION.md#sessão-ssh-com-password-e-identidade-sintética).
   Consola/login gráfico, identidades reais, sucesso com chave, Cockpit e
   recuperação offline continuam por provar.
   O [mapa SSH](../domains/security/SSH.md) localiza quatro inputs externos e a
   unidade vendor. O filtro foi ensaiado com OpenSSH real isolado e recusa seleção
   vazia/ambígua. A atualização privilegiada posterior passou nas cinco sondas
   com Seahorse, sem alterações dos campos face à baseline de 20-10. Isto não
   prova contextos Match da estação, política/recuperação SSH ou autorização Polkit
   completas. Os conteúdos protegidos dos inputs permanecem uma revisão separada.
4. **Boot, contas, storage e hardware.** Definir intenção e autoridade onde só há
   observação; documentar e provar os procedimentos suportados de reconstrução e
   recuperação. Incluir mounts/UID/permissões, drivers, energia/suspensão e udev,
   com distinção entre ficheiros verificáveis e efeitos em dispositivos reais.
   O [check S0ix NVIDIA](../domains/hardware/README.md#flag-s0ix-nvidia-fonte-e-parâmetro-carregado)
   deriva o valor da fonte existente e lê um parâmetro carregado, sem NVML/modprobe.
   Fonte+runtime passaram nativamente; isso não prova capacidades, suspensão,
   consumo, initramfs ou reprodução do driver numa instalação nova.
   A [receita do SSD opcional](../domains/storage/OPTIONAL-SSD.md) separa regra,
   unidade/helper, parâmetros privados e fstab manual. Ansible prepara candidatos
   privados e tem ensaio sintético; não instala ou monta, nem reconcilia Coucou ou
   dados dos projetos. Adoção e recuperação nativa continuam por validar.
   [accounts](../domains/system/ACCOUNTS.md) documenta agora a conta de destino e
   acrescenta membros locais/grupos do processo e subid à sonda existente, sem
   adotar privilégios ou criar contas na estação. O cenário VM accounts prova
   criação/remoção/recriação de uma identidade sintética, preservação de ownership,
   ACL/xattr/contexto, intervalos locais e recuperação parcial após reboot.
   Identidades/fatores reais, outros backends e migração de IDs/dados continuam por provar.
   Inscrições, identidades, segredos e dados conservam procedimentos separados.
   O [ensaio storage-mounts](../domains/storage/RECOVERY.md) prova agora fstab e
   um filesystem Btrfs loop sintético, retenção de dados, rollback e recover após
   reboot; não adota as entradas nativas nem prova os discos e dados da estação.
   [boot-arguments](../domains/system/BOOT.md#ensaio-isolado-de-argumentos-bls) prova
   um marcador por grubby em quatro arranques, distinguindo estado persistente de
   runtime e preservando outros argumentos. Não prova bootloader/firmware/media,
   Secure Boot, UKIs, initramfs, novos kernels ou os drivers do anfitrião.
   O [cenário initramfs](../domains/system/BOOT.md#reconstrução-de-initramfs-em-isolamento)
   passou depois com dracut/lsinitrd nativos, quatro boots, consumo efetivo do
   candidato e reposição do inode/atributos após publicação interrompida. Isso
   prova somente o kernel/imagem convencional do guest; não a política física
   da estação ou a recuperação de firmware/bootloader.
   O [ensaio UEFI](../domains/system/BOOT.md#ensaio-uefi-e-indicadores-secure-boot)
   passou depois em dois boots com inputs públicos fixados, SecureBoot=1,
   SetupMode=0, lockdown integrity e SELinux Enforcing. QEMU usa cópias privadas;
   não se leu NVRAM da estação nem se alterou boot físico. A prova de indicadores
   não valida todos os elos de assinatura, UKIs, bootloader ou media de recuperação.
   O [ensaio bootloader-recovery](../domains/system/BOOT.md#recuperação-uefi-de-ficheiros-shimgrub)
   passou depois com cinco inputs ausentes, três RPMs assinados da mesma versão,
   quatro boots Secure Boot/SELinux, BLS/pacotes preservados, rollback com conflito
   e recuperação após interrupção posterior à transação nativa. A regeneração
   explícita evita alterações BLS descobertas no primeiro ensaio. Não prova
   instalação de raiz, interrupção dentro de DNF ou recuperação offline/media.
5. **Pacotes, ferramentas globais e integrações externas.** Confirmar origens
   manuais e disponibilidade das fontes/versões necessárias à reinstalação.
   A consulta posterior confirmou metadados RPM/DNF dos 40 external-native e
   o único input config LLVM coincidente com o cabeçalho local. [Âmbito](../domains/packages/OBSERVED.md#atualização-dirigida-das-bibliotecas-externas--23-10-2026).
   Não prova histórico, consumidores ou outros atributos e não fecha essas dimensões.
   Quatro decisões condicionais passaram depois a mostrar lifecycle DNF/RPM em
   39 observações, sem duplicar wireguard-tools já externo. Exigem todas as razões
   publicadas coincidentes; há 53 políticas com base/installer e as mesmas 66
   revisões de pacotes. [Âmbito e consulta](../domains/packages/OBSERVED.md#ciclo-de-vida-externo-condicionado-à-evidência--23-10-2026).
   [ChatGPT desktop](../domains/development/CHATGPT-DESKTOP.md) tem agora grupo
   manual/opt-in e dois seeds públicos no domínio development. A VM passou bootstrap,
   idempotência, rollback e recover, sem instalar a aplicação. O alias da observação
   histórica é preservado. HTTP403, autoridade independente da chave, recuperação
   do pacote/perfis e bytes instalados mantêm limites explícitos; o RPM local maior
   que 512 MiB não passa a candidato suportado pelo revisor. [Evidência](reviews/2026-10-24-chatgpt-bootstrap.md).
   As [políticas próprias DNF](../domains/packages/POLICY.md) passaram fisicamente
   para packages sem mudar payload/destino/grupo. libdnf5 fornece a consulta isolada
   e os dois verificadores derivados, incluindo bypass configurado. Listas adicionais
   não são adotadas; ausência de repo não cria um requisito. Plugins, flags de uma
   futura transação, disponibilidade, instalador e efeitos continuam separados.
   A conciliação do [FAB global](../domains/development/FABRIC-CLI.md) preserva a
   preferência pública preparada noutro checkout e acrescenta pedido Python uv
   portátil e seleção exata de ferramenta. Plano HOME zero e dois recursos ok
   no drift não provam reinstalação, autenticação ou recursos remotos. A política
   local não inventa uma observação na baseline anterior nem fecha outras revisões.
   Delimitar a configuração global de containers/libvirt e overrides de serviços
   externos. Os três [componentes do anfitrião](../domains/containers/HOST.md)
   reúnem agora 47 unidades, 23 caminhos externos e uma fonte daemon.json Docker/NVIDIA
   revista e opt-in. O [contrato Docker](../domains/containers/DOCKER-CONFIG.md)
   usa o gestor system exclusivo, captura proibida e parser no plano/preflight;
   composição NVIDIA e recuperação são ensaiadas em isolamento. A comparação
   nativa posterior confirmou bytes/mode/owner de daemon.json e metadados de três
   unidades; o contexto difere do default no campo user e não foi alterado.
   Adoção, flags, atributos completos/contexto e GPU/runtime continuam por validar,
   assim como a política efetiva libvirt.
   O cenário VM docker-daemon passou depois publicação/labels, parser assinado,
   backup/rollback, edição posterior e recover em Enforcing, com reposição do
   inventário RPM do cenário, sem daemon, runtime GPU ou workloads. A prova não
   substitui instalação completa de Docker/NVIDIA ou a revisão da configuração
   efetiva da estação.
   O cenário VM libvirt-usb-access passou depois publicação privilegiada, NSS/parser,
   labels, reboot, idempotência, rollback, edição posterior e recover. Repôs o
   grupo sintético/tabelas ativas, sem provar acesso USB/ACL ou passthrough reais.
   Quatro políticas da conta preservam namespaces containers/libvirt/Boxes/virt-viewer
   sem gerir os seus dados ou acrescentar pacotes. Candidatos na cache DNF para os
   dez requisitos globais não provam artefactos disponíveis ou reinstalação.
   A [regra USB libvirt](../domains/containers/LIBVIRT-USB.md) tem fonte system
   opt-in revista, separada de montagens e guests. A ordenação nativa 99 fica
   preservada; ACL, SELinux e passthrough efetivos continuam por validar, sem
   atribuir a esta regra o controlo completo do runtime.
   Os nove inputs libvirt têm providers RPM associados e o âmbito system usa
   sockets modulares QEMU na observação datada. A comparação autenticada posterior
   com o verificador RPM passou nos nove ficheiros, com scripts/plugins desativados
   e cabeçalhos estáveis. Preservam-se os defaults em DNF/RPM, sem os copiar para
   Git; configuração efetiva, SELinux e intenção de ativação continuam separados.
   Manter explícitas as responsabilidades externas desconhecidas, sem interpretar
   desconhecido como ausência. AI Local/Symbiont ficam ignorados por escolha atual;
   não os reconciliar, desativar ou eliminar. Workloads, imagens,
   volumes, ambientes e dados dos projetos continuam nos respetivos gestores.
6. **Reconstrução e recuperação em isolamento.** Confrontar a matriz de
   [ensaios VM](../automation/testing/VM.md) com os grupos/perfis suportados,
   falhas, idempotência, rollback/recover e limites por hardware/filesystem.
   Journald, HOME portable, performance, peripheral-rules, routing, firewall-zones, storage-mounts, boot-arguments, initramfs, uefi-boot, bootloader-recovery, authentication, accounts, package-repositories, ollama-service, libvirt-usb-access e docker-daemon têm provas
   delimitadas, acrescidas dos cenários power, unit-states, nvidia-cdi, network,
   session, zram, ssh-generator, chatgpt-repository e ollama-startup. Construir os
   35 ficheiros dos 14 grupos no contentor não prova a sua instalação conjunta,
   os efeitos físicos ou uma reexecução das VMs históricas com o helper atual.
7. **Adoção local controlada.** Para cada fonte preparada que precise de instalação,
   rever consumidores, destino Linux, permissões/SELinux, plano, backup e recuperação;
   verificar depois só a alteração autorizada. A organização física do Git já cobre
   onze domínios. Paths obrigatórios Linux e históricos de recuperação permanecem;
   não mover a máquina para imitar o Git nem aplicar todas as fontes em massa.
   A consulta posterior de 21 executáveis HOME encontrou 20 conformes e perfil
   diferente desta branch, mas igual ao commit local 1825ba7 de fix/dms-estabilidade.
   [A conciliação](../domains/hardware/PROFILES.md#comparação-do-helper-entre-branches--23-10-2026)
   deve preservar esse trabalho e consumidores; nenhuma versão foi aplicada.
   A fonte do helper global foi depois conciliada com d47b66f, sem copiar os
   consumidores Coucou/DMS, alterar destinos ou executar ações. Passaram 26 testes
   da CLI, cinco de layout e drift nativo selecionado zero. A instalação existente
   não foi atribuída retroativamente a um journal novo desta intervenção.
   A autorização de continuação desta sessão cobre as mudanças revistas deste
   objetivo; preservar seleção, preflight, backups e possibilidade de recuperação.
   A adoção seletiva de desktop-doctor, atalhos e contexto sysworkspace já passou
   com backup HOME/schema=3, plano posterior zero e preflight rollback, sem reload.
   Em 22-10, helper perfil e perfil-sessao também foram instalados seletivamente,
   com parser nativo, plano posterior zero e preflight rollback; não houve execução
   do helper ou recarga do gestor. A leitura posterior encontra a unidade já sem
   recarga pendente e com os settings selecionados atualizados, sem ação nossa ou
   atribuição do momento/autor; os efeitos de energia/IPC continuam por validar.
   O plano integral anterior tinha
   19 diferenças; não foi repetido sobre Coucou, nem autoriza aplicação em lote.
   Em 24-10, a adoção final selecionou 144 alvos HOME, preservando 49 alvos
   DMS/Coucou/Mochi e três integrações excluídas; mudou apenas um comentário Kitty,
   com segunda aplicação sem alterações e preflight de rollback aprovado. Uma
   transação system de três ficheiros aplicou as decisões específicas PAM/Ollama
   e retirou a definição sysctl repetida, só com daemon-reload. O Ollama manteve
   PID/estado e os valores kernel 20/100 foram preservados. 12 verificadores,
   seis intenções de ativação, 30 unidades e doctor passaram nos âmbitos declarados.
   Os dois ficheiros RPM Fusion equivalentes conservam uma exceção vendor de
   bytes: bootstrap estrito recusaria essa diferença; não foi executado ou relaxado.
   Backups e [resultado real](reviews/2026-10-24-native-adoption.md) estão documentados.
8. **Integrações maduras e contratos.** Reavaliar as lacunas concretas contra a
   comparação de [ferramentas](TOOLS.md). O piloto Ansible é de observação; uma role
   de escrita só se justifica com recurso sem gestor adequado e recuperação provada.
   Atribuir um único escritor por recurso e conservar restrições Cockpit. Instalar
   todas as ferramentas ou introduzir Terraform/OpenTofu sem recursos não é requisito.
   O [bootstrap RPM](../domains/packages/REPOSITORIES.md) passa a delegar ficheiros
   no motor system existente, sem sudo install avulsos nem novo escritor Ansible.
   Criação exclusiva, preservação de publicações independentes e recuperação após
   saída abrupta têm testes temporários e [prova privilegiada em três boots](../domains/packages/VALIDATION.md):
   12 ficheiros, SELinux, rollback e recuperação de staging/publicação independente.
   A comparação nativa passou em dez regulares e dois aliases públicos revistos,
   sem escritas. Isto não prova DNF, scriptlets, disponibilidade ou confiança de chaves.
   A revisão seguinte dos 17 destinos declarados encontrou nove associações de
   cabeçalho RPM, incluindo terra-release versus terra-gpg-keys; oito providers
   permanecem não estabelecidos. Não há release RPM em grupos.pacotes e o
   bootstrap mantém create-or-verify, sem tomar posse de atualizações vendor.
   [Fronteira e limites](../domains/packages/REPOSITORIES.md#providers-rpm-e-fronteira-do-bootstrap--22-10-2026).
9. **Aceitação e entrega Git.** Confrontar os doze critérios acima com evidência
   atual, rever documentação/paths, segredos, compatibilidade e performance.
   A condição posterior das 16 revisões está satisfeita. Concluir commits coerentes
   com assinatura/hooks, publicar e verificar CI/PR e respetiva revisão, preservando
   o trabalho remoto. Merge só por pedido. Testes verdes ou publicação não fecham, por si,
   as lacunas anteriores.

   O [guia de restauro](RESTORE.md) foi revisto para seleções explícitas e passou
   o exemplo MIME portable num HOME temporário com idempotência/rollback. O
   [contrato CLI](adr/0023-layer-selector-contract.md) recusa flags antes ignoradas
   e impede que target-home sugira isolamento de pacotes/system. A suite de 9d9808c
   passou 1431 testes nativos/Fedora, incluindo as políticas dos namespaces
   partilhados e a rejeição de metadados desconhecidos. O input de ambiente
   passou o generator nativo isolado, precedência sintética e rollback; isso
   não fecha os restantes critérios.

   A [PR 18](https://github.com/PedroMglo/sysworkspace/pull/18) reúne a continuação,
   ainda em rascunho e sem merge. O novo protocolo HOME passou provas adicionais
   de preservação de identidade após unlink interrompido, em processos e VMs.
   O utilizador aprovou a [referência versionada do benchmark](adr/0024-versioned-restoration-benchmark.md):
   os limites absolutos/relativos mantêm-se, a base antiga continua medida e a
   alternativa não pode contornar uma regressão entre contratos iguais. Os ensaios
   locais e os dez checks remotos passaram para 9d9808c. A revisão XDG posterior
   passou 64 testes direcionados e permanece sem commit, respeitando a suspensão.
   A [revisão áudio](../domains/desktop/AUDIO.md) acrescenta duas políticas de
   preservação e bloqueia novos targets convencionais de cookies PulseAudio;
   passou 59 testes direcionados e 1437 testes completos nativos/Fedora, com
   scanners e benchmark nos limites. Não há novas fontes desejadas ou mudanças
   da sessão. Estas etapas locais ainda não têm validação remota própria.
   A calibração por si não altera revisões, políticas críticas ou restantes provas
   de reconstrução pendentes acima.

Alterações críticas na máquina e merge continuam a exigir autorização explícita.
Preparação no Git e diagnósticos não autorizam aplicação automática dessas mudanças.

## Revisão final obrigatória e propostas opcionais posteriores

O pedido adicional de 22-10-2026 está em [POST-DELIVERY-OPTIMIZATION](POST-DELIVERY-OPTIMIZATION.md), já integrado na branch desta PR. **Manter a ordem dos nove itens anteriores**: correções antecipadas só perante defeito essencial comprovado; após fechar a missão principal, executar a revisão final obrigatória de duplicações, relações efetivas, precedências, symlinks, resíduos e coerência do Fedora versionado, com evidência e segurança; só depois avaliar funcionalidades opcionais como edit/explain/impact, checkpoints limitados, cleanup read-only, changes, adopt, completions e TUI. Não antecipar refactors opcionais nem aplicar limpeza/configurações críticas sem autorização.

## Adenda posterior à missão principal: consistência do Fedora e simplicidade de uso

**Orientação de 24-10-2026.** O modelo de utilização simples pretendido está em [DAILY-WORKFLOW](DAILY-WORKFLOW.md): utilização pessoal sem obrigações Git, gestão declarativa apenas de recursos adotados, consulta a pedido, alterações permanentes seletivas e recuperação com limites explícitos. Os exemplos de `edit`, `explain`, `impact`, `changes`, `cleanup` e `checkpoint` são **propostas**, não comandos existentes; a implementação é diferida e não atrasa esta missão.

**P2 obrigatório, depois de P1 e antes de declarar esta PR pronta:** executar a [revisão final da configuração da máquina](FINAL-CONFIGURATION-REVIEW.md), de acordo com a [fila P0–P3](POST-DELIVERY-OPTIMIZATION.md). Cruzar o Git com o estado efetivo autorizado do Fedora e analisar principalmente **fontes/writers duplicados, configs com precedências erradas, symlinks partidos ou indevidos, serviços/timers/autostarts duplicados ou mal iniciados, dependências/owners incorretos, ficheiros/links legacy obsoletos, permissões e SELinux**. Confirmar cada problema antes de corrigir; cada correção deve ter âmbito, plano, testes e recuperação. Não interferir com serviços/projetos excluídos.

**Não se trata de otimização genérica de performance** (CPU, memória, bateria, gaming ou benchmarks); o objetivo é **higiene, organização, integridade e consistência da configuração gerida**. Os testes de desempenho do próprio motor, já exigidos pela missão principal, mantêm-se inalterados. Se não houver acesso/autorização para verificar o Fedora real, registar a parcela não verificada e **não** afirmar que o PC está otimizado. Alterações críticas, remoções e merge continuam sujeitos a autorização explícita.

**Ordem:** primeiro P1, antecipando apenas correções críticas comprovadas (P0); depois P2 obrigatório; por fim P3 opcional, segundo benefício e risco. Não abrir agora trabalho de UX/refactor/limpeza que atrase a missão principal.
