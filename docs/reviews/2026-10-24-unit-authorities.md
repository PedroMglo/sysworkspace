# Autoridades declaradas de unidades — 24-10-2026

Etapa P1 de [DELIVERY](../DELIVERY.md). A [consulta por unidade](../../domains/services/README.md#revisão-das-autoridades-declaradas)
deriva agora declaration_review depois dos contratos de ficheiros, projetos e
aplicações. Não há outra lista de unidades, writer, lógica de apply ou ativação.

## Resultado e limites

Dez casos antes pendentes têm ambas as autoridades declaradas: sete fragmentos
próprios/máscaras com ativação, dois contratos externos por função e uma política
de aplicação. Fonte e ativação continuam em files/system, nas referências externas
fixadas ou na preferência da aplicação. O routing já fora da fila completa o
total de 11 revisões declarativas deste tipo.

Isso fecha a triagem das autoridades nesse âmbito, sem atribuir o instalador,
verificar os bytes ou tornar as unidades agregadoras/workloads declarativos.
manager/classificação, seleção de membros e desired conservam-se. Runtime,
outros drop-ins/chamadores e estado das aplicações ficam não verificados.
Drop-in isolado, source ambígua, papel inferido, output gerado ou falta de política
de ativação não recebem revisão completa. Pedidos evidenciados não viram enablement.

Restam **59 registos reportados**, incluindo Coucou excluído: **58 para triagem**,
quatro pacotes, 30 unidades e 24 nomes executáveis. As 62 decisões de preservação
RPM e 28 associações de ficheiros executáveis da etapa anterior mantêm o seu âmbito.
O catálogo conserva 2467 recursos/2204 relações, sem novos requisitos ou arestas.

## Validação

A árvore **c3c8cad7f9e95413c8bb13c0dcbe1936e2dd91ec** passou 1646 testes nativos
em 149,429 s, sem skips, e 1646 no Fedora isolado em 105,536 s, com os 30 skips
previstos. Passaram check.py, Ruff, Gitleaks índice/histórico, Bandit, Actionlint,
Zizmor e ShellCheck. Benchmark de três amostras: restauro 2,3708 s; diff 0,0631 s,
dentro dos limites existentes. A verificação limitada dos 1105 paths Markdown
inline não encontrou destinos em falta; não valida anchors/links externos.

Uma primeira execução em ambos os ambientes encontrou a asserção antiga de
instalador histórico pendente para os dois contratos externos completos. A asserção
foi atualizada para exigir histórico desconhecido, conteúdo não verificado,
effective=false e ausência de adoção dos workloads. As duas suites foram repetidas
integralmente; não foram removidos testes, skips ou controlos. As provas anteriores
de recuperação continuam com os seus próprios âmbitos; não houve mudança de gestor
privilegiado, payload, journal ou lock nesta etapa de consulta.

A leitura nativa selecionada encontrou oito unidades loaded e duas masked.
Os oito casos carregados não reportam referências declaradas em falta no índice;
isso não verifica ficheiros externos ou os seus bytes. As máscaras mantêm
declared_not_reported=null. As referências adicionais vendor/account-or-external
continuam uninspected. Só foram consultados metadados systemd, sem conteúdo de
unidades, ambiente, programas, reload ou alterações na estação.

O launcher global, invocado em /tmp com SYSWORKSPACE_REPO a selecionar esta worktree,
mostrou a nova revisão e preservou os campos não verificados. A configuração
persistente do launcher não foi alterada. Relatórios privados unit-declarations-*
em local/; unit-declarations-live-selected.json guarda a leitura adicional.
Depois da árvore testada só se acrescentou documentação. P1/P2, política PAM e
entrega continuam abertos. Commits e publicação permanecem suspensos em HEAD
9d9808c; não houve operações de escrita nos serviços ou workloads.
