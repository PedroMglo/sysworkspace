# ADR 0009 — Recuperação durável e exclusão de escritores HOME

Estado: implementado; ensaios de processo e dois cortes em VM passaram em 21-10-2026.
Resultados datados na [auditoria](../AUDIT-2026-10-21.md#recuperação-home-durável);
sem aplicação à conta ativa.

## Problema e decisão

Os backups HOME conservavam estados antes/depois e permitiam rollback normal,
mas o journal só confirmava a aplicação no fim. Um processo perdido durante a
escrita deixava status=prepared sem prova dos alvos efetivamente escritos.
Comparar só hashes poderia atribuir ao gestor um ficheiro independente com os
mesmos bytes desejados. O motor também não excluía outro escritor HOME.

Mantêm-se manage.py, os comandos anteriores e os estados antes/depois. O protocolo
fica em scripts/workstation_core/home_transactions.py; o gestor fornece o plano,
os formatos e as operações de ficheiros existentes. Não se acrescenta um segundo
deployment nem se altera o protocolo privilegiado.

## Estado local e protocolo

Mantêm-se ~/.local/state/hyprland-setup/backups/repo-* e transaction.json. Os novos
manage.lock e active.json vivem no mesmo diretório de estado, fora do Git. O lock
tem inode estável: nunca é removido para desbloquear uma operação. Os escritores
novos de apply, rollback, recover e capture --write usam flock exclusivo, sem
espera. [flock é consultivo](https://man7.org/linux/man-pages/man2/flock.2.html):
não coordena aplicações ou versões antigas que não adquiram esse lock. Parar
escritores antigos antes da atualização/downgrade; não executar duas versões.

Journals schema=2 conservam todos os records e uma fase por alvo:
pending → writing → done; a reposição usa restoring → restored. Todos os backups
originais são escritos e verificados antes da primeira publicação. Antes de
publicar, writing regista a identidade do ficheiro temporário e o seu caminho;
depois da publicação confirma done. O journal e os backups são privados, com
escrita atómica e fsync. Sincronizam-se também os diretórios depois de criar,
renomear ou remover entradas: [fsync de ficheiro não basta para a entrada do diretório](https://man7.org/linux/man-pages/man2/fsync.2.html).

A identidade contém inode e f_fsid local, sem seguir o link final. Um writing
sem checkpoint done só pode ser desfeito se o destino corresponder à publicação
registada, ou já estiver no estado anterior. Bytes iguais não atribuem propriedade.
Identidade indisponível/alterada exige revisão mesmo com --force. statvfs não
garante que [todos os campos sejam significativos em todos os sistemas de ficheiros](https://man7.org/linux/man-pages/man3/statvfs.3.html);
recusa-se f_fsid zero. A prova na VM abrange o filesystem indicado no relatório,
não todos os drivers, mounts ou falhas físicas de armazenamento.

Uma interrupção bloqueia novas aplicações/capturas de escrita, incluindo no-ops.
recover usa o journal, sem consultar o manifesto atual nem executar fontes
capturadas. Valida todos os alvos elegíveis e checksums antes da primeira reposição.
pending e restored são sempre preservados, incluindo com --force. Erros de IO e
interrupções do próprio restauro deixam progresso retomável; não se remove um
journal incompleto para contornar a guarda. Diretórios e ficheiros de controlo
inseguros, metadados inválidos ou discovery indisponível não significam ausência.

Uma falha de apply tenta compensação com a mesma validação. Se bloqueada, conserva
todos os records, apply_failed e recovery-required. Isto substitui o contrato
intermédio status=applied/completed-only do [ADR 0006](0006-application-output-seeds.md).
Outputs regenerados continuam protegidos de reposição por defeito. --force pode
sobrescrever edições posteriores de alvos com propriedade confirmada.

## Compatibilidade e migração

Journals antigos sem schema ou com schema=1 continuam legíveis. Um applied antigo
permite rollback explícito com o mesmo snapshot; a primeira reposição regista o
novo progresso. Um prepared antigo não permite inferir quais as escritas feitas,
mesmo com --force: requer --backup explícito e --legacy-owned com a lista completa
de alvos cuja propriedade foi revista. Uma lista vazia confirma que nenhum deve
ser reposto. Arquiva-se o metadata original privado em legacy-transaction.json
antes da migração; os backups permanecem intactos. Não há adoção automática dos
184 journals concluídos observados nesta conta.

Backups externos continuam aceites quando selecionados explicitamente. Um pointer
externo não é seguido automaticamente pelo histórico ou pelo recover sem --backup.
Vários backups incompletos exigem seleção. Um diretório repo-* sem journal ou com
metadados desconhecidos bloqueia novas escritas até revisão; não é apagado.
O gestor antigo não entende as fases novas: recuperar journals novos com a versão
atualizada. Conservar os caminhos legados não torna seguro um downgrade concorrente.

## Consulta, simulação e recuperação

```sh
sysworkspace history --layer home --execute
sysworkspace recover --layer home --dry-run --execute
sysworkspace recover --layer home --backup /CAMINHO/DO/BACKUP --execute
sysworkspace rollback --layer home --backup /CAMINHO/DO/BACKUP --dry-run --execute
# Apenas após rever TODOS os alvos de um prepared antigo:
python3 scripts/manage.py recover --backup /CAMINHO/DO/BACKUP \
  --legacy-owned .config/ALVO-CONFIRMADO
# Lista vazia explícita: preservar todos os alvos, sem assumir escritas antigas.
python3 scripts/manage.py recover --backup /CAMINHO/DO/BACKUP --legacy-owned
```

Na CLI central, --execute delega no comando mostrado; --dry-run faz esse comando
executar apenas a validação de leitura. --json continua a mostrar o comando sem
executar o gestor. A simulação reutiliza a validação de propriedade, conflitos e
backups, sem lock nem criação de estado. É uma leitura num instante: escritores
concorrentes podem mudar o resultado de uma execução posterior. history e doctor
também não adquirem lock nem modificam journals; unknown permanece explícito.

## Prova e limites

Testes de subprocesso usam os._exit depois da publicação e durante o restauro,
antes dos checkpoints. Incluem alvos pending independentes com bytes desejados
idênticos, conflitos, checksum corrompido, retry, symlinks, locks entre processos,
migração antiga e dry-run sem efeitos. Não existem failpoints de produção.

O cenário [VM home-recovery](../../automation/testing/VM.md#cenário-home-recovery)
usa exclusivamente fixtures no guest descartável: duas interrupções de processo,
seguidas de dois encerramentos abruptos do QEMU antes dos arranques seguintes.
O harness não emite sync depois da interrupção e verifica recuperação pela CLI.
Isto testa durabilidade no armazenamento virtual disponível; depende dos contratos
de flush do filesystem/dispositivo e não simula corrupção física ou uma aplicação
concorrente maliciosa. Não prova ainda boot, autenticação, rede ou toda a estação.

O contrato original schema=2 inclui bytes/modo/links. A verificação posterior de
rede encontrou um contexto divergente num executável HOME; a baseline anterior
não permite atribuir a causa à substituição. O [ADR 0010](0010-home-inode-metadata.md)
acrescenta metadados privados no schema=3 e prova própria enforcing/ACL/cortes.
Os journals anteriores não ganham atributos históricos que não tinham; a prova
original de durabilidade mantém o seu âmbito, sem os assumir recuperáveis.

## Identidade durante o restauro — 22-10-2026

Um teste de processo reproduziu uma lacuna: depois de remover um destino criado
pelo gestor e perder o processo antes do checkpoint restored, uma aplicação podia
recriá-lo com os mesmos bytes/atributos. Só comparar o estado after voltava a
remover esse novo inode. O teste usa apenas ficheiros sintéticos temporários;
não houve intervenção na conta ativa.

Antes de repor cada alvo, o gestor passa a guardar restore_source na fase
restoring, com inode/f_fsid ou ausência explicitamente observada. O preflight
global e por alvo validam essa identidade antes de retomar; --force não autoriza
uma identidade desconhecida. Um alvo já no estado before pode ser confirmado
sem nova escrita. Os atributos, bytes e identidade do source observado são
também revistos imediatamente antes da publicação do backup ou do unlink.
Isto protege edições concorrentes durante o staging, sem afirmar exclusão de
aplicações ou atomicidade contra escritores maliciosos.

O campo aditivo tem validação estrita nos schemas 2/3 e só pode aparecer nas
fases restoring/restored. Sem o campo, um journal antigo só confirma a identidade
da publicação original, quando disponível, ou o estado before já restaurado;
outra situação exige revisão manual. Mantêm-se os caminhos/locks, a leitura dos
schemas legados e o procedimento para prepared antigo. Um gestor anterior não oferece
esta proteção: recuperar com a versão atual, sem downgrade concorrente.

Os checkpoints usam JSON compacto para evitar o custo do encoder indentado de
Python 3.12 em cada transição. Não mudam chaves, fases, limites, frequência de
checkpoints, fsync, backups ou validação. Não se agregam checkpoints restored:
essa confirmação preserva uma edição posterior de uma aplicação.

O cenário VM home-recovery acrescenta um link independente idêntico após o
segundo corte, confirma recusa mesmo com force e preservação manual sem reescrever
o journal antes de retomar. [Procedimento e limites](../../automation/testing/VM.md#cenário-home-recovery).
