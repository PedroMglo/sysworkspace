# Revisão de adoção — dois guardas gráficos

Estado: o utilizador autorizou em 25-10-2026 o ensaio local descrito, incluindo
a criação de uma chave dedicada, importação da confiança RPM e os cinco pacotes.
Os cinco upgrades foram executados e verificados, com assinaturas ativas.
A entrada numa nova sessão normal foi validada; falta hotplug físico e
estabilidade continuada. Não reiniciar a sessão automaticamente.
A suspensão de commits continua em vigor.

O [diagnóstico](../../../../docs/reviews/2026-10-25-dock-session-vpn.md)
contém evidência, testes e limites; a [receita](README.md) fixa fontes e build.
Este plano trata só dos dois acessos nulos. Não corrige nem identifica a causa
da desconexão USB4 espontânea e não modifica a VPN recuperada.

## Conjunto exato proposto

Os cinco subpacotes já existem na máquina. As dependências de versão exata
obrigam a rever o conjunto, incluindo os pacotes de desenvolvimento. Não
instalar debuginfo, debugsource, dependências adicionais ou alternativas -git.

| Pacote | Versão instalada / recuperação | Candidata |
| --- | --- | --- |
| aquamarine | 0.15.1-1.fc44.x86_64 | 0.15.1-1.sysworkspace1.fc44.x86_64 |
| aquamarine-devel | 0.15.1-1.fc44.x86_64 | 0.15.1-1.sysworkspace1.fc44.x86_64 |
| hyprland | 0.56.2-3.fc44.x86_64 | 0.56.2-3.sysworkspace1.fc44.x86_64 |
| hyprland-devel | 0.56.2-3.fc44.x86_64 | 0.56.2-3.sysworkspace1.fc44.x86_64 |
| hyprland-uwsm | 0.56.2-3.fc44.x86_64 | 0.56.2-3.sysworkspace1.fc44.x86_64 |

Os hashes dos RPMs não assinados e os cinco RPMs anteriores verificados estão
em `local/hotplug-guards/`, na worktree desta intervenção. Não são fontes Git
nem instalação permanente. O pacote Hyprland conserva o ABI string declarado;
o carregamento inicial combinado com Aquamarine candidata e Hyprutils do
anfitrião passou em container. Plugins e execução gráfica real não foram
validados. Os RPMs não alteram configurações HOME, fontes de autenticação,
boot, drivers ou o comportamento de recuperação safe-mode.

A instalação/reversão deste conjunto já passou em Fedora descartável, com
chave OpenPGP criada e destruída no container, sem rede durante as transações.
Os candidatos originais não assinados foram recusados; cópias assinadas com
essa identidade de teste passaram. Só as cinco versões mudaram, e o inventário
RPM completo foi restaurado. Esta chave não existe na confiança do anfitrião.

## Decisão de confiança necessária

Há duas vias legítimas:

1. Aguardar pacotes corrigidos e assinados pela origem COPR já confiada,
   confirmando que incluem os guardas necessários e revendo a nova transação.
   Não há data de disponibilização confirmada.
2. Autorizar uma correção local temporária: criar uma chave OpenPGP dedicada,
   proteger a chave privada fora do Git, assinar **cópias** dos cinco RPMs
   revistos e aprovar a importação da chave pública na confiança RPM.
   Registar fingerprint público e hashes após assinatura antes de instalar.
   Uma chave importada no RPM não fica criptograficamente limitada a estes
   cinco nomes; a seleção/hashes da intervenção é que limitam esta operação.

A chave de teste usada num ambiente descartável não pode ser promovida a
confiança real. A assinatura Git/YubiKey não é automaticamente uma chave
OpenPGP para RPM. Não criar ou reprogramar uma identidade na YubiKey, exportar
chaves existentes ou desativar `localpkg_gpgcheck` para contornar esta decisão.
O [manual RPM](https://rpm.org/docs/6.0.x/man/rpmsign.1) documenta a assinatura;
o [DNF5](https://dnf5.readthedocs.io/en/latest/dnf5.conf.5.html) distingue a
verificação de RPMs locais da dos repositórios.

## Sequência de uma eventual adoção autorizada

1. Rever novamente estado Git, fontes, hashes, versões dos cinco RPMs e
   estado do gestor. Preservar trabalho concorrente e recusar se houver
   atualização offline ou operação DNF/RPM pendente. Confirmar espaço e os
   cinco RPMs anteriores assinados, fora do diretório que será modificado.
2. Resolver a assinatura/confiança pela via escolhida. Verificar cada RPM
   com política RPM `all` e a chave pública aprovada, sem opções de bypass.
   Guardar a seleção e os hashes finais; assinatura altera bytes do RPM,
   mesmo quando o payload se mantém igual.
3. Preparar a transação nativa DNF5 com os cinco ficheiros exatos e guardar
   o resultado com `--store`, sem executar. Rever todas as ações: apenas cinco
   upgrades e substituições correspondentes; sem remoções, novos nomes ou
   alteração de outros pacotes. Qualquer diferença invalida o plano.
4. Revalidar o estado sob exclusão mútua e executar pelo DNF5, conservando
   verificações de assinatura, os locks nativos e a coordenação do projeto.
   Não substituir bibliotecas manualmente, usar `--allowerasing`, ignorar
   dependências, importar chaves automaticamente ou apontar serviços para
   artefactos da worktree. O percurso atual de instalação da UI não promete
   suportar esta seleção local de cinco RPMs; esta adoção requer procedimento
   técnico revisto, não um botão de correção automática.
5. Confirmar inventário exato e integridade RPM, guardar histórico/resultado e
   verificar que não houve mudanças de configuração ou de pacotes alheios.
   A sessão já aberta continua com objetos antigos carregados: isto ainda
   não é aceitação da nova versão em execução.
6. Numa janela acordada, guardar o trabalho e sair/entrar normalmente numa
   sessão nova. Não terminar aplicações ou reiniciar Hyprland por surpresa.
   Confirmar configuração normal, plugins, painel, monitor e periféricos;
   observar eventos novos. Conservar modo seguro e acesso a uma consola.
7. Só depois, combinar um ensaio físico da dock. Antes de retirar cabos,
   identificar armazenamento em uso e desmontá-lo normalmente. Comparar
   ligação com tudo detetado, só monitor e nenhuma deteção com as horas do
   kernel/sessão. Não automatizar ciclos de energia, reset, unbind/rescan,
   firmware ou manipulação de SSD. A ausência de crash não demonstra que a
   enumeração USB foi corrigida.

DNF continua a ser o gestor; a receita guarda o delta de código e não cria um
segundo gestor de pacotes. Os manifestos conservam a origem atual enquanto
não existe uma decisão de adoção. Se autorizada, registar também a política
temporária e a saída: reavaliar o patch quando a origem publicar correção,
sem bloquear versões futuras silenciosamente ou manter uma fork indefinida.

## Recuperação e critérios de paragem

Se a seleção ou a validação falhar, preservar diagnóstico e não executar o
plano. Se a sessão nova falhar, usar o ambiente seguro/consola e preparar um
**downgrade nativo dos cinco RPMs anteriores exatos**, com assinaturas da origem
atual e sem rede implícita. Rever a seleção antes do replay e confirmar as
cinco versões/integridade depois. Não substituir a origem por uma versão
"mais recente" durante a recuperação. O
[DNF5 downgrade](https://dnf5.readthedocs.io/en/latest/commands/downgrade.8.html)
permite guardar a transação para revisão/replay.

Este restauro cobre os ficheiros e versões desses pacotes; não recupera
trabalho não guardado, dados de aplicações ou efeitos genéricos de triggers
RPM do sistema. Não há alteração PAM ou de inscrições da YubiKey a desfazer.
Chave/confiança nova, se alguma vier a ser autorizada, tem registo separado;
não remover chaves preexistentes nem confundir downgrade com revogação.
Commits/publicação continuam pendentes enquanto o utilizador os suspender.


## Execução efetiva nesta máquina — 25-10-2026

A chave pública dedicada é `signing-public.asc`, fingerprint
`16245A962588C4FA26DAC1B437D30CCE5DD4273F`. A chave privada permanece local,
separada do Git; não é a identidade Git/YubiKey. Foram assinadas cópias dos
cinco RPMs revistos, cujos hashes finais estão em `source.json`. Os builds
originais sem assinatura foram preservados. Não se promoveu a chave do teste.

A preparação recusou inicialmente um plano offline Quickshell de 18-10 cujo
alvo já estava instalado. Arquivaram-se exatamente os dois metadados e o RPM
referenciado em
`/var/backups/sysworkspace/offline-quickshell-5d7ed7bdd21f4bb38ac31e0d131a37d5/`.
A limpeza foi feita por `dnf5 offline clean`, sem agendar boot, alterar a versão
Quickshell ou mudar qualquer RPM instalado. O inventário completo confirmou
isso. Os metadados ficam no system-state-dir e o RPM estava no persistdir;
não são diretórios equivalentes nem foram reconciliados por movimentação manual.

O procedimento técnico reutilizou `system_root.locked/package_guard`,
`package_native_locks.locations` e os primitivos `freeze`, `check_signatures`,
`expected_records`, `replay_command` e `durable` de `package_execution`.
A preparação congelou ficheiros root, confirmou assinaturas, estado RPM e
fontes revistas; o DNF resolveu somente os cinco upgrades autorizados.
Durante a execução, o journal/marcador nativos conservaram running até à
verificação final. Não se alteraram os contratos, locks ou controlos do gestor.
A primeira preparação após importar a chave parou numa verificação auxiliar
que esperava o formato errado para gpg-pubkey; os registos existentes foram
preservados, as cópias revalidadas e a preparação retomada sem instalar pacotes
nessa tentativa. Não se relaxou a verificação de assinaturas.

Journal público:
`/var/lib/fedora-hyprland/package-operations/5d7ed7bdd21f4bb38ac31e0d131a37d5/journal.json`.
O histórico do sysworkspace aceita essa projeção como operação RPM experimental;
a intenção e artefactos privados permanecem root. Regista expressamente fontes
propostas ainda sem commit. A transação terminou applied/verified e o inventário
completo mudou exatamente as cinco versões; `rpm -V` dos cinco passou.
Não é uma instalação pela UI nem uma promessa de adoção automática do requisito.

Os cinco RPMs anteriores assinados também foram preservados por root em
`/var/lib/fedora-hyprland/hotplug-local-trials/5d7ed7bdd21f4bb38ac31e0d131a37d5/originals/`.
A reversão ensaiada por DNF continua disponível; não executar rollback HOME.
O binário instalado passou `--version` com resolução antecipada de símbolos.
PID, instante de início e inode do compositor em execução mantiveram-se;
a sessão não foi reiniciada e não valida ainda o código novo em desenho real.
Não há erro de configuração observado; VPN/kill switch/Tailscale conservaram
as interfaces. Isto não testa falha do túnel ou aceitação física da dock.
A alteração da máquina está registada nas fontes/procedimento; o commit continua
pendente por instrução do utilizador.


Depois, o utilizador terminou e iniciou a sessão por decisão própria. O novo
compositor abriu sem safe-mode, com o inode do executável instalado e a
Aquamarine candidata efetivamente mapeada. Hyprutils continua na versão 0.14.2
da máquina; a identidade foi comparada por path/inode e dispositivo do mount
(Btrfs distingue o dispositivo de maps do st_dev lógico do subvolume).
DMS ativo, plugins hypr-desktop/hyprbars carregados, DP-7 a 3440×1440/240 Hz,
sem erros de configuração e sem coredump visível para esse PID na leitura.
É aceitação inicial da sessão, não um ensaio de hotplug ou garantia de estabilidade.
A preparação do ensaio físico encontrou dois volumes montados através da dock,
com um bind mount adicional; os detalhes ficam apenas no diagnóstico privado.
Não retirar a dock nem desmontar/parar recursos sem rever os acessos e o plano.
