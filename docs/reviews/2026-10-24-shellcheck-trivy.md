# ShellCheck do projeto e scanners globais manuais — 24-10-2026

Os gates dependiam de ShellCheck encontrado em PATH, mas a documentação atribuía
essa dependência ao RPM. A leitura nativa não encontrou os pacotes ShellCheck ou
trivy; os paths selecionados da conta são ELF regulares e o RPM não devolveu
associação para esses dois ficheiros. Uma associação não confirmada não prova
ausência de gestor ou instalador. [Responsabilidades e recuperação](../../domains/development/NATIVE-TOOLS.md#shellcheck-e-trivy--24-10-2026).

## Alteração concreta

ShellCheck 0.11.0 é agora dependência de desenvolvimento fixada no mesmo
requirements/native-tools.json de Gitleaks/Actionlint. O asset gzip oficial foi
conferido com o tamanho e digest publicados pela API GitHub da release; leu-se
apenas o membro regular shellcheck-v0.11.0/shellcheck, sem extração ou execução.
O hash desse membro coincidiu com o do ELF global selecionado. Isto não autentica
o instalador histórico ou uma assinatura do publisher.

O setup existente aceita member relativo canónico com basename igual ao nome da
ferramenta. Sem esse campo, mantém o membro simples anterior. Recusa paths
absolutos/escapes, outro basename, symlinks e duplicações; continua a verificar
hash do arquivo e executável antes da publicação na cache do projeto. Os arquivos
não são extraídos no filesystem e não se executam instaladores descarregados.

security_gate passa o ShellCheck verificado ao Actionlint e à verificação dos
scripts; uma cache ausente ou alterada falha antes desses consumidores, sem
selecionar a cópia global. Os argumentos e severidade mantêm-se, assim como os
outros scanners, hooks, controlos CI e assinatura. O setup preparou somente a
cache deste clone e --check confirmou os três hashes, sem rede nessa verificação.

As entradas globais shellcheck/trivy têm decisões separadas em capture-policy.json:
preservar manualmente, origem histórica desconhecida aceite, sem reinstalação
pedida ou provider declarado. São quatro preservações com Gitleaks/Actionlint.
Os gestores/versões da cache não passam a ser o estado desejado das cópias globais.
Trivy não foi executado ou acrescentado às dependências do projeto; não se
identificou versão/artefacto, leu configuração ou descarregou bases de scans.
Os projetos conservam regras, credenciais, relatórios, caches e workloads.

O catálogo mantém 2472 recursos/2216 relações, 245 referências/242 fontes e todos
os snapshots anteriores. Há 30 revisões reportadas/29 após excluir Coucou:
dois pacotes, nove unidades e dezoito nomes executáveis. As decisões fecham apenas
preservação administrativa; bytes atuais, consumidores e recuperação nativa
continuam com âmbitos não verificados. Não se criaram requisitos globais, fontes
HOME, grupos system ou ações de aplicação.

## Validação

A árvore 793d3c2b76319c7cdeedb5f7950ea7bbda08bd43 passou:

- 44 testes dirigidos: 37 de segurança e sete de preservação de executáveis.
  Cinco novos cobrem membro com prefixo/hash, escapes/outro programa, duplicações
  e symlink, os dois consumidores do scanner verificado e a separação das
  decisões globais. O teste anterior de reabertura retira apenas a decisão
  original, preservando as novas; nenhum teste ou controlo foi removido.
- Suite nativa: 1718 testes em 164,003 s, sem dispensas. Fedora 44 isolado:
  1718 testes em 121,663 s, com as mesmas 30 dispensas; restauro HOME,
  idempotência, rollback e construção de 34 payloads sem aplicação system.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck pelos gates existentes. O log confirma o path
  da cache do projeto na execução real de ShellCheck.
- Benchmark: restauro mediano 2,3712 s e diff mediano 0,0634 s, dentro do contrato.

As leituras nativas limitaram-se aos dois ficheiros globais selecionados, com
pais/entradas symlink recusados, dono/modo/tamanho limitados e identidade/metadados
estáveis durante a leitura por blocos. Hashes/metadados ficaram em local/;
nenhum programa foi executado para o inventário. Só o programa verificado da
cache foi executado posteriormente pelos gates autorizados.

## Compatibilidade e recuperação

Atualizar setup e lock em conjunto antes de preparar um clone com member
prefixado; o leitor anterior não o extrai quando falta o executável em cache.
O bootstrap revisto continua a ler os locks anteriores sem member. Para recuar,
repor código/lock compatíveis e preparar a cache pelos mecanismos existentes.
Não se aplica essa recuperação à cópia global ou a dados de scans. A recuperação
global continua manual por backup/candidato revisto, com os limites documentados.

Não mudou schema de observações, planos, journals, locks ou caminhos de recuperação.
Depois da árvore testada acrescentaram-se apenas este relatório e a entrada de
validação. Os relatórios shellcheck-* e shellcheck-trivy-* ficam em local/.
P1/P2 e entrega continuam abertos, sem alterações persistentes no Fedora,
commits ou publicação remota. HEAD permanece 9d9808c.
