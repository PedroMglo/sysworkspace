# Recuperação

Para diagnóstico de boot a partir de uma sessão Live, consultar [STABILITY](STABILITY.md).

A organização por domínios conserva o histórico de backups/locks; migrações de
targets de aplicações têm contratos próprios, como o caso Dux descrito abaixo.
Os procedimentos completos continuam em [SYSTEM](SYSTEM.md),
[WORKSTATION](WORKSTATION.md) e [RESTORE](RESTORE.md).

```sh
./sysworkspace history
./sysworkspace history --layer home --execute       # leitura dos journals HOME
./sysworkspace rollback --layer system             # pré-visualiza
./sysworkspace recover                             # pré-visualiza
./sysworkspace recover --layer home --dry-run --execute  # validação de leitura
./sysworkspace rollback --layer home --backup /CAMINHO/DO/BACKUP
```

Acrescentar `--execute` só depois de rever a transação pretendida; delega no gestor
existente, com o respetivo sudo e validações. `--json` devolve apenas o comando,
nunca executa recuperação. `--force` pode sobrescrever alterações posteriores;
não é recomendado sem revisão. Não executar recuperação na rede ativa como teste.

## Se o disco falhasse hoje

### Recuperar sem acesso ao disco interno

Para executar ou entregar o ensaio a outro agente, seguir o
[roteiro completo em Fedora Live](LIVE-RECOVERY.md).

Preparar um meio Live e material de recuperação que se consiga abrir sem rede,
sem sessão gráfica e sem o disco interno. Guardar o guia, a cópia assinada das
fontes, a referência de confiança do assinante, o runtime necessário e as cópias
cifradas indispensáveis. Ensaiar a abertura do meio e da credencial em conjunto,
incluindo a alternativa ao SSD usado no dia a dia.

#### Preparar a pen Live

A pen fornece um sistema de arranque separado do Fedora instalado e do SSD de
backups. Assim, é possível identificar os discos e abrir a cópia de recuperação
mesmo perante uma falha de arranque ou do disco interno.

A pen contém a ISO Fedora Live oficial. O SSD guarda o kit SysWorkspace, o
executável Restic e a cópia cifrada. No ensaio, confirmar primeiro o arranque
pela pen e só depois recorrer ao SSD para verificar o kit e restaurar uma
amostra num destino descartável. Conservar as partições internas em leitura.
A sessão Live pode usar a CLI do kit sem instalar o Codex ou ligar a rede.

- Com uma pen [Ventoy](https://www.ventoy.net/en/doc_start.html) já preparada,
  verificar primeiro a ISO Fedora Live já presente. Se for necessário
  acrescentar uma imagem, copiar a ISO oficial para a partição de dados,
  preservar as imagens existentes e conferir o SHA-256 da cópia com o
  checksum assinado do Fedora.
- Para uma pen dedicada, usar o [Fedora Media Writer](https://www.fedoraproject.org/workstation/download/)
  com a ISO verificada. Identificar a pen e autorizar a sua sobrescrita antes
  de gravar. O SSD que guarda os backups fica reservado à recuperação.
- No [menu temporário de arranque](https://www.asus.com/support/faq/1013017/) do
  PX13, escolher a pen e abrir a sessão Live. Manter as opções UEFI e Secure Boot.
  Se houver um pedido de inscrição de chave, parar o ensaio e rever o meio.

A imagem Fedora 44 Live verificada arrancou em VM UEFI com Secure Boot, sem
interface de rede nem discos físicos. Na consola de texto da VM foi possível
abrir o kit, verificar o commit assinado e executar o Restic e a CLI. O ensaio
físico permanece pendente da disponibilidade de uma pen separada e de uma janela
de arranque autorizada.

#### Executar o ensaio de recuperação

1. **Arrancar e identificar.** Usar o meio Live para identificar as partições
   antes de montar. Se os discos estiverem legíveis, observar boot e EFI em modo
   read-only conforme [STABILITY](STABILITY.md#recuperação-de-boot-sem-sessão-gráfica-ventoylive-linux).
   Para ext4, usar `ro,noload` para impedir a repetição do journal. Se a
   montagem sem replay falhar, preservar o disco e rever o diagnóstico.
   [Opções de montagem ext4](https://docs.kernel.org/admin-guide/ext4.html)
2. **Validar a cópia.** Conferir os hashes pelo guia guardado, restaurar as fontes
   para um destino separado e verificar o commit assinado com a referência de
   confiança. Verificar os dados cifrados e restaurar um canário num destino
   descartável com espaço suficiente. Comparar a soma do resultado antes de o
   usar. Perante falta de espaço, preservar o backup e repetir noutro destino
   depois de verificar a capacidade.
3. **Recuperar a camada necessária.** O bundle restaura fontes e configuração
   declarada. As cópias de boot/EFI guardam ficheiros dessas partições. Os
   journals locais e os dados privados requerem cópias próprias. Escolher o
   procedimento da camada em [RESTORE](RESTORE.md) ou [BOOT](../domains/system/BOOT.md)
   depois de confirmar os alvos. Medir a idade da cópia e o tempo até recuperar
   a função necessária para avaliar RPO e RTO.

### Avaliar a recuperação a partir da publicação Git

Antes de depender do remoto para reinstalar, perguntar ao checkout ativo quais
as configurações e alterações que uma cópia da branch publicada recuperaria:

```sh
./sysworkspace recovery-readiness              # resumo legível
./sysworkspace recovery-readiness --check      # 0 publicado, 1 risco, 2 incompleto
./sysworkspace recovery-readiness --json
```

O relatório é só de leitura: não aplica, não faz fetch nem cria locks. Compara
o HOME ativo com as fontes da branch publicada (`origin/HEAD`) e com o checkout
local, e lista commits, alterações e branches que não estão em nenhuma branch do
remoto. Estados HOME: `published` (recuperável), `checkout-only` (só neste
disco: commit e push), `unrecorded` (ninguém o guarda: capturar ou aceitar a
perda), `mode-only`, `absent`, `external` e `error` (avaliação incompleta).
Mostra nomes de alvos, nunca conteúdos. Fazer `git fetch` antes para comparar
com o remoto atual. /etc, pacotes e dados privados continuam em
[drift](RESTORE.md#validar-e-recuperar) e nos backups próprios.

O sistema guarda journal em `/var/backups/fedora-hyprland` e resumo em
`/var/lib/fedora-hyprland/last.json`. Interrupções bloqueiam novas aplicações até
`system.py recover`; rollback repõe ficheiros e ações, conservando alterações
posteriores salvo force. O lock continua `/run/lock/fedora-hyprland-system.lock`.

Enable gere a habilitação no arranque, sem start imediato. Se um reboot posterior
iniciar um consumidor novo, rever a sua paragem antes de retirar a unidade ou o
helper ExecStop. O [ensaio network](../automation/testing/VM.md#grupo-network-completo-com-serviços-nativos)
usa uma instalação nova com paragem explícita de routing/Cockpit antes de
rollback/recover; comprova esse procedimento, não uma paragem automática pelo
gestor. Habilitação anterior não prova se o serviço estava ativo. Na estação,
identificar os consumidores e o estado anterior, rever impacto/autorização de
rede e conservar executáveis necessários até concluir a paragem.

O bootstrap de repos/chaves packages usa agora o mesmo motor, com grupo
package-repositories e journals version=3, recuperáveis só pelo helper atualizado.
Remove apenas criações próprias confirmadas por identidade; substituições
independentes ficam kept mesmo com force. Os journals system normais version=2
mantêm o contrato anterior. Não há rollback conjunto com DNF/scriptlets/dados.
[Procedimento e limites](../domains/packages/REPOSITORIES.md#recuperar).

Authselect tem backup próprio de seleção/outputs, separado dos quatro inputs do
grupo yubikey. Se um perfil novo foi ativado, repor primeiro o backup authselect
revisto e só depois desfazer os inputs. Não há transação conjunta nem recuperação
automática de inscrições. [Procedimento e prova isolada](../domains/security/AUTHENTICATION.md).

No gestor system, um alvo alterado posteriormente pode ficar kept e a operação
devolver exit 0: rever sempre o journal e os avisos, além do código de saída.
As ações disable preservam o âmbito de ativação systemd: enabled-runtime usa
--runtime na desativação e reposição, sem criar ativação persistente. Se a unidade
continuar habilitada depois de disable, a aplicação falha e inicia rollback;
rever ativações simultâneas persistentes/runtime antes de repetir. Os campos
before.enabled/active dos journals versão 1 continuam suficientes para recuperar
esse estado, sem mudar locks ou caminhos. [Prova e limites](VALIDATION.md#ativação-systemd-runtime-e-renovação-das-provas--23-10-2026).

Um backup de fstab recupera configuração; não recupera dados ou desmonta volumes.
O [procedimento de storage](../domains/storage/RECOVERY.md) e a VM storage-mounts
comprovam esse limite com dados sintéticos, conflitos e recuperação após reboot.
O fstab nativo continua MANUAL; não executar esse ensaio diretamente na estação.

HOME guarda originais em `~/.local/state/hyprland-setup/backups`; valida hashes e
recusa repor ficheiros entretanto alterados. O protocolo schema=2 introduziu progresso
durável por alvo e exclui escritores novos pelo lock fixo manage.lock nesse
diretório de estado. Uma interrupção bloqueia novas escritas até recover. O gestor
recupera pelo journal, sem depender das fontes/manifesto atuais. Alvos pending ou
já restored são preservados, mesmo com --force. Uma publicação ainda não confirmada
exige identidade coincidente, não apenas bytes iguais.

Uma reposição interrompida na fase restoring conserva restore_source: a identidade
que ia ser substituída, ou ausência explicitamente registada. Se outro processo
recriar o destino depois do unlink/replace, recover e o seu dry-run recusam adotar
esse inode, mesmo com bytes/atributos iguais e --force. Preservar essa edição fora
do alvo após revisão, depois retomar; não editar o journal ou remover o lock para
contornar a incerteza. A validação volta a confirmar bytes, atributos e identidade
antes de publicar o backup ou remover o destino.

Journals anteriores sem restore_source podem confirmar a publicação original ou
um destino já restaurado. Os restantes casos ambíguos exigem revisão manual; não
se transforma ausência de evidência em autorização de escrita. Usar o gestor
atualizado para obter estas guardas. Os caminhos, schemas legados e backups
mantêm-se; a serialização compacta continua a ser JSON legível pelos leitores.

Journals antigos applied continuam a permitir rollback. Um prepared antigo exige
--backup e revisão explícita --legacy-owned; não há evidência para decidir quais
as escritas feitas. Metadados desconhecidos e backups externos não são tratados
como ausência nem seguidos automaticamente. [Protocolo, migração e exemplos](adr/0009-durable-home-recovery.md).
--dry-run faz preflight de leitura sem lock/escritas; o resultado pode mudar até
à execução. Na CLI central requer --execute para executar essa leitura; --json
mostra apenas o comando. O lock consultivo não coordena aplicações/versões antigas.

Outputs com criação inicial usam os mesmos journals. A regeneração posterior
bloqueia a reposição global; rever antes de usar force. Uma falha de apply que
também bloqueie a reposição mantém apply_failed, recovery-required e todos os
records com a respetiva fase; o erro mostra o backup. [Contrato de outputs](adr/0006-application-output-seeds.md).
Os [temas de terminal](adr/0014-terminal-theme-seeds.md) usam a mesma política e
preservam os caminhos de destino/backups anteriores à mudança de fonte para seeds/.

Os journals HOME registam estados/fases para recuperação; não registam a revisão
Git do código/fontes que os produziu. Um hash coincidente ou status applied não
identifica por si só o instalador original, checkout ou eventuais escritores
posteriores. Não promover esses metadados a proveniência de instalação.

Schema=3 acrescenta ownership/SELinux/ACL/user.* ao journal privado, com checksum.
Preflight compara também metadados e volta a verificar cada alvo antes do restauro.
Uma edição só de atributos bloqueia a reposição por defeito; force é explícito.
O inode temporário recebe e verifica atributos antes de ser publicado. Contextos
existentes são preservados; novos destinos usam a política do tipo/caminho finais.
[Contrato e limites](adr/0010-home-inode-metadata.md).

Journals sem schema e 1/2 não provam recuperação histórica desses atributos.
Mantêm metadata_warnings, preservando os atributos atuais quando o tipo coincide
ou a política atual se o tipo for recriado. Matchpathcon -V compara com a política
instalada, não com contexto histórico desconhecido. Rever restorecon -n -v antes
de qualquer correção exata ao padrão; não corrigir labels personalizadas em lote.

Novos journals versão 2 incluem o identificador do arranque. Se a recuperação
provar que houve reboot e restaurar um ficheiro observado por um reload/restart
ainda pendente, renova também essa configuração no serviço ativo. No mesmo boot
mantém o comportamento anterior. Journals antigos, ou com identificador
indisponível, continuam recuperáveis e reportam `recovery_warnings` quando o
runtime precisa de revisão manual; `doctor --json` mostra `runtime_review_required`.
Uma recuperação de ficheiros concluída não elimina essa incerteza. O motor
atualizado conserva versão, caminhos e locks; leitores antigos não oferecem esta
garantia adicional. Decisão e limites no [ADR 0004](adr/0004-recovery-after-reboot.md).

Para os inputs numéricos geridos de sysctl, o journal novo conserva também os
valores efetivos anteriores à instalação, para a união das chaves anteriores e
novas dos inputs geridos. Depois de repor os ficheiros, recupera diretamente esses
escalares, sem renovar globalmente systemd-sysctl: retirar um ficheiro não repõe
por si só um valor do kernel. O valor efetivo anterior pode diferir do ficheiro.
Retirar uma atribuição não declara um default. Alterações posteriores nos ficheiros ou nos parâmetros
mantêm-se, com rollback_incomplete, salvo --force revisto. A reposição é retomável
se for interrompida. Journals sem esse snapshot conservam recuperação de ficheiros
e um aviso para rever o runtime, sem inventar valores anteriores. Usar o gestor
atualizado para recuperar os journals novos. [Contrato e prova](adr/0005-sysctl-runtime-recovery.md).

DNF, Flatpak e tooling não oferecem a mesma transação multirrecurso do gestor de
sistema. Reverter Git prepara fontes antigas, mas não desfaz pacotes nem comandos
já executados. Conservar as origens/versões disponíveis e rever a transação do
gestor nativo; não prometer rollback automático de todo o Fedora.

Boot, firmware e os inputs/entradas geridos pelas ferramentas Fedora têm
[procedimento próprio](../domains/system/BOOT.md). `boot --json` só observa;
rollback de fontes Git ou ficheiros system.py não desfaz grubby, instalação de
bootloader, inscrições Secure Boot ou geração de initramfs. Preparar o backup
privado e o acesso a recuperação antes de qualquer mudança crítica autorizada.
O [ensaio boot-arguments](../domains/system/BOOT.md#ensaio-isolado-de-argumentos-bls)
prova remoção nativa de um marcador BLS após interrupção e consumo do resultado no
quarto arranque do guest. Preserva outros argumentos, entradas e inputs; não
equivale a reconstruir o bootloader, recuperar um sistema sem SSH ou executar
system.py recover sobre boot. GRUBENV dinâmico não é reposto em bloco.

Para desfazer apenas a reorganização, reverter conjuntamente os commits de fontes,
manifesto e resolvedor. Não mover backups. O payload privilegiado e os caminhos
nele guardados mantêm-se iguais; os testes comprovam isso sem instalar na máquina.

O [ensaio de VM](../automation/testing/VM.md) comprova aplicação real de journald,
idempotência, rollback após reboot e recuperação após interrupção de processo e
novo reboot. Verifica também a renovação do serviço ativo. Usa exclusivamente o
guest descartável; não testa recuperação na rede ou autenticação da estação.
O cenário explícito performance acrescenta a mesma prova para dois ficheiros
sysctl e os respetivos valores do kernel; não alarga os restantes grupos.
O cenário peripheral-rules prova reposição dos três ficheiros udev e recuperação
de uma escrita parcial depois de reboot, preservando um alvo pending que outra
intervenção criou entretanto. Não repõe ACLs/nós/atributos resultantes de eventos
de dispositivos; esse runtime exige procedimento específico e autorização.

Um ancestral symlink não suportado num destino a repor bloqueia o rollback antes de desfazer
estado de serviços. O journal fica rollback_incomplete, com backups preservados;
--force não contorna essa fronteira. Rever/restabelecer a topologia segura antes
de recover. Falhas de restauro de ficheiros (restore_failed) e de reposição de
estado dos serviços (undo_failed) são tentadas novamente, mantendo validação de
checksum e proteção de edições posteriores. Não remover o
journal só porque uma tentativa falhou; o estado anterior continua necessário.

O [alias local Fedora](adr/0012-fedora-local-sbin-alias.md) tem resolução exata e
verificação root, partilhadas com o leitor privilegiado. Novos records conservam
path lógico e resolved_path; uma resolução diferente bloqueia antes de undo,
mesmo com --force. Journals antigos sem o pin continuam recuperáveis pelo gestor
atualizado, com aviso quando é usado o alias e proteção de conflitos existente.
Os backups conservam o path lógico antigo. Não fazer downgrade do gestor durante
uma transação pendente; não mover backups nem remover o alias para contornar erros.

O fragmento de regras DMS reconcilia só inputs persistentes, mas conserva backups
do ficheiro inteiro. Uma geração automática posterior bloqueia rollback como
qualquer outra edição; --force pode apagá-la. Rever o
[contrato de recuperação e compatibilidade](adr/0007-dms-rule-fragments.md)
antes de repor um snapshot antigo num ficheiro partilhado com a aplicação.

O mesmo limite aplica-se ao fragmento de layout: uma mudança só na geometria
gerada bloqueia a reposição completa. Repor o ficheiro não regenera as camadas
da aplicação. [Contrato dos inputs xray](adr/0008-dms-layout-inputs.md).
Fragmentos TOML também usam backups completos. Uma edição de autenticação ou
estado gerado após apply bloqueia rollback/recover; não usar force para apagar
essa edição sem revisão. O gestor atualizado recupera journals antigos mesmo
com as fontes movidas para fragments/. Não fazer downgrade do gestor ou misturar
o manifesto novo com um cliente antigo. [Contrato TOML](adr/0016-partial-toml-preferences.md).

## Migração de targets Dux

Os novos mapeamentos usam .config/dms e .local/state/dms; os journals antigos
conservam os targets DankMaterialShell literais. Não redirecionar esses históricos
através de aliases nem usar force para os atravessar. O [contrato Dux](adr/0015-dux-namespace-migration.md)
explica compatibilidade, revisão de topologia e testes de recuperação. Fontes
movidas no Git não movem backups nem autorizam remover links ou dados da sessão.

## Recursos entregues à aplicação

A retirada da unidade/link OpenLogi do manifesto não os remove da conta nem
invalida os journals históricos. O gestor atual recupera os targets gravados,
com as mesmas guardas de edições posteriores. Repor um histórico pode reintroduzir
a configuração antiga, pelo que é necessário rever a concorrência com a aplicação
antes de a iniciar. [ADR de migração](adr/0017-application-service-ownership.md).

## Falhas dos perfis de sessão

O rollback HOME do helper/unidade/preferências repõe fontes, não energia ou IPC
já alterados. Uma limpeza falhada conserva o estado Apresentação para retentativa
explícita; não se declara sucesso de bloqueio/DND por esse estado.
[Limites, validação e recuperação](../domains/hardware/PROFILES.md).

## Metadados após manutenção SELinux

A [revisão P2 de 24-10](reviews/2026-10-24-final-configuration-review.md) alinhou
23 tipos por autorização específica, sem mudar bytes/modos/owners ou user/role/range.
O snapshot privado dessa manutenção guarda os contextos anteriores. Journals e
backups históricos permanecem inalterados: um rollback pode recuperar labels
antigos ou revelar um conflito legítimo com os metadados atuais. Rever o preflight
e a política ativa; não usar force para contornar o conflito ou normalizar todo
o HOME. A reposição de tipos exige o mesmo inode ainda sem edições independentes;
restauro de transação e manutenção de labels são operações distintas.

## Adoção seletiva final de 24-10

O [registo de adoção](reviews/2026-10-24-native-adoption.md#resultado-e-recuperação)
identifica o backup HOME do comentário Kitty e a transação system dos três
ficheiros (PAM greetd, unidade base Ollama e input sysctl sem repetição). Usar
esses diretórios exatos; não recuperar automaticamente a última transação de uma
outra sessão. HOME tem preflight --dry-run; o preview do coordenador system só
mostra o comando. System não oferece um dry-run de rollback equivalente.

O rollback system desse journal repõe os três inputs e faz daemon-reload, sem
restart do Ollama ou renovação dos sysctl. Repor PAM é uma mudança de autenticação
e exige revisão da situação atual antes de executar. Edições posteriores podem
bloquear a reposição; não usar force sem analisar o conflito. O backup não contém
inscrições da chave, modelos ou dados e não repõe o estado interno do processo.

## Migração do checkout principal

A [organização local de 24-10](reviews/2026-10-24-local-organization.md#recuperar-esta-migração)
tem dois backups HOME próprios, uma cópia exata do índice/trabalho antigo e nove
caches preservados por rename em local/. O registo da CLI é recuperado pelo
gestor HOME; branches/índice usam o procedimento Git do ADR 0029. Não executar
rollback de ficheiros system para desfazer uma escolha de checkout, nem usar
reset destrutivo ou apagar uma worktree preparada. Rever edições posteriores antes
de repor um patch ou os diretórios antigos. O venv do projeto segue o seu lock e
não é um backup portátil de dependências.
