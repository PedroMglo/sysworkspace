# AI Local e Symbiont: exclusão temporária — 24-10-2026

O utilizador pediu que sysworkspace ignore estes projetos enquanto decide se
serão descontinuados ou reaproveitados. A política conserva instalações,
serviços, código e dados na máquina. Não declara descontinuação ou remoção.
[Contrato atual e referência histórica](../../domains/containers/AI-LOCAL.md).

## Responsabilidade e implementação

scope_exclusions em manifests/catalog.json contém sete IDs exatos: três
componentes externos, @/symbiont e duas unidades user. A projeção mostra razão,
data, procedimento e native_action=none. Não existe seleção por glob, pesquisa
de projeto, novo writer ou propagação para recursos partilhados. O Ollama global
e os seus sources continuam com gestão/revisão independente.

O catálogo conserva observações, providers, relações e classes anteriores.
coverage apresenta exclusões separadas da fila; não atribui origem, integridade,
gestão declarativa ou reconstrução. binary --catalog omite nomes excluídos antes
de recolher provedores; consultas nativas diretas e live recusam esses recursos.
Drift do componente devolve excluded/current=null sem sondas. A seleção HOME
recusa o componente excluído. Listagens gerais de nomes conservam o seu âmbito
metadados; a decisão não apaga história.

A validação rejeita IDs desconhecidos/duplicados, políticas inválidas e qualquer
recurso com writer ou desired declarado. Não permite usar uma exclusão para
esconder drift gerido. Leitores anteriores não interpretam o campo adicional;
atualizar código/política juntos. Retirar a decisão reabre a triagem, sem efeito
nativo. Planos dos gestores, schemas de captura, journals e locks não mudaram.

## Validação e entrega

A árvore 4d420128a9ee29515b03d930e39743dfde2c5c29 passou:

- 101 testes dirigidos; seis novos de fronteira, retirada da decisão, ausência
  de sondas, batch vazio, drift e recusa de ocultar recursos geridos.
- 1800 testes nativos em 215,422 s, sem dispensas; 1800 no Fedora 44 isolado
  em 153,909 s, com as mesmas 30 dispensas e 35 payloads system construídos.
- check.py, Ruff estrito dos oito Python alterados, política/Gitleaks
  índice/histórico/Bandit/Actionlint/Zizmor/ShellCheck pelos gates existentes.
  Benchmark restore mediano 3,2869 s/diff 0,0653 s, dentro do contrato.
- Launcher global em /tmp com SYSWORKSPACE_REPO explícito: inspect e coverage
  mostram a decisão, binary/live recusam o alvo e drift não consulta a máquina.

São 2489 recursos/2252 relações e 252 referências/249 fontes. A fila tem 14
revisões brutas/13 sem Coucou: seis nomes e sete unidades. No conjunto original
de dezasseis, uma revisão ficou concluída (ChatGPT), duas têm exclusão explícita
do utilizador e treze continuam pendentes. As exclusões não são reconstruções
concluídas; a condição para commits/push ainda não está cumprida. P1/P2 continuam
abertos e HEAD permanece 9d9808c, sem merge, commit ou push.

Não houve paragem/desativação de serviços, remoção/alteração de ficheiros nativos,
instalação ou leitura de dados dos projetos para esta exclusão. Só documentação
de evidência foi atualizada depois da árvore testada. Relatórios privados
ai-local-scope-* conservam resultados; não se acrescentou uma operação de remoção.
