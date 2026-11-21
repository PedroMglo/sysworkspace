# Dock, crash da sessão e perda de Internet — 25-10-2026

Estado: falhas confirmadas, guardas experimentais instalados e sessão inicial validada.
**Guardas gráficos instalados para ensaio autorizado e carregados numa nova
sessão normal; ensaio físico e causa da intermitência USB4 continuam pendentes. VPN recuperada no
ensaio autorizado e confirmada pelo utilizador com kill switch reativado;
causa anterior ainda desconhecida.** Commits suspensos por instrução do utilizador. As PRs #23/#24 já estavam integradas; o checkout canónico foi
atualizado por fast-forward para `2fb9516`, sem criar commits ou aplicar
configurações Fedora. Esta continuação está isolada na branch
`diagnostico/dock-hyprland-20261025`.

## Evidência e limites

Horas UTC/WET. Recolha posterior aos acontecimentos, sem reprodução física.

| Hora | Evidência selecionada | Conclusão e limite |
| --- | --- | --- |
| 17:56:37–42 | Router UGREEN `1-2`, controlador PCIe xHCI, buses 9/10, hubs, Ethernet, áudio e armazenamento enumerados. | A dock chegou a enumerar USB nesta ligação; não prova utilização de todos os periféricos. |
| 17:56:43 | Router, retimers e árvore USB desaparecem. | Desconexão lógica espontânea: o utilizador confirmou depois uma única ligação do cabo, sem o retirar ou mudar de porta. |
| 17:57:26–31 | Dock e árvore USB reaparecem. | Recuperação observada, sem intervenção deste diagnóstico. |
| 17:57:37 | UCSI: `GET_CURRENT_CAM command failed`. | Aviso confirmado; isoladamente não identifica a causa da perda de USB. |
| 17:57:39 | Hyprland PID 6966 recebe SEGV; crash handler termina em ABRT. Stack: `CWorkspace::isVisibleNotCovered` → `refocusLastWindow` → `CLayerSurface::onUnmap/onDestroy`. | Crash real no tratamento de superfícies/foco; a presença de plugins não prova responsabilidade deles. |
| 17:57:41 | Novo processo Hyprland com `--safe-mode`. | O supervisor abriu o ambiente de recuperação; a fonte HOME não foi apagada. |
| 17:58:20 | Modo seguro termina com SEGV em `Aquamarine::CDRMBackend::flushAsyncCommitEvents`, durante destruição do backend. | Segunda falha, no encerramento; não confundir com o primeiro crash. |
| 17:58:42 | Sessão normal lê `~/.config/hypr/hyprland.lua`. | Depois: zero erros de configuração, painel e externo ativos, este a 3440×1440/240 Hz. Não demonstra estabilidade futura. |
| 18:02:14, 18:03:31, 18:04:08 | Proton: `LocalAgentError: Tokio(Kind(UnexpectedEof))`, estado Error e reconexão. | Falha real de comunicação com o agente; não é apenas o ícone da app. |
| 18:04:19–42 | Timeouts do agente; daemon regista tentativas WireGuard UDP sem handshake bem-sucedido. | Serviço ativo/dispositivo activated não prova transporte funcional. Causa ainda por determinar. |
| 18:04:34–45 | Desconexão pela UI e remoção da ligação kill switch permanente; utilizador relata recuperação de Internet. | Decisão do utilizador. Este diagnóstico não desligou nem reativou VPN/kill switch. |

Na observação atual: dock autorizada, USB4 20 Gb/s × 2 lanes, NVM `64.c1`,
árvore USB presente. A regra existente do root port `0000:00:01.2` já está em
`power/control=on`: não há evidência para a duplicar ou desligar autosuspend
globalmente. [USB4 no kernel](https://docs.kernel.org/admin-guide/thunderbolt.html)
explica a distinção entre túneis e autorização. O episódio anterior de router
autorizado sem USB permanece documentado em [HARDWARE](../HARDWARE.md);
a recuperação de hoje não demonstra que essa intermitência foi corrigida.

O utilizador confirmou depois que ligou uma única vez e não retirou o cabo
na queda registada; descreve três resultados recorrentes: tudo detetado,
apenas monitor ou nada detetado. O workaround relatado envolve desligar dock
e portátil e voltar a ligar por uma ordem específica. Não foi repetido neste
diagnóstico. Os retimers/router desapareceram antes da árvore USB, sem um
suspend/resume ou erro AER correspondente na janela de kernel consultada.
Isto confirma perda lógica espontânea, sem identificar cabo, alimentação,
controlador, firmware ou driver como causa. O aviso ASPM de reconfiguração
aparece na reconexão posterior e não demonstra por si uma avaria.

BIOS observada: HN7306WV.316, data DMI 18-03-2025. A página oficial
[ASUS HN7306WV](https://www.asus.com/in/supportonly/hn7306wv/helpdesk_bios/)
consultada em 25-10 disponibiliza BIOS 318 (04-08-2026, também por EZ Flash)
e PD Firmware V2.14.0.001 (15-12-2025, utilitário Windows 11 24H2), este
associado a compatibilidade PD. São candidatos a avaliar, não correções
comprovadas: a versão PD instalada permanece desconhecida e o changelog
não confirma esta falha USB4. Não se transferiu/executou firmware, iniciou
fwupd (estava inativo), preparou discos ou alterou boot. Uma eventual
atualização exige revisão própria de modelo, versão, alimentação, método
suportado e recuperação; não executar o utilitário Windows através de Wine.
A regra do root port continua on/active e os restantes elementos relevantes
estavam auto/active, sem modificação de energia.

## Guardas gráficas: preparação e ensaio local autorizado

Pacotes: Hyprland `0.56.2-3.fc44`, Aquamarine `0.15.1-1.fc44`, da origem COPR
já usada. A verificação `rpm -V` da baseline passou. As duas guardas foram
posteriormente instaladas após autorização específica, como registado abaixo;
plugins e fontes HOME ativas não foram modificados.

O [código Hyprland da versão instalada](https://github.com/hyprwm/Hyprland/blob/efb50993780079460b0cbed1363e2166a2de1d9f/src/desktop/Workspace.cpp#L382)
verifica o monitor, mas desreferencia `m_activeWorkspace` sem verificar se existe.
A instrução na posição do crash acede a nulo + `0x20`: consistente com esse
caso, sem inspeção completa do estado C++ no core. A proposta mínima local
devolve false se faltar o workspace ativo. Não é a refatoração upstream #16140
nem uma alegação de compatibilidade dessa refatoração com os plugins locais.

Aquamarine tem uma [correção oficial de conector nulo](https://github.com/hyprwm/aquamarine/commit/fc77bd58a2c9ef6d0760a7c9c3b7b6670f956f28).
A stack de encerramento coincide com a [issue #383](https://github.com/hyprwm/aquamarine/issues/383);
a guarda não consta do ficheiro da tag 0.15.1 consultado. Não afirmar que resolve
o primeiro crash, CRTC, hotplug ou enumeração USB.

Fontes públicas exatas, hashes, licenças e patches estão na
[receita](../../domains/desktop/recipes/hotplug-guards/README.md). Ambos passam
`git apply --check` nas fontes completas. Funções mínimas extraídas foram
compiladas isoladamente com UBSan: os casos anteriores disparam o trap nulo,
os guardados passam e preservam casos válidos. Os executáveis sintéticos
desativam core dumps. Estes testes de funções **não** validam RPM completo, GPU ou ABI/plugins;
os builds e verificações adicionais estão descritos abaixo.

Os SRPMs exatos foram recuperados e ambos os RPMs foram construídos em
Fedora isolado. A validação de instalação/reversão passou fora da sessão ativa; a
revisão da confiança/assinatura precede qualquer adoção explícita. Os RPMs
anteriores estão disponíveis; a sessão de recuperação deve ser preservada. Não
substituir `/usr/lib64` manualmente, carregar artefactos de uma worktree ou
reiniciar a sessão para demonstrar uma correção. Conservar o modo seguro.

A API COPR identifica os builds `10966333` (Hyprland) e `10994850`
(Aquamarine). Os URLs em srpm-builds devolveram HTTP 404, mas foi possível
recuperar os SRPMs exatos nas pastas fedora-44-x86_64 desses builds. Ambos
passaram a verificação SHA-256 e OpenPGP com a chave já confiada na estação,
fingerprint `97e23476c89635135407c7d5e9ba41342c4b2995`. Os ficheiros C++
selecionados nos arquivos desses SRPMs coincidem exatamente com as fontes
upstream revistas. O empacotamento original foi preservado, incluindo o patch
Fedora existente do Hyprland. Fontes, chave, hashes e releases candidatos
estão na receita; não se usou a spec mutável atual da branch de desenvolvimento.
O build completo Aquamarine terminou em imagem Fedora isolada. O RPM candidato
é `aquamarine-0.15.1-1.sysworkspace1.fc44.x86_64`; SHA-256
`40994b97614bc569666c6571f1e618b773178f45d6fda0c90616c9a28960bd06`.
Preserva SONAME e os 1212 nomes exportados; os 66 requisitos RPM encontram
providers no anfitrião. Não mudou paths/modos/owners/links do pacote, excluindo
links build-id, e não contém scriptlets. São comparações estáticas: não provam
ABI semântica ou estabilidade real. O build completo Hyprland também terminou:
`hyprland-0.56.2-3.sysworkspace1.fc44.x86_64`; SHA-256
`7f49708000c9e9895268f16aa7057c219724ec01bf698e2d562c4167483d3951`.
Os três subpacotes que correspondem aos instalados preservam paths, modos,
owners e links, excluindo build-id, sem scriptlets próprios.

A consulta nativa de dependências RPM sobre o conjunto exato dos cinco
subpacotes, numa raiz somente de leitura, não encontrou problemas; não executou
transação nem validou confiança. Uma comparação inicial manual não resolvia
requisitos de ficheiros corretamente; foi substituída por este resultado nativo.
O candidato foi compilado com Hyprutils 0.14.3, versus 0.14.2 na máquina.
A execução isolada do payload RPM com a biblioteca 0.14.2 verificada do
anfitrião e a Aquamarine candidata passou `Hyprland --version` com resolução
antecipada de símbolos. O loader confirmou as duas bibliotecas exatas; o ABI
string declarado coincide. Isto verifica carregamento inicial, não semântica
ABI, plugins carregados, desenho ou hotplug real. A informação de versões
impressa pelo binário inclui valores de compilação; não substitui a confirmação
do loader. Até esta fase de build não se tinha instalado qualquer candidato no anfitrião.
Os builds originais continuam sem assinatura; cópias foram depois assinadas
com uma identidade dedicada aprovada para o ensaio local.

Foram também transferidos e verificados os cinco RPMs originais instalados
(Aquamarine, Aquamarine devel, Hyprland, Hyprland devel e Hyprland UWSM), com
assinaturas da origem atual. Ficam privados em local/ para preparar uma
reversão exata de pacotes; não são backup de dados, estado de aplicações ou
efeitos arbitrários de scriptlets. A compilação usa rede apenas na fase de
dependências; a fase de compilação foi executada com network=none.

## Instalação e recuperação ensaiadas fora do anfitrião

O ensaio descartável partiu dos cinco RPMs originais assinados, instalou as
cinco candidatas e preparou/executou um downgrade para os originais. Usou DNF5
nativo, transações guardadas/replay, sem rede na execução e sem mounts do HOME,
GPU ou sockets da sessão. Os candidatos sem assinatura foram primeiro
recusados pela política RPM `all`. Só **cópias dentro do container** receberam
uma chave OpenPGP de teste, criada nesse ambiente e descartada com ele.
Os digests do payload mantiveram-se; os RPMs candidatos na worktree continuam
inalterados e sem assinatura. A confiança do anfitrião não foi modificada.
`gpgcheck` e `localpkg_gpgcheck` ficaram ativos.

A transação preparada continha apenas cinco upgrades/substituições; a de
recuperação apenas os cinco downgrades/substituições. O inventário RPM
completo voltou exatamente ao estado anterior ao ensaio, incluindo versões
alheias, e `rpm -V` dos cinco pacotes passou antes, depois e após recuperar.
Isto prova o percurso de pacotes nesse container, não uma sessão DRM, plugins,
hotplug físico, triggers de outro ambiente ou recuperação de trabalho pessoal.

A primeira tentativa detetou git-core em falta na imagem de ensaio; a
preparação dessa imagem foi completada por DNF com assinaturas, sem mudar o
anfitrião. Outra tentativa revelou que `--store` não copiava os RPMs locais
@commandline para packages/. Foram colocadas cópias verificadas nos caminhos
que o DNF já tinha declarado; não se alterou o JSON nem se ignoraram problemas
de dependências/assinatura. A repetição completa passou.

O [plano de adoção](../../domains/desktop/recipes/hotplug-guards/ADOPTION.md)
explicita o conjunto exato, a decisão de confiança, uma sessão nova acordada,
a saída para pacotes da origem e a recuperação. O utilizador autorizou depois a assinatura/confiança local e os cinco RPMs.
A transação nativa terminou applied/verified: só essas cinco versões mudaram,
com `rpm -V` válido. A chave pública e hashes estão na receita; chave privada
fora do Git. O journal RPM experimental tem ID
`5d7ed7bdd21f4bb38ac31e0d131a37d5` e é consultável pelo histórico existente.
Os cinco RPMs anteriores assinados foram preservados por root para recuperação.
Não houve reinício da sessão: PID/início/inode do compositor mantiveram-se.
O binário novo passou `--version`. O utilizador abriu depois uma sessão nova:
sem safe-mode, executável e Aquamarine corrigidos carregados, Hyprutils 0.14.2
original, DMS ativo, hypr-desktop/hyprbars presentes, monitor a
3440×1440/240 Hz e zero erros de configuração ou coredumps visíveis do novo PID.
A verificação das bibliotecas usa path/inode/dispositivo do mount; não confunde
o st_dev lógico do subvolume Btrfs com o dispositivo mostrado por maps.
Isto valida arranque/desenho inicial, não hotplug ou estabilidade continuada. VPN, kill switch e Tailscale mantiveram as interfaces; não se
alteraram políticas de proteção. Firmware e reset da dock continuam excluídos.

## VPN: diagnóstico e ensaio delimitado

App `4.18.8`, api-core `5.8.11`, daemon `0.13.8`. O launcher existente consegue
aplicar os cinco patches de compatibilidade em memória: `--check` passou sem
abrir a app ou gravar o seu status. Estas versões ainda não foram validadas ao
vivo em `TESTED`, que não foi ampliado por um teste estrutural. Estes patches
não prometem corrigir handshake/agente. Não acrescentar reinícios que escondam
o erro sem recuperar transporte.

As regras próprias IPv4 5190/5200 estão presentes e só selecionam a marca
Tailscale. Isto não comprova o percurso durante a falha, IPv6, firewall ou DNS.
Erros resolved durante remoção das interfaces podem ser consequências do
encerramento; não comprovam a causa primária de handshake.

Procedimento delimitado, autorizado e executado pela app oficial:

1. Guardar localmente só as escolhas de protocolo, Proton Protocols e servidor
   necessárias para recuperação, sem exportar conta, credenciais ou perfis.
2. Manter as políticas de proteção escolhidas. Ligar pela app oficial a um
   servidor alternativo com as opções atuais. A repetição da falha pode cortar
   Internet; não iniciar este teste em segundo plano sem acordo específico.
3. Verificar transporte/handshake, agente, rotas IPv4/IPv6, DNS e pedido HTTPS
   sem credenciais, por exemplo `https://fedoraproject.org/`. Não usar só o estado
   NM/serviço nem publicar IP público.
4. Se falhar, consultar alternativas realmente disponíveis nesta versão e
   testar uma de cada vez, preservando o kill switch. A Proton recomenda
   [ensaiar TCP quando UDP falha](https://protonvpn.com/support/udp-tcp), mas não
   assumir suporte Linux a partir de opções de Android/Windows nem gerar
   configurações manuais com credenciais.
5. Registar resultados sanitizados; restaurar escolhas iniciais se não resultar
   e explicitar o estado final da proteção. Parar após falha sustentada, sem
   criar outro loop de reconexão.

Às 19:21:48, após autorização explícita de uma janela de até dois minutos,
a app ligou a outro servidor em Espanha. Conservaram-se Smart, Proton Protocols
beta, IPv6 e as opções DNS; não se alteraram regras próprias, firewall ou
Tailscale. O kill switch já estava desligado antes do ensaio e o agente não
alterou essa opção. A aplicação criou as suas interfaces/rotas/DNS dinâmicos,
como parte normal da ligação; isso não é uma edição de política persistente.

Aos 13 s: rotas IPv4/IPv6 selecionaram proton0/tabela Proton e o pedido HTTPS
sem credenciais devolveu 200. Aos 86 s: pedidos HTTPS forçados a IPv4 e IPv6
devolveram ambos 200; DNS mostrava as duas famílias, tailscaled ativo e regras
próprias 5190/5200 presentes. Não se recolheram IP público, tráfego ou identidades.
As sondas ativas terminaram dentro da janela. A leitura passiva seguinte do
journal não encontrou UnexpectedEof, timeouts ou estado Error durante o
intervalo visível; não constitui prova de estabilidade a longo prazo.

A ligação funcional ficou ativa. O utilizador voltou depois a ligar o kill
switch e confirmou que tudo funcionava; a leitura de metadados mostrou
proton0, pvpnksintrf1 e tailscale0 presentes. Não se provocou uma quebra do
túnel para testar o bloqueio efetivo do kill switch. A recuperação da ligação
está confirmada; não se atribui a causa anterior exclusivamente ao servidor,
à rede, ao modo beta ou ao DNS, nem se fixa o servidor de teste no Git.

## Eventos históricos na análise

Esta branch acrescenta leituras às análises rápida, desktop e networking:
journal do boot atual nas últimas 24 h, até 32 eventos por consulta. Desktop
lê só PID/sinal/data dos crashes Hyprland da conta atual. Networking seleciona
três padrões de falha do serviço Proton e retém apenas código/data; mensagens,
URLs e identidades não entram no resultado. Sem cores, credenciais, perfis VPN,
logs recursivos ou dados de projetos.

Eventos são achados confirmados **históricos**, sem alegar avaria atual ou
causa comum. Vazio não certifica ausência: retenção/permissões podem omitir
eventos. Limite atingido ou falha de leitura fica parcial/desconhecido. Não há
autenticação, daemon novo, botão de correção ou reconciliação automática.
Consulta por componente não amplia para eventos globais.

Leitura real desta branch: dois crashes Hyprland e onze eventos Proton,
agrupados em dois achados; o restante resultado continua parcial. A análise
anterior e `doctor` validavam declarações/transações, não procuravam estes
eventos nem certificavam a saúde integral. Estado normal agora não invalida
a falha anterior.

A versão publicada continua no checkout global. Esta melhoria fica preparada
na worktree enquanto os commits estão suspensos:

```sh
python3 /home/pmglo/sysworkspace/local/worktrees/dock-hyprland-20261025/scripts/workstation.py analyze --domain quick
```

## Recuperação e pendências

Validação executada nesta continuação:

- Suite completa final: 2057 testes, 27 dispensas, OK (345,64 s).
  As execuções anteriores 2056/27 e 2042/33 também passaram; não são a
  contagem usada como prova atual.
- Interface no ambiente opcional preparado: 142 testes, zero dispensas, OK
  (149,22 s); análise/navegação incluindo o novo percurso histórico: 5, OK.
- Leitores de eventos e guardas: 11 testes, OK; adapters/análise: 32, OK.
  A receita foi depois alargada para 8 testes próprios, incluindo cache sem
  overwrite, recusa no host e redirects HTTPS limitados, todos OK.
  A última seleção de eventos, análise e receita somou 41 testes, OK; inclui
  ausência de matches no journal sem a confundir com uma falha de leitura.
- Após a adoção: 53 testes selecionados de análise, interface, guardas e
  histórico RPM, OK (18,81 s). A sessão normal foi verificada no Fedora real.
- `check.py`, Ruff, Bandit, diff/links e política/scanner de segredos sobre a
  projeção pública, incluindo ficheiros novos: passaram.
- Análise rápida real: 232/232 leituras em cerca de 2 s, sem autenticação;
  dois achados históricos. Não são 232 garantias de funcionamento.

A primeira execução separada da UI usou o Python opcional do checkout canónico
sem preparar o runtime/scanners desta nova worktree e teve três falhas. O setup
fixado por hashes foi executado só na worktree e a repetição acima passou.
Não se alteraram os controlos nem se esconderam falhas com dispensas.

Não houve transação HOME/system de configuração. Houve uma transação RPM
experimental, com recuperação própria descrita no plano; não usar rollback HOME.
O plano offline Quickshell de 18-10 apontava para a versão já instalada:
metadados e RPM foram arquivados e a limpeza nativa não mudou pacotes.
Os detalhes e o caminho de recuperação estão no plano de adoção. Os seis ficheiros e o índice staged de outra sessão foram preservados.
Não publicar/adotar esta worktree automaticamente durante a suspensão.

A queda das 17:56:43 foi confirmada como espontânea pelo utilizador. Os dois
builds, a verificação nativa de dependências e o carregamento inicial isolado
passaram, assim como a instalação/reversão nativa isolada e a instalação
autorizada na máquina. Falta executar os ensaios de sessão gráfica/dock
acordados para a dock; a nova sessão normal já foi validada por leitura,
sem restart pelo agente. A preparação física encontrou dois volumes montados
pela dock e um bind mount adicional; referências e mountpoints privados
ficam em local/, sem leitura de dados de workloads. O ensaio VPN autorizado passou e o
utilizador confirmou a recuperação com kill switch reativado; a causa original
continua aberta. A assinatura/confiança dedicada e a adoção experimental foram autorizadas
e concluídas; os commits continuam suspensos. Antes de retirar a dock, verificar e
desmontar normalmente armazenamento em uso. Sem reset, unbind/rescan ou corte
de energia com dados montados. Um período estável não garante que a
intermitência desapareceu.


A preparação física autorizada encontrou zero processos abertos pelo fuser,
mas a leitura de metadados de namespaces confirmou um bind mount independente
read-only do SSD num container. Zero descritores abertos não prova que todas
as montagens foram libertadas. Não se desmontou qualquer volume, terminou
processos, parou containers ou retirou cabos. A libertação desse mount exige
revisão de propriedade; não intervir em workloads por inferência. O ensaio
físico mantém-se separado da entrega UX e da nova missão Security Center.
