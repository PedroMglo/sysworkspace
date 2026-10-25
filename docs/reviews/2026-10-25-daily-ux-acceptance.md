# Revisão da experiência diária — 25-10-2026

Estado à conclusão da validação técnica: percursos implementados e revistos;
adoção global, commits e publicação ainda não executados sob a suspensão então
vigente. Em 25-10, o utilizador autorizou retomar esses passos junto da YubiKey.
Este documento verifica o objetivo completo;
não transforma uma suite verde ou a contagem do catálogo em entrega concluída.
O resultado posterior da publicação/adoção está no
[registo efetivo de execução](2026-10-25-ux-adoption.md).

## Baseline e instalação efetiva

A consulta remota renovada confirma a PR #18 integrada em 24-10 às 20:50:08 UTC,
head `b57f720fcb574c7e2238f75c1a50c59316712109`; main aponta para
`7d7ff23d31f854c278c624264063af556a2954d7`. Não houve merge, rebase ou atualização
de refs remotas por esta revisão. A worktree própria `ux/daily-management`
foi preparada a partir do checkpoint local `4741247`, com o overlay staged da
migração preservado e as mudanças UX separadas. A publicação posterior não muda
esta baseline de validação.

O launcher global permanece em `/home/pmglo/sysworkspace`; não é a nova interface.
Para executar a continuação de qualquer diretório, sem mudar esse registo:

```sh
SYSWORKSPACE_REPO="$HOME/sysworkspace/local/worktrees/daily-management-ux" sysworkspace ui
```

O [plano de adoção](../UX-ADOPTION.md) mantém o checkout canónico e distingue
publicação de código de aplicação de configurações Linux. Está ensaiado com Git
real em worktrees descartáveis, não aplicado ao checkout real.

## Seis percursos: comportamento e evidência

| Percurso | Resultado observado em teste | Prova principal |
| --- | --- | --- |
| A — Compreender | Pesquisa “VPN”, seleção Tailscale, relações Proton/routing, fontes e voltar a 80x24. Estado não consultado é explicitamente não verificado. | `test_experience_tui.py::test_vpn_search_tailscale_routing_proton_sources_and_back_at_80x24`; API em `test_experience.py`. |
| B — Alteração manual | Preservar local não escreve/oculta; captura só campos suportados, preservando campos privados; reposição usa o commit identificado, mesmo com checkout sujo. | `test_experience_tui.py`, `test_experience_operations.py`, `test_experience_versioning.py`, `test_experience_native_versioning.py`. |
| C — Alteração persistente | Seleciona fonte, abre editor suportado, valida, revê diferenças/efeitos, aplica o alvo exato, verifica e mostra backup/recuperação e Git pendente. | `test_edit_authoritative_source_then_review_apply_and_verify`; concorrência/metadados em `test_experience_operations.py`; assinatura falhada em `test_experience_version_ui.py`. |
| D — Aplicação global | Intenção explícita, origem/candidato exatos, dependências DNF, confirmação seletiva, resultado RPM e adoção/versionamento separados. Projeto/experiência não vira requisito. | `test_experience_installation.py`, `test_package_preparation.py`, `test_package_execution.py`, `test_experience_applications.py`; RPM assinados em raízes temporárias. |
| D — Preparação perdida | Recusa retomar intenção original sem prova. Opção nova permite preencher outra intenção ligada ao journal aplicado, consultando RPM atual; não reinstala nem inventa a anterior. | `test_experience_application_continuation.py`, incluindo interação até falha de assinatura; [ADR 0037](../adr/0037-fresh-intent-after-installation.md). |
| E — Recuperar | Escolhe operação/data/resultado; distingue rollback HOME, interrupção e reaplicação Git. Preflight/conflictos e backup exatos; operações RPM não fingem rollback universal. | `test_experience_recovery.py`, `test_choose_recorded_operation_inspect_plan_and_rollback`, `test_experience_package_history.py`, `test_package_closure.py`. |
| F — Encontrar/decidir | Escolhe domínio, recebe leituras incrementais, abre achado/evidência, encaminha para ação suportada. No HOME temporário repõe, verifica backup/resultado e relê a diferença resolvida. | `test_experience_analysis*.py`; [demonstração de leitura real](2026-10-25-guided-domain-analysis.md); [ADR 0036](../adr/0036-guided-domain-analysis.md). |

Os testes de escrita usam dados, HOME, Git, chaves GPG, RPM e raízes descartáveis.
Não equivalem a testar login, VPN, arranque ou restauro de workloads na estação.
As relações conservam direção/confiança/evidência; não são impacto completo.
Exclusão de um recurso gerido não tem botão genérico: a política revista continua
na sua autoridade e não serve para esconder drift ou apagar histórico.

## Requisitos transversais do objetivo

| Requisito | Estado e evidência atual |
| --- | --- |
| Prioridade UX e diagnóstico curto | `AGENTS.md`, `UX-DELIVERY.md`, README/guia inicial atualizados; comparação antes/depois em `2026-10-24-terminal-experience.md`. P1/P2 históricos não adiam a UI. |
| Entrada TTY/não TTY | Entrada real em PTY e framework a 80x24; sem TTY, resumo estável. `ui` sem terminal explica o limite e termina. CLI básica não importa Textual. |
| Resumo útil | Checkout/perfil/branch/ref reais; propostas Git separadas de achados; data/cache/âmbito. Sem leitura da máquina, contagens permanecem desconhecidas. |
| Pesquisa e identidade | Nome/finalidade/comando/pacote/destino/termos naturais e aproximação só de leitura. As escritas recebem ID/pacote exatos e recusam seleção aproximada. |
| Componente e navegação | Resumo, ações, fonte/gestor, relações, procedimentos, detalhes expansíveis, ajuda, copiar, voltar, resize e no-color. Voltar de análise atualiza a evidência em memória sem novas sondas. |
| Estados Git/proposta/máquina | Fonte aprovada resolvida a SHA, patches staged/unstaged separados e observação datada. Reposição de Git lê dados da referência, nunca executa código histórico. |
| Planos/compatibilidade | Novos contratos `schema=1` para operações avaliadas; alvo/diff/efeitos/privilégios/exclusões/limites. Previews legados de argv conservados e identificados. |
| Managers e recuperação | HOME/system/pacotes existentes continuam writers; locks/journals/metadados legados mantidos. Fonte/estado/política/índice são revalidados; escrita iniciada não é cancelada como leitura. |
| Commit focado nativo | Diffs/provas exatos, scanner, hooks, assinatura e seleção de paths. Git/GPG reais descartáveis demonstram preservação do índice alheio e recusa por concorrência. Falha depois de aplicar mantém Git pendente visível. |
| Consulta segura | Sem sudo/autorização automática. Guardas do leitor comum impedem getters firewalld não privilegiados e clientes DNS/energia que podem ativar daemons. Análise usa propriedades passivas, sem GetAll/resolução de nomes. |
| Separação de privilégio | Entrada da UI e setup recusam UID 0 antes de dependências/leitores/processos. Os gestores mantêm autenticação nativa na ação selecionada; o teste PTY é executado como utilizador normal. |
| Eficiência | Catálogo reutilizado, sem sondas por tecla; quatro leituras concorrentes, orçamento/cancelamento/resultado parcial. Cache datada e desatualizada depois de escrita/60 s, sem autorizar escritas. |
| Atualizar e perfis | Atualização explícita relê declarações externas; o perfil portable mostra/compara a origem efetivamente selecionada. Leituras lentas antigas não substituem cache recente. HOME e análise por domínio mantêm âmbitos e invalidação separados no resumo. |
| Dependências | UI opcional com versões/hashes e ambiente isolado; setup explícito. Sem pip global/user, servidor, DB, daemon residente ou LLM para usar a ferramenta. Erros têm caminho de reparação. |
| Achados | Seis categorias; owner/componente/evidência/data/âmbito/consequência/gravidade/confiança/proposta/risco/recuperação. Agrupamento visual não afirma causa nem permite aplicação em massa. |
| Sem falsos defeitos | Opcional ausente, alias/máscara, atualizações normais, runtime e metadados incompletos têm testes próprios. Não há pontuação de saúde. |
| Privacidade e projetos | Só caminhos/campos declarados e metadata global; sem captura recursiva HOME/.config, perfis autenticados, arquivos privados ou dados de workloads. AI Local/Symbiont, Coucou/Mochi, LinuxToys e dock mantêm as decisões anteriores. |
| Código/testes/documentação | Recolha/modelo/operações/apresentação separados; CLI/TUI partilham a API, sem raspagem de saída humana ou shell montada com inputs. Guias e ADRs distinguem disponível, limitado e pendente. |
| Disponibilização final | Executada após a retoma autorizada: [publicação e adoção efetivas](2026-10-25-ux-adoption.md), com registo global preservado, assinatura/hooks e sem merge automático. |

## Doze testes de aceitação da experiência

| Item do objetivo | Evidência comportamental |
| --- | --- |
| 1 — TTY útil/não TTY não bloqueia | `TerminalEntryPointTests` com PTY real de `/tmp`; `test_no_tty_default_and_legacy_json_contract`. |
| 2 — VPN sem IDs | Pesquisa/navegação Tailscale/Proton/routing/fontes em `TerminalInteractionTests`. |
| 3 — Teclado/ajuda/erro/cancelar/resize/sem cor | `test_experience_tui.py`, `test_experience_analysis_ui.py`; erro do catálogo mantém histórico acessível. |
| 4 — Componente legível | Resumo e ações antes de fontes/relações/evidência expansíveis; testes de componente e retorno de análise. |
| 5 — Adotar/versionar/repor preservando pessoal | Gestor HOME real e Git/GPG descartáveis; testes de captura, fonte, plano e assinatura nativa. |
| 6 — Índice alheio/falha de assinatura | `test_experience_native_versioning.py` e telas de resultado; sem desativar controlos. |
| 7 — Git aprovado versus checkout e concorrência | `test_restore_uses_identified_commit_and_preserves_dirty_checkout_private_fields_and_personal_file`, guardas de fonte/inode/metadados e hook. |
| 8 — Não ampliar seleção/unknown não é saudável | Seletores exatos HOME/RPM, confirmação crítica, fixtures externas/sem permissões; ausência opcional não aplicada. |
| 9 — Backup/idempotência/falha | HOME rollback/recover com conflitos e journals; replay RPM assinado e repetição na raiz isolada; encerramento humano conserva limites. |
| 10 — Sonda lenta/cache | Ajuda/navegação durante leitura, orçamento, cancelamento sem resultado tardio, cache invalidada e plano fresco para escrita. |
| 11 — Opcional/máscara sem falso problema | `test_optional_absence_and_normal_updates_are_not_problems_but_missing_approved_requirement_is`, `test_intentional_mask_alias_and_static_service_do_not_create_failed_enablement`. |
| 12 — CLI/JSON/help sem efeitos | Contratos legados e novos, `--help` sem consulta/instalação/autenticação, recuperação CLI sem a dependência UI. |

## Deltas P2 e limites na máquina real

Leituras novas reutilizaram a baseline P2, sem repetir as VMs históricas. Catálogo
válido e históricos legíveis sem recuperação pendente. A matriz offline tem 253
fontes, zero órfãos, zero fontes legadas, zero relações por resolver e uma dimensão
de responsabilidade desconhecida em `observed-config:coucou`, fora do âmbito
atual. As observações publicadas dessa matriz não certificam runtime atual.

A análise rápida e os 11 domínios mostraram as diferenças preservadas no relatório
guiado: 19 inputs sob holds, mais `plugins.lua`/`spatial/Theme.qml`; RPM Fusion
difere só na representação textual, com opções INI equivalentes. São os âmbitos
já preservados em P2, não novos defeitos a reconciliar. Os 23 tipos SELinux
anteriormente autorizados foram novamente comparados com a política: 23 conformes,
zero tipos diferentes, sem relabel. Boot completo, ficheiros protegidos, firewall/
nftables/SSH e efeitos físicos permanecem limitados ou indisponíveis sem nova
revisão específica; não houve tentativas de autenticação nesta etapa.

DNS agora lê apenas uma propriedade do resolver já existente, conservando IPv4
e IPv6 e sem provocar resolução ou arranque do serviço. Os leitores comuns
recusam caminhos que poderiam abrir Polkit ou ativar daemons. O inventário legado
mantém `schema=1` e passa a devolver indisponibilidade nesses campos; o contrato
estruturado novo está na análise. Não converter essa indisponibilidade em ausência.

Não se aplicaram fontes à sessão, serviços, pacotes, autenticação, boot, drivers,
firewall, DNS ou routing nesta revisão. O [incidente anterior de isolamento de
autenticação](2026-10-25-native-operation-review.md#incidente-no-isolamento-de-um-teste)
continua documentado; não se afirma que contadores privados foram verificados.

## Medição e registo da validação

Três consultas nativas de `/tmp`, com caches existentes: medianas de 0,457 s
para resumo sem TTY, 0,495 s para pesquisa VPN e 0,462 s para componente Tailscale.
Ensaio Textual 80x24 com catálogo/Git reais e sondas proibidas: carregamento do
resumo 0,361 s; teclas até idle entre 0,083 e 0,097 s. Metas locais: abertura
quente até 2 s e interação até 0,5 s. Não são garantias de arranque a frio/CI.

A análise rápida demorou 2,58 s e os domínios 1,11–1,74 s no ensaio inicial;
a leitura posterior de rede com DNS passivo demorou 1,98 s. Orçamentos de leitura
não interrompem à força uma sonda já iniciada; o resultado tardio é descartado.
Não se introduziu tuning do PC ou alteração dos controlos de benchmark existentes.

O benchmark obrigatório foi executado isoladamente, com três amostras e a main
remota como referência; foi indicada também a referência de contrato aprovada,
sem a alterar. Restauro: mediana **1,7231 s**, 28,4 MiB RSS e razão **1,0095**;
diff de 5000 pacotes: **0,0655 s**, 34,5 MiB RSS e razão **1,0162**. Passaram os
limites absolutos e a regra relativa de 2× + 100 ms. A referência primária já usa
o mesmo contrato, pelo que não foi necessário usar a alternativa. Não são
medições de restauro de dados reais ou performance de workloads.

Validação final executada sobre o código candidato:

- **2029 testes gerais em 291,913 s**, sucesso, com 25 dispensas da dependência
  opcional de UI no Python do sistema.
- **138 testes da experiência em 148,277 s**, sucesso, sem dispensas no ambiente
  Textual; inclui PTY normal, navegação, fontes/perfis/cache, edição, escrita,
  histórico, recuperação, instalação/adoção e falhas de assinatura.
- `security_gate.py ci` passou: política, histórico gitleaks, validação estrutural,
  Ruff/Bandit, actionlint, zizmor e shellcheck. A verificação complementar inclui
  todos os ficheiros públicos novos/unstaged, não apenas o índice Git.
- Referências locais de onze documentos verificadas, `git diff --check` limpo
  e benchmark com limites existentes aprovado conforme os valores acima.
- Auditoria estrita das dependências fixadas de segurança, Ansible e UI passou
  sem vulnerabilidades conhecidas reportadas; isto é evidência datada, não uma
  garantia futura. As versões efetivas do ambiente UI correspondem ao lock.

Os seis ficheiros da outra sessão, os bytes/modos/blobs do seu índice, HEAD e o
overlay staged da migração foram novamente comparados e preservados. O registo
global mantém o canónico e modo 0600. À conclusão desta validação ainda não havia
commit/push desta continuação.

Publicação e adoção exigem ainda evidência real própria; os ensaios e este
relatório não as substituem. A implementação está pronta para essa sequência
revista, agora autorizada pelo utilizador. O objetivo completo só termina depois
desses passos e da validação pós-adoção estarem concluídos.
