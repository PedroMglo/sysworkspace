# Contratos de observação (schema 1)

Consumidores automáticos, incluindo o Guardian, observam e propõem. A saída
legível/JSON não concede autorização de escrita. Comandos abaixo não pedem sudo,
não refrescam DNF/Git remoto, não iniciam serviços e não adotam estado.
Operações explicitamente selecionadas de output/cache são privadas. A duração
varia com o host, estado do systemd, volume Git e timeouts; medir no PX13 antes
de estabelecer budgets. Não usar ausência de resposta como ausência de recurso.

A consulta Flatpak chama a listagem de utilizador apenas com um repositório
já inicializado. A consulta npm usa modo offline e uma cache temporária.

| Comando | Campos principais | Código de saída |
|---|---|---|
| `status --json` | `schema`, `captured_at`, `profile`, `packages`, `home`, `system`, `flatpak`, `applications` | 0 = relatório emitido, consultar `available` |
| `status --maintenance --json` | `schema`, `captured_at`, `preflight`, `checks`, `candidate_qualification`, `independent_backup_restore`, `execute`, `update_authorized` | 0 sem findings observados, 1 atenção, 2 incompleto; nunca qualificação |
| `doctor --json` | `schema`, `captured_at`, `recovery_required`, `recovery_status_complete`, `runtime_review_required`, `home_recovery` | 0 relatório emitido, não prova recuperação |
| `health --json` | `schema`, `captured_at`, `sources`, `backup_evidence`, `backups` | 0 sem findings atuais no âmbito, 1 atenção/indisponível (compatível) |
| `boot --json` | `schema`, `captured_at`, `sources`, `efi`, `complete_in_supported_scope` | 0 relatório; `--check` 2 incompleto |
| `boot --recovery ... --json` | `schema`, `captured_at`, `boot`, `esp`, `verdict`, `findings`, `complete_in_supported_scope`, `bootability` | `--check` 1 findings, 2 incompleto sem findings, 0 sem findings no âmbito |
| `recovery-readiness --json` | `schema`, `captured_at`, `publication_evidence`, `compared_commit`, `summary`, `full_recovery`, `checkout`, `home` | `--check` 0 acordo com refs cacheadas, 1 risco, 2 incompleto/erro |
| `drift --json` | `schema`, `captured_at`, `scope`, `summary`, `resources`, `limitations` | 0 relatório emitido; com `--check`, 2 se houver observação incompleta, 1 para drift com observação completa |
| `coverage --json` | `schema`, `captured_at`, `complete`, `pending`, `domains`, `live_audit_complete` | 0 relatório emitido; ler `complete` e `pending` para avaliar cobertura |
| `desktop-doctor --json` | `schema`, `generated` (campo histórico), `checks`, `summary` | saída histórica preservada; `packages.py compat` exige checks úteis e trata warn/unknown como atenção |

`captured_at` e `generated` são timestamps ISO-8601 de captura, não de
instalação. Em `status`, `home.available` indica que há um relatório para
consultar. `home.complete=false` e registos `status=unknown` assinalam alvos
cuja comparação falhou, mesmo quando outros alvos já apresentam diferenças.
Para `health`, `owner` pode agora ser `unknown` ou um nome de projeto
inferido; usar `ownership` (`host-declared-fragment`, `project-name-hint`,
`unknown`) e `management=observe-only`. Declaração de fragmento não prova saúde
nem autoriza controlar workload; `application_health=not-assessed`.
`backups` sem evidência não é backup verificado. Os campos anteriores permanecem;
a alteração semântica de `owner` corrige a classificação implícita de host.

Em `boot --recovery`, a lista `boot.entries[].initrd` pode incluir um
resultado para a imagem literal e outro, `unknown`, para o sufixo
`$tuned_initrd` do TuneD. A observação da imagem literal permanece válida
quando a expansão do GRUB fica por verificar.

Para `recovery-readiness`, `worktrees[].dirty` inclui ficheiros não seguidos
que o Git não ignora. `worktrees[].unpublished_detached_commits` mede commits de
um HEAD detached fora das refs remotas em cache. Com `--no-worktree-status`,
ficam por verificar os ficheiros dos outros worktrees acessíveis.

Amostra local Fedora 44 sem privilégios de root em 01-01-2027, revisão
`682f75f`. `status` 1,16 s, `drift` 2,65 s, `doctor` 0,22 s, `health`
0,71 s, `recovery-readiness` 1,03 s e `coverage` 0,26 s. São tempos de uma
passagem com observações incompletas em vários comandos. Consumidores devem
aceitar campos adicionais e distinguir relatório parcial de erro sem JSON.

A execução de DNF preparado e operações HOME/system mantém os contratos
específicos, locks, tokens/seleção e autenticação nativa já documentados; não
consumir `status` ou `health` como gatilho de aplicação. O preview legado de argv
não é avaliação de transação. Não há novo executor de updates nesta revisão.
