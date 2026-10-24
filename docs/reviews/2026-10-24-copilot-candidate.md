# Copilot: candidato histórico e identidade atual desconhecida — 24-10-2026

A entrada global Copilot tem agora preservação manual explícita e um procedimento
próprio, separado das instruções HOME e da integração Coucou. A receita acrescenta
prepare copilot-cli pelo leitor de ficheiro opaco existente. Não mudou código de
produção, limites de arquivos, prefixos, autenticação ou instalação desejada.

## Evidência e limites

O ELF selecionado tem 185994048 bytes e hash estável, sem executar o cliente na
sessão nativa. O asset standalone público 1.0.98 foi descarregado e conferido com
o tamanho/hash da API GitHub. O seu membro tem 186059584 bytes: não corresponde
ao ficheiro atual. Não se concluiu defeito, origem ou versão por essa diferença.
A versão 1.0.98 dos registos anteriores passa a ser explicitamente histórica.

O segundo asset oficial dessa release foi também descarregado/conferido. Dois
diagnósticos de arquivo limitados a 64 entradas não completaram essa listagem;
o tar nativo no sandbox existente terminou depois 234 cabeçalhos em 25556 bytes,
sem um ficheiro com o tamanho selecionado. Estes resultados não identificam a
versão nativa ou provam ausência de distribuição equivalente.

Uma cópia do ELF foi consultada só com --version em Fedora isolado. O primeiro
diagnóstico terminou com exit=1; o segundo criou explicitamente o HOME fixture
e voltou a terminar com exit=1, sem versão confirmada. Ambos mantiveram rede
desligada, root read-only, UID1000, um CPU/512 MiB/64 PIDs e nenhum HOME/credencial
da conta. Os contentores foram removidos; outputs brutos não foram retidos.
Só ficaram contagens e a classificação de erro, insuficiente para atribuir causa.
Não se interpretou esse ambiente como prova de falha na estação, nem se alterou
o coletor binary para executar programas.

A [receita](../../domains/development/recipes/copilot-cli-release.json) confirma só
o arquivo completo fornecido por tamanho/hash. A preparação real passou com o
cache público verificado, sem parsing/extração/execução. signature_verified,
executable_validated, installed e historical_origin_proven continuam false.
Não se alargou o limite de 128 MiB de membros para este programa maior.
O candidato não é uma versão desejada ou uma reconstrução comprovada do cliente.

O [guia](../../domains/development/COPILOT.md) atribui procedimentos separados ao
programa manual, instruções HOME e conta privada. A nova vista refere binary e
recipe, sem incluir a aplicação como membro: o alvo HOME anterior permanece no
seu seletor e não é acrescentado ao plano do programa. O nome copilot continua
a resolver o executável. Retirar a política reabre a revisão, sem remover dados.

## Validação

A árvore 6884e1680994f199e93baf1c41bebe5b5170fcbc passou:

- 40 testes existentes dirigidos: 31 de artefactos e nove de preservação. Não se
  criaram testes que repetissem dados novos. O contador manual passa a treze pela
  decisão nova; o exemplo negativo passa a Agy, ainda sem essa decisão, conservando
  os controlos de entradas não selecionadas. Nenhum teste foi removido/dispensado.
- Suite nativa: 1757 testes em 180,157 s, sem dispensas. Fedora 44 isolado:
  1757 em 137,066 s, com 30 dispensas; HOME/restauro/idempotência/rollback,
  launcher/checkout arbitrário e 34 payloads, sem aplicação system.
- check.py, Ruff dos dois testes Python alterados, política, Gitleaks
  índice/histórico, Bandit, Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,3702 s/diff 0,0637 s, dentro do contrato atual.

A compatibilidade verificou seletor legado, alvo HOME/pacotes anteriores, recusa
de plano HOME para a nova vista e proprietário único da receita. As quatro
consultas passaram pelo launcher global em /tmp com SYSWORKSPACE_REPO explícito.
files/system/packages/tooling e observações publicadas mantêm hashes/datas.
O leitor de ficheiro e o contrato de preservação regular já suportavam os dados;
recuperação, journals, locks e caminhos legados mantêm-se.

São 2483 recursos/2237 relações e 249 referências/246 fontes em onze domínios.
A fila tem 18 revisões reportadas/17 em âmbito: oito nomes, sete unidades e dois
pacotes; Coucou excluído. Não é uma prova de reconstrução integral. Só este
relatório/VALIDATION foram acrescentados depois da árvore testada. Relatórios
copilot-* ficam em local/. Sem alterações nativas, commits ou publicação; HEAD
permanece 9d9808c e P1/P2 continuam abertos.
