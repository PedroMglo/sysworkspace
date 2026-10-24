# Python standalone: relatórios uv explícitos — 24-10-2026

binary --uv-python-report importa um JSON indicado pelo operador e cruza-o com
metadados dos links globais. Reutiliza o gestor maduro como fonte de informação,
sem implementar outro instalador ou executar uv/Python na descoberta normal.
O [guia do domínio](../../domains/development/PYTHON-RUNTIMES.md) descreve consulta,
publicação, limites e recuperação. As responsabilidades de uv tool, Python user
e ambientes de projetos continuam separadas.

## Decisão e validação do âmbito

O código upstream 0.12.24 confirmou que Python list consulta intérpretes e alarga
a pesquisa antes de filtrar OnlyManaged. Por isso não se introduziu esse backend
no inventário automático. O adaptador lê um único relatório limitado e sanitiza
campos públicos; autenticidade e data de produção do relatório não são certificadas.
Uma falha de importação ocorre antes das sondas/publicação, com erro sem dados crus.

A associação exige identidade/versão/arquitetura/path concordantes e metadados
regulares/executáveis no prefixo uv convencional. Os primeiros ensaios reais
devolveram aliases de diretório da versão minor. O contrato passou a admitir só
um alias desse tipo, cujo target tem de ser a versão completa exata reportada.
O coletor não faz stat através do alias: inspeciona o prefixo versionado, verifica
ownership/modos/tipos e mudanças durante a leitura. Links privados, versões
discordantes, indirection adicional e nomes diferentes não ganham provider.

Para produzir a evidência nativa desta etapa usou-se a sandbox Bubblewrap existente,
com /usr e a árvore de software uv em leitura, sem HOME/configurações/projetos,
rede ou sockets do anfitrião e com pesquisa PATH indisponível. O uv pôde consultar
os intérpretes montados dentro da sandbox. Isto não prova ausência geral de efeitos
de um uv list sem isolamento, integridade do software ou todos os runtimes do host.
O produtor não passou a ser parte do coletor automático.

## Resultado observado e fonte desejada

As entradas python3.11 e python3.13 foram cruzadas com CPython 3.11.15 e 3.13.14.
A consulta RPM já existente encontrou também python3.13 nas entradas system
bin/sbin, com o alias de diretório deduplicado no grafo. Só os dois registos de
executáveis e as suas datas mudaram; todos os restantes nomes/datas foram
comparados com o preimage privado e ficaram iguais. Todos os IDs e valores
declarativos foram comparados antes/depois e permaneceram iguais.

O catálogo acrescenta dois python-runtime OBSERVED/external e um provider RPM
observado: 2471 recursos/2209 relações. As relações novas continuam effective=false;
não são requisitos, histórico de instalação ou prova de bytes. A captura data o
cruzamento local, não a produção do relatório. O drift selecionado do runtime é
excluded por não existir instalação desejada. Nenhum runtime, pacote, link ou
ambiente de projeto foi instalado, removido ou alterado.

Há 38 revisões reportadas/37 após a exclusão Coucou: quatro pacotes, onze unidades
e 22 nomes executáveis. Fechar estas duas associações não conclui as restantes
políticas, a reconstrução integral ou a missão. Ficam inalterados os âmbitos das
62 decisões de pacotes, 28 writers de executáveis, onze autoridades de unidades
e 19 preservações de inputs gerados.

## Testes e recuperação

A árvore d573ed6e6a0eb78fffe48b90f8ceac435117720d passou:

- 48 testes dirigidos, incluindo dez novos: ausência de execução/leitura de
  programas, privacidade, inputs inválidos/limitados/links/FIFO, versões e nomes
  discordantes, aliases privados ou mutáveis, publicação e drift sem adoção.
- Suite nativa: 1671 testes em 154,987 s, sem dispensas; Fedora isolado:
  1671 testes em 110,789 s, com as mesmas 30 dispensas desse ambiente.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck, pelos validadores existentes.
- Benchmark: restauro mediano 2,4760 s e diff mediano 0,0629 s, dentro do contrato.
- 1140 caminhos locais em links Markdown antes deste relatório, sem faltas;
  não é validação de anchors/URLs externas. A CLI global foi verificada de /tmp
  com SYSWORKSPACE_REPO explícito para esta worktree, incluindo drift excluded.

O primeiro teste dirigido detetou uma incompatibilidade de callbacks no batch:
o argumento opcional vazio estava a ser passado ao coletor antigo. Corrigiu-se
a delegação para conservar a chamada anterior sem relatório; o teste foi mantido.
Não houve falhas nas duas suites completas desta árvore.

Os relatórios uv-python-* e o preimage completo das observações ficam privados
em local/. Reverter código e observações uv-python em conjunto permite regressar
ao leitor anterior; não há mudança de schema exterior, journals, locks ou dados
de recuperação. Reverter observações não reinstala software nem recupera venvs.
Depois da árvore testada acrescentaram-se apenas este relatório e a entrada de
validação. P1/P2, decisão PAM, LinuxToys adiado e entrega Git continuam abertos.
HEAD permanece 9d9808c e commits/publicação continuam suspensos.
