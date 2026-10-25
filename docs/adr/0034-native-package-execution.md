# ADR 0034 — Execução de planos RPM com identidade e âmbito fixos

Estado: implementada na continuação UX, validada em fixtures; não adotada globalmente.

## Decisão

Estender o gestor de pacotes com `packages.apply_prepared`, usando o lado root
existente (`system_root.py package-apply`). Não acrescentar um segundo solver,
daemon ou instalador. DNF5 mantém transação, assinatura, RPM e histórico.

Depois da preparação, guardar contexto privado com checkout, referência, índice,
perfil e intenção. `installation-review` revalida os artefactos e gera um token
de execução; não pede sudo. Separar esta revisão da ação explícita de instalar.
O contexto fixa também o hash dos módulos do motor privilegiado: uma atualização
de código durante preparação/autenticação exige nova avaliação.

O processo root recebe a identidade nativa `SUDO_UID`, sem passwords no protocolo.
Exige a preparação privada desse HOME, UUID exato, ficheiros regulares limitados
e contexto/token intactos. Consulta Git com a identidade do utilizador, sem helpers,
configuração global, acesso remoto ou refresh do índice. Fixa hashes de packages,
catalog e capture-policy; os seus campos continuam nas fontes autoritativas.

Antes de executar: conferir versão Fedora/arquitetura, base RPM, índice/ref/fontes,
receitas protegidas, efeitos e atualização offline. Uma atualização descarregada
também bloqueia, mesmo sem `/system-update`. Ausência de permissões ou schema
desconhecido não equivale a ausência de atualização.

Sob o lock legado `/run/lock/fedora-hyprland-system.lock`, copiar os RPM uma vez
para snapshot privado root, conferindo tamanho/hash durante a cópia. Não seguir
links/hardlinks nem executar código histórico. Exigir assinaturas/digests com
política RPM `all` e confiança existente; não importar chaves automaticamente.
Usar macros/plugins RPM de sistema, sem macros privados do utilizador.

DNF faz replay estrito desse snapshot, cache-only, com origens vazias privadas,
`gpgcheck` e `localpkg_gpgcheck` ativos. Sem `ignore-*`, `skip-*`, remoções ou
alterações ao JSON DNF para forçar sucesso. Revalidar fontes/estado depois da
autenticação e da cópia. A UI não permite cancelar a escrita como se fosse leitura.

Confirmar o resultado nativo e todo o inventário RPM esperado. Isto não certifica
o funcionamento da aplicação ou todos os efeitos de scriptlets. Repetição da mesma
operação só devolve “já aplicada” após confirmar registo, estado posterior e fontes;
não repete o replay com flags permissivas.

## Estado e recuperação

Registos separados em `/var/lib/fedora-hyprland/package-operations/<id>/`:
resumo público sem credenciais, snapshots/logs/intenção privados e estado RPM
anterior. Não são backups de dados ou configuração nem journals HOME reversíveis.
Não sobrescrever `last.json` dos ficheiros ou mudar paths legados de recuperação.

Uma falha pode ter executado scriptlets mesmo sem mudar versões RPM: guardar
`needs-review`, preservar log e não anunciar máquina inalterada ou rollback.
Operação pendente bloqueia novas aplicações guiadas e novo apply de ficheiros.
Recuperação de journals de ficheiros antigos conserva o seu mecanismo e âmbito.
Usar a versão atual para diagnosticar operações RPM interrompidas; versões antigas
conhecem o lock comum mas não o novo estado de revisão depois de interrupção.

Não há rollback universal de DNF. Versões retiradas, dados e scriptlets podem exigir
recuperação manual. Para ações críticas, o operador deve rever o procedimento do
domínio e preparar backup/teste/recuperação aplicáveis antes do ACK específico.
O ACK é uma declaração do operador, registada com os pacotes/ações; não cria
backups nem constitui prova automatizada de um teste externo.

`package_history.py` consulta apenas journals públicos limitados e o marcador,
validando tipo, ownership, ancestrais e esquema. CLI `package-history`/
`package-operation` e a TUI permitem escolher explicitamente data/pacote/resultado.
Não leem logs, intenção privada, artefactos ou toda a base RPM. Registos indisponíveis,
truncagem e bloqueio desconhecido ficam explícitos. A consulta CLI não depende do
catálogo nem de Textual. Voltar a uma operação relê o seu registo exato.

O encerramento assistido das revisões está na [ADR 0035](0035-native-operation-review.md):
decisão humana explícita e metadados duráveis, sob exclusão nativa DNF/RPM. Não é
rollback de pacotes/dados e não transforma resultados incertos em instalação
verificada. Não apagar `package-active.json` para contornar o bloqueio.

## Continuação para Git

Depois de instalação permanente verificada, preencher a adoção com a intenção
escolhida. Conferir prova root, pacote, checkout, perfil e versão antes da captura.
Guardar só o delta da aplicação e reutilizar hooks/assinatura nativos. Se a
assinatura falhar: máquina alterada, Git pendente; não reverter/reinstalar RPM.
Planos antigos do protótipo sem contexto exigem nova preparação; não migrar ou
eliminar backups HOME/sistema para adaptar este protocolo novo.

Referências: [preparação](0033-native-dnf-preparation.md),
[padrão VM existente](../../automation/testing/vm_session_bootstrap.py),
[replay DNF5](https://dnf5.readthedocs.io/en/latest/commands/replay.8.html),
[estado offline DNF5](https://github.com/rpm-software-management/dnf5/blob/5.4.6.0/include/libdnf5/transaction/offline.hpp).
