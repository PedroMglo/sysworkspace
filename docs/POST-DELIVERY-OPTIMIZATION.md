# Pós-entrega: auditoria de otimização e melhorias diferidas

> Adenda solicitada em 22-10-2026 para a PR #18. Este documento é uma **fila de trabalho e contrato de aceitação futura**, não uma autorização para alterar a workstation. Complementa [DELIVERY](DELIVERY.md), [COVERAGE](COVERAGE.md), [OPERATIONS](OPERATIONS.md), [TOOLS](TOOLS.md) e [RECOVERY](RECOVERY.md). **Não substituir a ordem nem atrasar as provas da missão principal.**

## 1. Ordem vinculativa e regra de não interferência

1. **P0 — Apenas correções comprovadamente essenciais, quando surgirem.** Intervir durante a missão principal somente se houver uma regressão reproduzida, risco concreto de segurança/perda de dados, violação da autoridade única por recurso ou defeito que bloqueie diretamente os critérios existentes. Registar evidência, impacto, correção mínima, testes e recuperação; não confundir suspeitas de duplicação com defeitos comprovados. Respeitar aprovação para aplicar mudanças críticas ao anfitrião.
2. **P1 — Concluir primeiro a missão atual.** Prosseguir os critérios, lacunas, cenários VM, documentação, validações, assinaturas, commits e CI de [DELIVERY](DELIVERY.md), sem desviar agentes para interfaces novas, refactors cosméticos ou limpeza geral.
3. **P2 — Auditoria final obrigatória de qualidade, sobreposição e otimização.** **Depois** de satisfeitos os critérios da missão principal no âmbito suportado, e **antes de declarar a PR pronta**, comparar as fontes versionadas e o estado efetivo permitido do Fedora. Corrigir apenas problemas comprovados, com plano, testes, avaliação de impacto e recuperação; documentar tudo o que não pode ser corrigido de modo seguro. Não exigir que todos os recursos da estação sejam adotados para encerrar a revisão.
4. **P3 — Melhorias opcionais de usabilidade.** Apenas após P1 e P2, selecionar propostas desta página por benefício mensurável, complexidade e riscos. Se não forem justificadas ou não couberem nesta PR, conservar a proposta para trabalho futuro, sem implementação nem bloqueio de merge. Qualquer P3 que entretanto resolver um bloqueio real de P1 pode ser reclassificada como P0, com evidência explícita.

As fases P2/P3 não devem mudar grupos de aplicação, defaults, layouts ativos, políticas VPN, autenticação ou boot enquanto P1 está em curso. Preparar a lista no Git não é aplicar nada ao anfitrião. A exclusão explícita da reconciliação **Coucou/Mochi** e as fronteiras com projetos, dados e credenciais permanecem em vigor.

## 2. O que já existe: não duplicar

Avaliação do estado versionado na branch da PR #18, em 22-10-2026; confirmar novamente antes de executar trabalho final.

| Necessidade | Capacidade existente | Consequência para futuras alterações |
| --- | --- | --- |
| Localizar e compreender | CLI: list, inspect, paths; catálogo e guias por domínio | Evoluir apresentação/atalhos; não criar segundo catálogo com verdade diferente. |
| Relações e impacto conhecido | dependencies, --reverse, --live, --mermaid, evidência datada | Não prometer um grafo completo de impacto nem inferir dependências por coincidência. |
| Inventário e novas observações | inventory, discover, audit, coverage, owners, generated, binary | Não adotar observações ou publicar estado privado automaticamente. |
| Diferenças desejado/real | drift com estados unknown/excluded e verificadores selecionados | Nunca traduzir unknown em ok nem fazer reconciliação automática. |
| Comparação entre momentos | snapshots e diff do workstation.py; histórico dos gestores | Reutilizar antes de introduzir checkpoints ou outro motor de snapshot. |
| Escrita controlada | plan/apply por layer, system/manifests, HOME gerido, packages/tooling | Manter um único escritor por destino; não adicionar Ansible concorrente. |
| Recuperação | history/rollback/recover, journals HOME/system e ensaios isolados | Reverter uma transação não equivale a restaurar a máquina inteira; pacotes/boot/dados têm procedimentos distintos. |
| Administração visual | Cockpit local, comandos de diagnóstico rede/desktop | Avaliar benefício real antes de instalar servidor, TUI ou daemon adicional. |
| Configurações por responsabilidade | Onze domínios, manifests/files.json e system.json, seeds/fragmentos | As origens Git podem mudar; destinos Linux e writers continuam contratados. |
| Links | Symlinks declarados HOME, incluindo links de ativação systemd e máscaras /dev/null | Validar cada link e a sua semântica; nem todo link é lixo nem é defeito. |

## 3. P2 — Auditoria final obrigatória do sistema **versionado**

**Contrato detalhado de aceitação:** [FINAL-CONFIGURATION-REVIEW](FINAL-CONFIGURATION-REVIEW.md). Nesta fase pretende-se **consistência da configuração da máquina** e validação do arranque/ativação, não tuning genérico de performance.

Executar uma análise **read-only antes de propor correções**, contra o checkout revisto e o anfitrião real (se disponível e autorizado). Distinguir em todos os resultados: DECLARADO, EFETIVO, OBSERVADO, INFERIDO, DESCONHECIDO e FORA DO ÂMBITO. O Git sozinho não comprova o estado efetivo do Fedora.

### 3.1. Fontes de verdade, duplicações e responsabilidades

- Conferir unicidade dos destinos em manifestos HOME/system, links, ações e respetivos managers; identificar colisões de conteúdo, seeds/fragmentos sobrepostos, entradas repetidas, overrides órfãos e múltiplos writers sobre o mesmo ficheiro/recurso.
- Comparar origens próprias com políticas vendor, outputs gerados, preferências privadas da aplicação, DNF/Flatpak, extensões/uv/npm globais e configurações de projetos **sem tomar posse** de recursos externos.
- Distinguir duplicações reais de artefactos esperados (fonte Git versus ficheiro instalado, suporte portable/original, vários kernels, dependências RPM, drop-ins cumulativos, aliases legítimos).
- Para cada duplicação: provar que é semanticamente redundante **e não apenas semelhante**; decidir manter, consolidar ou propor remoção sem alterar defaults indevidamente.
- Não remover os antigos diretórios/journals/locks de recuperação com nome fedora-hyprland, nem apagar arquivos legados só pelo nome/idade. A limpeza precisa de contrato de migração e provas de recuperação.

### 3.2. Precedência, relações efetivas e configs sobrepostas

- **systemd:** unidades vendor, drop-ins de sistema/conta, instâncias/templates, generators, aliases/máscaras, Wants/Requires/After/Before, timers e autostarts; comparar ativação, carregamento, necessidade de daemon-reload e efeitos sem inferir origem histórica. Sinalizar serviços redundantes ou que arrancam duas vezes, mas não os desativar pela mera presença de nomes semelhantes.
- **Rede:** NetworkManager profiles/dispatcher, conexões VPN, firewalld permanent versus runtime, zonas/policies, nftables, rotas e fwmarks IPv4/IPv6, DNS/systemd-resolved, Docker/Podman e interfaces transitórias. Preservar Proton VPN kill switch, Tailscale, LAN e DNS; não capturar contas, certificados ou parâmetros privados.
- **Desktop e conta:** Hyprland/DMS, outputs gerados versus inputs/seeds, regras/atalhos com precedência, XDG/autostart, MIME/portals, temas e config fragmentada. Confirmar o escritor efetivo antes de eliminar valores duplicados.
- **Hardware e kernel:** sysctl.d versus runtime, modprobe, udev, NVIDIA/AMD, energia/perfis/suspensão, mounts/fstab, boot args e Secure Boot; não supor que a fonte no Git prova o efeito no kernel/firmware.
- **Segurança:** PAM/authselect, sudoers, SSH/Polkit, SELinux, permissões, ownership, ACL/xattrs e exposição efetiva. Nunca testar bloqueios de login, alteração de rede crítica ou reboot como experimento na estação ativa.
- Rever as arestas do grafo: origem com evidência, sentido, tipo de relação, confiança, âmbito e atualidade. Identificar relações contraditórias, obsoletas, falsas atribuições de proprietário e dependências inferidas como efetivas. Remover/corrigir apenas com prova reproduzível; referências desconhecidas ficam explícitas.

### 3.3. Symlinks, diretórios e resíduos

- Auditar especificamente **todos os links geridos**, incluindo alvos, caminhos relativos/absolutos, links quebrados, ciclos, transitividade, destino inesperado, ownership, permissão, contexto SELinux e interação com backups/restauro.
- Tratar máscaras systemd para /dev/null, links .wants/.requires e links para ficheiros vendor como usos intencionais quando comprovados. Não substituir automaticamente por cópias; não apontar /etc para um checkout Git mutável.
- Distinguir symlinks externos válidos (ex.: armazenamento do utilizador), recursos criados por aplicações e configurações efetivamente órfãs. Nunca seguir symlinks durante varrimento genérico de diretórios privados.
- Procurar scripts locais substituídos, autostarts desnecessários, unidades antigas, wrappers duplicados, ficheiros temporários persistentes e nomes legados. **Sem eliminação automática**: prova de não utilização, consulta a referências externas, classificação de risco, proposta de quarentena/backup e confirmação específica.

### 3.4. Coerência do Fedora e qualidade do arranque — não tuning de performance

A auditoria de P2 é **funcional e arquitetural**. A especificação completa, a matriz de evidência e os critérios de fecho estão em [FINAL-CONFIGURATION-REVIEW](FINAL-CONFIGURATION-REVIEW.md).

- Criar baseline observável de **configurações geridas e destinos efetivos**, quantidade e tipo de conflitos comprovados, links quebrados, serviços/ativadores duplicados, estados systemd inesperados, referências órfãs, overlays indevidos e erros de arranque/sessão relacionados com recursos geridos. Preservar indisponibilidades/limites; não transformar contagens em “estado saudável” por omissão.
- Procurar arranques mal configurados (ordem, dependências, double-start de autostart/systemd, `NeedDaemonReload`, timers, aliases e máscaras incorretos), ficheiros inconsistentes e configurações que se sobrepõem sem owner único.
- Validar a necessidade/efetividade das fontes atuais face aos defaults vendor e ao runtime, com atenção a Proton VPN + Tailscale, DMS/Hyprland, permissões e SELinux; preservar configurações dinâmicas e externas.
- Separar symlinks intencionais de links partidos/desnecessários, cópias realmente redundantes de fontes/targets distintos e scripts legacy necessários à recuperação de resíduos que já não têm consumidores.
- Cada correção exige prova da causa, plano seletivo, testes e recuperação. **Não** desativar serviços, alterar sysctl/energia/GPU, remover pacotes, alterar segurança nem executar uma “limpeza total” apenas para reduzir números.
- Registar **antes/depois da coerência** (desvio corrigido, links válidos, owner único, arranque correto, testes de ausência de regressão). Tempos de boot/CPU/RAM/bateria só são relevantes para demonstrar um efeito funcional concreto quando a correção o exigir; otimizações genéricas de performance estão fora do objetivo P2.

### 3.5. Execução, evidência e aceitação P2

1. Confirmar que os critérios P1 estão fechados no âmbito declarado e que a branch está consistente; gerar inventário/drift/audit e baseline privada **antes** de qualquer escrita; preservar trabalho de outros agentes/worktrees.
2. Produzir uma matriz de achados: ID, recurso, path, owner, estado desejado/efetivo, evidência e data, duplicação/conflito/precedência suspeito ou **confirmado**, severidade, impacto, proposta, risco, backup/rollback, autorização e teste. Separar desconhecidos de conflitos.
3. Classificar ações como **corrigir**, **manter intencionalmente**, **isolar de gestão**, **adiar** ou **requer autorização**. Não exigir que recursos de terceiros/pessoais sejam geridos nem que o total de observações pendentes desça artificialmente a zero.
4. Testar fontes e diffs com check.py, suite, hooks/scanners e verificadores do domínio; em container/VM testar aplicação seletiva, segunda aplicação/idempotência, rollback, falha/recover e regressões concretas. Para effects reais de VPN/login/boot/GPU/dados usar apenas métodos autorizados, com recuperação previamente preparada.
5. Só aplicar ao PC as mudanças no âmbito explicitamente autorizado. Mudanças destrutivas, de rede/autenticação/boot, e limpeza de recursos pedem autorização específica. Não modificar dados, credenciais, containers/workloads, projetos e componentes excluídos.
6. Registar relatório final datado em docs/reviews/ (apenas informação sanitizada) com **antes/depois mensurável**, comandos/âmbito e decisões justificadas; resultados locais sensíveis em local/ fora do Git. Atualizar as fontes, manifests, documentação e testes se uma correção legítima for aplicada.
7. **Critério de fecho:** não restarem conflitos críticos **comprovados e não tratados** nos recursos geridos e auditados; todos os desconhecidos, exceções e riscos remanescentes estão explicitados; nenhuma duplicação, link ou serviço foi apagado sem prova; CI/recuperação/uso normal não regrediram. Isto **não** certifica ausência de problemas em toda a máquina ou ganho de performance sem medições.

## 4. P3 — Fila opcional de UX e gestão (adiada até P1 + P2)

Ordem sugerida, sem compromisso de implementar tudo nesta PR. O modelo de utilização e os testes de experiência pretendidos estão em [DAILY-WORKFLOW](DAILY-WORKFLOW.md). Primeiro identificar extensão mínima da CLI existente, sem motores paralelos.

| Proposta | Prioridade depois de P2 | Evitar duplicar / contrato inicial |
| --- | --- | --- |
| Edição orientada a componentes (edit COMPONENTE) | Alta | inspect + paths já indicam as fontes; abrir apenas a fonte **autoritativa** num editor escolhido, sem aplicar, sem aceitar paths arbitrários de fontes externas. |
| Explicação e pré-visualização de impacto (explain/impact) | Alta | Projeções legíveis de inspect/dependencies --reverse/--live; evidências, incertezas e limites, sem declarar dependências completas. |
| Alterações recentes (changes) | Alta | Compor snapshots/diff, Git e drift; não inventar histórico de alterações não observado. Sem ler diffs privados indiscriminados. |
| Descoberta e plano de limpeza (cleanup scan/plan) | Alta | Usar discover/coverage/owners e matriz P2; read-only/plan primeiro, sem rm genérico, sem remoção automática ou gestão de dados pessoais. |
| Adoção guiada (adopt COMPONENTE) | Média | Transformar descobertas em **proposta** de manifestos/owner com pré-visualização, seleção humana, sem copiar contas/credenciais; reutilizar track-package onde aplicável. |
| Checkpoints limitados (checkpoint create/diff/restore) | Média | Reutilizar snapshots, Git, journals e backups; declarar explicitamente cobertura e restauro por recurso. NÃO prometer snapshot universal nem substituição de Btrfs/backup externo; restaurar só com plan/autorização. |
| Autocompletar Zsh/Bash e ajuda com exemplos | Média | Derivar da CLI; baixo custo e sem processo residente. Melhorar mensagens de erro, saídas text/JSON e seletor estrito. |
| TUI ou painel consultivo opcional | Baixa | Só com ganho observado; consumir API/JSON read-only e delegar writers existentes, sem DB/daemon/segunda fonte. Manter Cockpit restrito. |
| Alertas periódicos de drift/saúde | Baixa | Apenas opt-in, read-only, escopo limitado, sem dados privados, custo de CPU/bateria medido, rate limits; sem autorreconciliação. |
| Perfis multi-máquina | Baixa | Separar base e particularidades após prova real em hardware distinto, sem copiar identificadores privados nem perfis de VPN. |

Para cada proposta: mini-ADR com problema concreto, alternativa sem nova funcionalidade, medição/benefício, riscos, owner, critérios de aceitação, teste e plano de saída. Rejeitar se acrescentar manutenção/performance/segurança desproporcionais. A interface proposta **não** é uma API existente até ser implementada e documentada.

## 5. Instrução de entrega para o Codex que continua a PR

- **Agora:** ler este documento para saber a ordem; **continuar P1** sem abrir tarefas P3 nem tentar limpar a máquina. Só antecipar uma correção P0 com prova clara.
- **Quando P1 estiver fechado no âmbito declarado:** executar P2 seguindo [FINAL-CONFIGURATION-REVIEW](FINAL-CONFIGURATION-REVIEW.md): rever a consistência da **máquina versionada e dos destinos efetivos**, com relatório e alterações seletivas justificadas. Não confundir a organização do checkout com configurações efetivas, nem esta revisão com tuning genérico de desempenho.
- **Depois:** avaliar P3 segundo a experiência pretendida em [DAILY-WORKFLOW](DAILY-WORKFLOW.md) e implementar só as propostas que reduzam a fricção sem bloquear revisão/merge; propostas adiadas ficam documentadas.
- Na descrição da PR indicar o estado de P1/P2/P3, decisões tomadas, testes executados, mudanças aplicadas ou não ao anfitrião e limites de recuperação.
- Não declarar que o PC foi otimizado, que todos os links/regras são corretos ou que o estado antigo é restaurável sem **baseline real + evidências + testes e, quando aplicável, execução autorizada**. Não realizar merge sem pedido do utilizador.
