# Aceitação funcional e revisão de coerência — 24-10-2026

Estado: **P1 funcional validada no âmbito declarado; P2 em curso; P3 diferido**.
Esta revisão não certifica uma imagem integral da máquina nem conclui o objetivo
principal. A análise física da dock foi adiada pelo utilizador até voltar a estar
disponível. A única mudança na máquina nesta revisão foi o alinhamento de 23
tipos SELinux, autorizado explicitamente; conteúdos e restantes atributos ficaram
preservados.

## Aceitação P1

Os doze critérios de [DELIVERY](../DELIVERY.md#critérios-de-aceitação) têm
capacidades e evidência no âmbito suportado: consulta, paths, gestores, relações,
classificações, descoberta, drift, planos, recuperação, reconstrução isolada,
regressões e extensibilidade. O catálogo não converte observações em requisitos.

Os quinze commits assinados até [c1110b8](https://github.com/PedroMglo/sysworkspace/commit/c1110b8db48977de0e21668cdfa40f19bd63c60d)
preservam os doze commits documentais remotos. Os dez checks de push/PR passaram,
incluindo a auditoria estrita após atualizar apenas filelock para 4.2.1. Cada job
Python executou 1831 testes: 49 dispensas em 3.12 e 48 em 3.14, no Ubuntu. O ensaio
Fedora, os testes nativos e as provas VM conservam os seus âmbitos separados.

Sete exemplos offline dos novos guias passaram com JSON válido. Os três planos
JSON mostram `execute=false`: só apresentam comandos, sem executar gestores,
validar destinos ou simular efeitos. A CLI global funcionou fora do checkout; os históricos legíveis não
reportaram recuperação pendente. As consultas live selecionadas Tailscale/routing
ficaram completas; drift Tailscale: oito conformes, zero diferenças/unknown e uma
exclusão. Estes números não medem toda a estação.

## Baseline P2 e limites

Foram comparados **147 dos 196 alvos HOME**, preservando 49 alvos ligados à
exclusão DMS/Coucou/Mochi. Resultado inicial: 138 conformes, oito diferenças e um
namespace externo preservado sem seguir o seu symlink. Os sete links incluídos
correspondem ao manifesto e têm destinos existentes: cinco ativações e duas
máscaras `/dev/null`. Os dois links DMS/dsearch ficam na exclusão.

Dos **35 ficheiros system**, 32 correspondem à fonte, modo e owner; os três
restantes estão discriminados abaixo. A leitura local autenticada confirmou os
dois XML firewalld, a regra Polkit netmap e o sudoers YubiKey, sem guardar os seus
conteúdos. Os quatro tipos SELinux também correspondem à política dos caminhos.

Nas **30 unidades selecionadas** não há `NeedDaemonReload=yes` ou carregamento
ausente inesperado. As seis declarações enable/disable correspondem ao estado
observado. Isto não transforma execução dinâmica em drift, nem prova ausência
de todos os arranques duplicados. Os **12 verificadores determinísticos** existentes
passaram: regras próprias, zonas, Cockpit, LLMNR, opções DNF, dois sysctl e S0ix.

As 37 sondas limitadas devolveram 34 resultados disponíveis. A consulta geral de
SSH, os nomes do diretório Polkit e as tabelas nftables ficaram indisponíveis sem
privilégios; a regra Polkit própria tem confirmação independente acima. O âmbito
de boot permanece parcial. Nada disto significa ausência de políticas ou recursos.

Os 19 destinos públicos de bootstrap de repos/chaves foram consultados sem
instalação: 16 correspondem aos hashes/modos/owners desejados, incluindo dois
aliases revistos. Os dois ficheiros RPM Fusion diferem em bytes mas têm opções
INI equivalentes e passam a verificação do cabeçalho RPM local, sem scripts.
`vscode.repo` está ausente e a consulta libdnf5 não encontra o ID code no contexto
suportado; pertence ao grupo opcional dev, sem bootstrap ou pacote instalado por
esta revisão. Não se transforma esta ausência num erro de toda a máquina ou numa
autorização para instalar. A verificação RPM local não autentica independentemente
o artefacto de instalação.

| Domínio | Alvos HOME/system comparados | Evidência adicional / limite |
| --- | --- | --- |
| system | 4 / 0 | Kernel, contas, metadados de boot; precedência completa e recuperação física não certificadas. Secure Boot está desativado na observação, sem intenção nova ou alteração de boot. |
| networking | 14 / 10 | Regras próprias, zonas, DNS/LLMNR e Cockpit; verificadores conformes, sem certificar todo o kill switch/VPN/nftables externo. |
| security | 6 / 5 | Permissões/owner, authselect e leitura dos ficheiros próprios; fatores, perfis privados e políticas completas não capturados. |
| services | 2 / 3 | Metadados das 30 unidades e seis intenções de ativação, sem recargas pendentes; estado dinâmico não é requisito. |
| packages | 0 / 1 | 19 destinos públicos de bootstrap e opções libdnf5; preservar ficheiros RPM equivalentes e grupos opcionais não adotados. |
| containers | 0 / 2 | Configuração global Docker/USB libvirt e nomes de configuração do runtime; sem iniciar daemons, guests ou workloads. |
| hardware | 18 / 9 | Drivers, energia, sysctl, udev e parâmetro NVIDIA; dock e efeitos físicos ficam adiados. |
| storage | 18 / 0 | Montagens atuais/persistentes e um namespace externo preservado; sem seguir links privados ou manipular discos/dados. |
| desktop | 71 / 5 | Links, fontes/autostarts declarados e conciliação do overview; 49 alvos excluídos DMS/Coucou/Mochi e consumidores privados preservados. |
| development | 4 / 0 | Apenas fontes globais declaradas e testes isolados; ambientes, lockfiles e dados dos projetos fora do âmbito. |
| automation | 10 / 0 | CLI/contexto selecionados e testes/validação; nenhuma descoberta instala, limpa ou reconcilia automaticamente. |

Não foram percorridas árvores privadas, workloads, ambientes ou repositórios de
projetos. AI Local/Symbiont e Coucou/Mochi não foram reconciliados; LinuxToys fica
instalado. Não houve reload, restart, modificação de autenticação/rede/boot,
remoção de ficheiros ou mudança de valores de configuração. O alinhamento
posterior dos 23 tipos SELinux está discriminado abaixo.

## Achados e decisões

| ID | Evidência e efeito | Decisão / recuperação |
| --- | --- | --- |
| P2-01 — Correções do overview omitidas | Quatro fontes Git não conservavam os guards de autonomia e a abertura imediata sem movimento reduzido presentes em `d47b66f` e coincidentes com os bytes instalados. Um restauro dessas fontes perderia o comportamento existente. | Reconciliados apenas `Card.qml`, `OverviewWindow.qml`, `WindowPreview.qml` e `shell.qml`. Sem aplicação à sessão ou alteração dos paths DMS. Git conserva a versão anterior; futuros deployments usam os backups/rollback HOME. |
| P2-02 — Integrações excluídas | As três diferenças restantes de binds/plugins/Theme pertencem às integrações DMS/Coucou e têm versões identificadas em branches locais. | Preservar; não migrar paths, reconciliar preferências ou substituir os componentes ativos por esta revisão. |
| P2-03 — Comentário Kitty | A diferença em kitty.conf é apenas o comentário do input de tema opcional; a configuração operacional coincide. | Legítimo; preservar a conta sem normalizar bytes por um comentário. |
| P2-04 — Definição sysctl repetida | `vm.swappiness=20` aparece em 99-swappiness.conf e 99-sys-config-performance.conf. Runtime=20 e vfs_cache_pressure=100, ambos conformes. O Git já deixa a primeira chave exclusivamente no primeiro ficheiro. | Redundância persistente confirmada, sem valor efetivo incorreto. Plano nativo preparado, não aplicado: o grupo performance também reinicia systemd-sysctl e pode reavaliar outras políticas. Exige seleção/autorização própria e recuperação do gestor; não usar sed avulso ou um novo writer. |
| P2-05 — PAM greetd | A máquina usa system-auth; o utilizador escolheu password-auth já no Git para reconstrução. | Decisão intencional, limitada ao Git; preservar autenticação ativa e fatores. Uma futura adoção tem o procedimento de autenticação/recuperação próprio. |
| P2-06 — Unidade base Ollama | A unidade instalada difere da fonte opt-in preparada; a adoção dessa unidade não foi feita. O enablement pretendido já corresponde ao estado nativo. | Preservar runtime, conta/modelos e unidade atual. Não sobrescrever ou reiniciar pelo facto de existir uma fonte preparada. |
| P2-07 — Tipos SELinux | Na baseline de 181 caminhos com labels legíveis, 22 ficheiros tinham tipo diferente do default da política ativa, tal como o diretório `.local/bin`. A verificação passiva confirmou as diferenças; não provou causa histórica, falha funcional ou vulnerabilidade. | O utilizador autorizou apenas os 23 tipos abaixo. Aplicados e verificados, com snapshot privado e ensaio descartável de recuperação. Sem relabel recursivo ou mudança da política. |
| P2-08 — Dock UGREEN | Equipamento indisponível por indicação do utilizador. A regra existente não está comprovada como solução para a falha de enumeração. | Adiado até disponibilidade física; não duplicar regras, efetuar resets/unbind/rescan ou testar com SSD em escrita. O ensaio VM não substitui esta análise. |

Há **dois problemas de configuração confirmados** nesta comparação: a regressão
das quatro fontes, corrigida no Git, e a definição sysctl redundante, corrigida
na fonte desejada mas ainda presente na máquina. Os 23 desvios de tipo são uma
verificação separada; não se contam como 23 falhas funcionais.
Os 23 desvios foram depois alinhados por autorização específica e verificados;
as exclusões e diferenças intencionais não são erros a eliminar. Nenhum ficheiro
ou fonte externa foi apagado para baixar contadores.

## Alinhamento SELinux selecionado — autorizado e verificado

A fonte da política é o Fedora/SELinux ativo, consultado por `matchpathcon` e
`restorecon`; não se cria um conjunto concorrente de regras fcontext. O manual
[restorecon upstream](https://man7.org/linux/man-pages/man8/restorecon.8.html)
documenta `-n` como consulta passiva e a alteração normal apenas do tipo de um
contexto existente. Não foram usados `-R`, `-F`, `-U` ou `-D` nesta operação.

| Caminhos selecionados | Tipo observado → default atual | Quantidade |
| --- | --- | --- |
| `~/.local/bin` | gconf_home_t → home_bin_t | 1 diretório |
| Os 17 ficheiros abaixo em `~/.local/bin/` | gconf_home_t → home_bin_t | 17 |
| `~/.config/Terminal/starship/starship.toml` | user_home_t → config_home_t | 1 |
| `/etc/systemd/resolved.conf.d/10-no-llmnr.conf` e `/etc/systemd/journald.conf.d/60-storage-limits.conf` | etc_t → systemd_conf_t | 2 |
| `/etc/systemd/system/cockpit.socket.d/10-localhost.conf` | systemd_unit_file_t → cockpit_unit_file_t | 1 |
| `/etc/systemd/zram-generator.conf` | etc_t → systemd_zram_generator_conf_t | 1 |

Ficheiros: `protonvpn-app-session`, `desktop-doctor`, `atalhos`, `perfil`,
`screenrec`, `projeto`, `solaar-safe`, `hypr-plugins-build`, `abrir-terminal`,
`ficheiros`, `keepassxc-tray-ready`, `dispositivos-barra`, `audio-barra`, `ia-barra`,
`pet-desktop`, `sysworkspace` e `wireplumber-hfp`.

A aplicação autorizada renovou o snapshot privado de inode/device,
hash, modo, UID/GID, mtime e contexto e recusou alterações desde a revisão. A
consulta `restorecon -n -v` nos 23 caminhos confirmou a proposta sem escrita. Os
19 caminhos HOME foram tratados sem root; apenas os quatro caminhos /etc usaram
autenticação local privilegiada. A verificação por caminho confirmou que apenas
o tipo mudou: user, role, range, bytes, inode, mtime, modos e owners preservados.

O rollback repõe o tipo anterior apenas no mesmo inode ainda com o contexto
pós-alteração esperado; edições independentes exigem revisão. O ensaio num ficheiro
temporário confirmou consulta sem escrita, restauro do tipo default, reposição
do contexto anterior e preservação dos restantes atributos. Não prova permissões
de todos os consumidores ativos. Não houve restart, reload, mudança de políticas
PAM/sudo/SSH, limpeza de diretórios ou intervenção no hardware.

Após a operação: os 23 tipos correspondem aos defaults consultados; a nova
verificação passiva propõe zero alterações; SELinux continua Enforcing. Os 12
verificadores voltaram a passar, as 30 unidades continuam sem recarga pendente e
a CLI global reporta catálogo válido e nenhuma recuperação pendente nos históricos
legíveis. Isto valida esse âmbito, sem provar ausência de fugas VPN ou toda a
sessão gráfica.

Os snapshots e o journal privado desta manutenção conservam os atributos antes/
depois em `local/p2-baseline-20261024/`. Não se reescreveram journals, backups ou
locks legados. Um rollback histórico pode recuperar labels antigos ou detetar um
conflito legítimo de metadados; rever o preflight e a política ativa em vez de
contornar o conflito com force.

## Validação da correção Git

Três testes comportamentais novos falharam antes da conciliação e passaram depois,
usando bindings/funções extraídos das fontes reais com consumidores simulados. O
controlo de preservação bloqueou a mudança inicial dos payloads; quatro entradas
revistas registam antes/depois e motivo, mantendo os baselines históricos.

A árvore `22fd09537869b678f112484cd028ac9e967bc80c` passou 1834 testes nativos
(216,781 s, sem dispensas), scanners e benchmark restore=2,8138 s/diff=0,0662 s.
No Fedora isolado passou 1834 testes (165,659 s, 33 dispensas, incluindo os três
novos testes Node indisponíveis nesse contentor), construção dos 35 ficheiros,
restauro/idempotência/rollback HOME e launcher arbitrário. Nove testes spatial,
incluindo o probe Qt offscreen existente, passaram nativamente. Não há prova
visual completa ou medição nova de desempenho/energia da sessão.

A correção Git está assinada em 852f629; a publicação e a CI desta continuação
ainda são necessárias. P2 mantém pendentes a análise física da dock, a manutenção
sysctl não aplicada e as limitações de leitura indicadas; P3 permanece diferido.
A conclusão não pode ser deduzida apenas da CI,
da ausência de drift num subconjunto ou do número de ficheiros revistos.
