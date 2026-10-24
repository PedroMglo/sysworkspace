# Gitleaks e Actionlint globais: preservação manual — 24-10-2026

As duas entradas globais têm agora uma decisão explícita em
manifests/capture-policy.json, executables. A CLI mostra
manual_entry_preservation_review separada de providers e writers declarados.
A autoridade administrativa é manual-native, com preserve-observed, origem
histórica desconhecida aceite e reconstrução global não pedida. O
[procedimento do domínio](../../domains/development/NATIVE-TOOLS.md) explica
finalidade, fontes, consulta, alteração, validação e limites de recuperação.

## Evidência e fronteira

A leitura nativa selecionou apenas HOME/.local/bin/gitleaks e actionlint, sem
executar os programas. Recusou pais/entradas symlink, ficheiros não regulares,
escrita por grupo/outros e tamanho acima de 30 MB. Conferiu identidade, atributos,
tamanho e estabilidade antes/depois de calcular os hashes dos dois ELF. Ambos
coincidiram com binary_sha256 em requirements/native-tools.json, inalterado
face a HEAD 9d9808c: referências 8.30.1 e 1.7.12, respetivamente.

Isso prova igualdade com aquelas referências nessa leitura, sem identificar
instalador, autenticar a origem histórica, verificar consumidores ou executar
scans. Não houve downloads, cópia de binários para Git, leitura de configuração
privada ou atualização de snapshots. Os hashes/URLs/versões dos candidatos
continuam no lock existente, sem outra receita autoritativa.

A cache .cache/security-bin e o ambiente de validadores são dependências deste
projeto. security_setup.py e os gates continuam a usar essas cópias verificadas;
não se instala a cache globalmente nem se usa PATH como fallback para esses dois
scanners. As cópias globais podem ter outros consumidores desconhecidos, pelo
que ficam preservadas. Projetos externos conservam dependências e configuração.

## Seleção e limites

A política usa nomes e localizações exatos, metadados públicos de revisão e um
procedimento existente no domínio. Só cobre entradas regulares executáveis,
sem provider, ambiguidade ou writer declarado concorrente. A projeção conserva
outros locais por rever, recusa aliases/links como prova de um regular próprio e
retira a revisão derivada se a evidência desaparecer. Não há probes na consulta.

O recurso-nome mantém OBSERVED, manager=none, declarative=false, sem desired
ou relação provided-by nova. A decisão não verifica bytes atuais e a recuperação
nativa permanece não provada. Retirá-la reabre apenas estes dois casos, mantendo
todos os nós, relações, declarações e observações. Restam 34 revisões reportadas/33
após excluir Coucou: dois pacotes, onze unidades e vinte nomes executáveis.

O catálogo conserva 2471 recursos/2209 relações, 156 nomes com providers revistos
e 28 associações completas de writers. As duas preservações manuais têm contador
próprio; não se somam a cobertura física da máquina. O critério integral P1/P2
continua aberto, incluindo políticas efetivas, recuperação e os casos restantes.

## Validação e compatibilidade

A árvore 91b9e8312697410cd72397b7c65b9016b52e6735 passou:

- 21 testes de executáveis, incluindo seis novos de preservação, mais treze de
  captura de origens e 23 de catálogo. Cobrem decisão removida, ausência de dados,
  outros locais/tipos, ambiguidade, escritores concorrentes, aliases, validação
  partilhada e ausência de provider/requisito/plano novo.
- Suite nativa: 1694 testes em 159,547 s, sem dispensas. Fedora 44 isolado:
  1694 testes em 116,280 s, com as mesmas 30 dispensas desse ambiente; restauro
  HOME, idempotência, rollback e 34 payloads construídos sem aplicação system.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,3488 s e diff mediano 0,0635 s, dentro do contrato.
- CLI global de /tmp com SYSWORKSPACE_REPO explícito: decisão consultável no
  executável esperado, sem desired ou provider declarado por essa decisão.

executables é opcional; sem política ou com leitor anterior a revisão mantém-se
aberta. Os campos de consulta são aditivos e o schema das observações não mudou.
Não mudaram planos, journals, locks ou caminhos legados de recuperação. Reverter
código/decisão/documentação não tem uma operação nativa a desfazer. Nenhum controlo
CI, hook ou requisito de assinatura foi retirado ou flexibilizado.

Depois da árvore testada acrescentaram-se apenas este relatório e a entrada de
validação. Evidência privada em local/manual-executable-preservation-* e
local/global-scanner-reference-hashes.json. HEAD continua 9d9808c;
commits/publicação estão suspensos e não houve alterações nativas de configuração.
