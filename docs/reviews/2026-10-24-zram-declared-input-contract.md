# Zram: input declarado e saída dinâmica — 24-10-2026

Consultar dev-zram0.swap passa a localizar o input Git já gerido pelo grupo zram.
A associação tem um contrato próprio, sem substituir SourcePath ou transformar
a saída volátil em desired. [Operação e limites](../../domains/hardware/ZRAM.md#contrato-declarado-versus-sourcepath-nativo).

## Responsabilidades e implementação

O tipo zram em generated_inputs de capture-policy.json declara preservação dos
restantes inputs sob RPM/administração nativa. O source é derivado do recurso
system existente; a referência aos paths externos deriva do componente. Não há
outro inventário de valores ou novo writer. O plano/preflight continua a validar
os bytes; a consulta reconhece apenas o contrato de validação declarado.

A projeção exige o output exato, metadata completa/fresca no snapshot, generator
publicado com o RPM esperado, fonte gerida com contrato fechado e grupo opt-in/
deferred. Fonte ausente, outro escritor lexical ou intenção de ativação da saída
impedem o fecho. Runtime, precedência, aliases físicos, ambiente/test-root,
execução histórica e conteúdo atual dos outros inputs continuam não verificados.
Não se leu ambiente ou credenciais nem se executou o generator na estação.

inspect mostra declared_generator_input_review, separando o gestor system do
input e os restantes inputs externos preservados. A relação
uses-declared-generator-input é confirmada no âmbito do contrato declarado,
com effective=false e native_sourcepath=not-reported. published_generation.input
continua not-reported, sem generated-from inventado. O review genérico de
fragmento/ativação conserva as suas limitações, independentemente desta decisão.

paths mostra a fonte e declared_generator_inputs com deployment=false. A relação
não expande membros de aplicação ou de drift da saída. O componente zram conserva
a comparação do input; nenhuma página de memória ou estado dinâmico passa a drift
permanente. Reprojeção conserva a ordem das relações não alteradas e remove apenas
a relação própria quando o contrato deixa de ser elegível.

## Validação e compatibilidade

A árvore afc234df2662c821919f40dce8b6b8cd3006c061 passou:

- 94 testes dirigidos, incluindo sete novos de SourcePath desconhecido, ausência
  de sondas, retirada da decisão, metadata incompleta, contratos/escritores
  concorrentes, seleção sem deployment e reprojeção sem dados/relações obsoletos.
- 1807 testes nativos em 220,627 s, sem dispensas; 1807 no Fedora 44 isolado
  em 161,229 s, com as mesmas 30 dispensas e 35 payloads system construídos.
- check.py, Ruff estrito dos seis Python alterados, política/Gitleaks
  índice/histórico/Bandit/Actionlint/Zizmor/ShellCheck pelos gates existentes.
  Benchmark restore mediano 3,0875 s/diff 0,0658 s, dentro do contrato.
- CLI global em /tmp: inspect/paths/dependencies mostram o contrato sem preencher
  SourcePath; drift do componente/grupo comparou o ficheiro nativo como ok.
  Nenhum reload, serviço, swapoff, reboot ou escrita de configuração foi solicitado.
- O helper anterior dcde2ea mantém as duas políticas anteriores iguais e recusa
  o tipo novo antes da captura nativa. Código/dados devem atualizar/reverter juntos;
  remover a decisão reabre só esta revisão. Observações, payloads, helpers
  privilegiados, journals, locks e backups legados não mudaram.

Os primeiros ensaios completos falharam num teste vendor que retirava todas as
políticas generated_inputs, apagando também a nova relação Zram. O fixture passou
a retirar só system-autostart; mantém igualdade do grafo e exige reabrir exatamente
as suas unidades. Os dois resultados falhados ficaram privados; nenhum teste ou
controlo foi desativado. A suite completa foi repetida com sucesso após a correção.
A idempotência da reprojeção apanhou também a deslocação da relação própria;
a implementação agora preserva a posição existente e evita duplicados.

São 2492 recursos/2258 relações e 253 referências/250 fontes. Há uma revisão de
contrato declarado e a contagem de SourcePath não reportado permanece intacta.
Restam onze revisões brutas/dez sem Coucou: quatro nomes e seis unidades. Do
conjunto original, quatro decisões estão concluídas nos seus âmbitos, duas têm
exclusão atual do utilizador e dez continuam pendentes. P1/P2 e condição Git
permanecem abertos; esta decisão não prova reconstrução integral da máquina.

Só relatório e documentação de evidência foram atualizados após a árvore testada.
Resultados zram-input-contract-* ficam privados em local/. Não houve mudança
ativa de memória/autenticação/rede, commit, push ou merge. AI Local/Symbiont
continuam ignorados e LinuxToys instalado. A prova VM anterior de cinco boots
mantém o seu âmbito; não se repetiu sem alterações ao backend/payload privilegiado.
