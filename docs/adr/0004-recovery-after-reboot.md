# ADR 0004 — Recuperação de configuração após reboot

Estado: aceite; implementação versionada e provada em VM, sem aplicação ao anfitrião.

## Problema observado

O ensaio numa VM Fedora 44 interrompeu uma transação depois de instalar o ficheiro
journald e antes da ação de restart. Após reboot, o serviço arrancou com esse
ficheiro. O recover repôs o original, mas ignorou a ação ainda pending: o serviço
ativo continuou com a configuração intermédia. A renovação do PID, exigida pelo
ensaio, demonstrou a falha. Testes só no mesmo boot não detetavam este caso.

## Decisão

Novos journals versão 2 guardam boot_id opcional, lido de /proc. Na recuperação,
se esse identificador e o atual forem válidos e diferentes, ações pending de
reaplicação são consideradas quando observam um ficheiro efetivamente restaurado.
O estado running é persistido antes do comando; falhas continuam recuperáveis.
O restart usa try-restart, preservando serviços parados, e reload de firewalld
mantém a condição de serviço ativo. Não reexecuta ações arbitrárias ou não
relacionadas com os ficheiros restaurados.

No mesmo boot, sem ficheiros restaurados ou quando alterações posteriores foram
preservadas, não acrescenta essas ações pending. As ações anteriormente done/running
conservam o comportamento de rollback. Sem boot_id verificável, incluindo journals
antigos, mantém a recuperação anterior e reporta recovery_warnings para revisão
manual do runtime. Doctor expõe runtime_review_required; não infere um reboot.

## Compatibilidade e limites

Não muda payload, versão do journal, destinos, backups, locks ou exclusão mútua.
Leitores antigos ignoram o campo adicional, mas não oferecem esta garantia de
renovação do runtime após reboot; usar o motor atualizado para recuperação.
Rollback/recover não garantem reversão integral de pacotes ou efeitos externos.

Não foi acrescentado um modo de falha no gestor de produção. A interrupção é
injetada só pelo programa guest, protegido pela identidade da VM descartável.
O teste usa reboot normal e não prova durabilidade perante falha física de energia.

## Validação

Regressões isoladas cobrem boot diferente, mesmo boot, ausência de escrita,
journal legado, falha/repetição e alterações manuais preservadas. A VM reproduziu
a falha antes da correção e passou com recover, ficheiros restaurados e PID
renovado depois. Guia: [VM](../../automation/testing/VM.md); operação:
[recuperação](../RECOVERY.md). Nenhuma política crítica do anfitrião foi alterada.
