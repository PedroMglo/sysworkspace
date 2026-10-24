# Lançadores globais e candidato Claude — 24-10-2026

Três links da conta têm agora decisão administrativa explícita e procedimento
comum: Claude, Codex e HF. A extensão opt-in do contrato de preservação existente
revê apenas symlink em account-local-bin, com destino não inspecionado e provider
não confirmado. Os nove casos regulares mantêm as regras anteriores. Não se
acrescentou um instalador, scanner, writer de prefixos ou instalação desejada.

## Evidência e arquitetura

A leitura selecionada confirmou UID/tipo e estabilidade dos três links, sem
percorrer os destinos Codex/HF. O source público do instalador HF é coerente com
o layout observado; não foi executado, nem aberto o seu venv. A documentação
oficial OpenAI confirma um método standalone, mas não prova quem criou este link.
Versões, bytes e destinos finais desses dois lançadores continuam não verificados.
O npm Codex e o Python user huggingface_hub já declarados conservam outros
destinos/gestores; a escolha PATH não foi inferida ou alterada.

O link Claude selecionava 2.1.293. O ELF regular da conta coincidiu em tamanho e
SHA256 com o manifesto público linux-x64. A assinatura desse manifesto passou
em GnuPG num diretório temporário separado, após conferir o fingerprint primário
publicado. O diretório foi removido; keyring pessoal, YubiKey e perfis não foram
usados ou alterados. Um HEAD público confirmou o tamanho do artefacto, sem
download completo. Esta evidência identifica bytes, sem provar instalador
histórico, comportamento ou recuperação da instalação.

A [receita de ficheiro](../../domains/development/recipes/claude-native.json) usa
o leitor opaco já existente. prepare real confirmou o ficheiro nativo fornecido,
sem o executar/instalar; signature_verified continua false porque a verificação
GnuPG é separada. A vista native-clis e o [guia por domínio](../../domains/development/NATIVE-CLIS.md)
explicam configuração, atualização, recuperação e limites privados. Os instaladores
mantêm os seus prefixos/seleções; sysworkspace não sobrepõe outro gestor HOME.

Retirar as decisões reabre exatamente três revisões, apesar do candidato Claude.
Faltas de metadados, novos tipos/locais, aliases ou writers declarados mantêm o
âmbito pendente. Não se segue um link para recuperar/copiar o seu destino.
A comparação executada do leitor c50b4c1 confirma resultados idênticos para as
políticas regulares anteriores e recusa do novo campo de symlink. Código e novas
decisões devem atualizar/reverter juntos; journals/locks e destinos não mudam.

## Validação

A árvore 4f61d9f23cb7096163511bee9bd99a14ddf58d59 passou:

- 48 testes dirigidos, incluindo oito novos: âmbito de links, privacidade sem
  leituras nativas, recusa de outros estados/locais, writers únicos, recuperação
  da revisão por retirada/falta de metadados, seletores antigos e ausência de
  novos targets/pacotes. O contador manual passa a doze por três decisões novas;
  os controlos negativos dos nove ficheiros regulares permanecem.
- Suite nativa: 1757 testes em 179,807 s, sem dispensas. Fedora 44 isolado:
  1757 em 137,574 s, com 30 dispensas, HOME/restauro/idempotência/rollback,
  checkout arbitrário/launcher e 34 payloads sem aplicação system.
- check.py, Ruff dos três Python alterados, política, Gitleaks índice/histórico,
  Bandit, Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,4041 s/diff 0,0642 s, dentro do contrato atual.

prepare/inspect/paths/dependencies passaram pelo launcher global em /tmp com
SYSWORKSPACE_REPO explícito. A primeira recolha do harness encontrou comando
impresso antes do JSON, com backend exit=0; ajustou-se só a leitura do relatório
e repetiu-se a conferência de bytes para conservar a evidência. Não foi falha de
instalação ou alteração nativa. files/system/packages/tooling e todas as observações
publicadas mantêm os hashes/datas anteriores.

São 2481 recursos/2234 relações e 248 referências/245 fontes em onze domínios.
As 19 revisões reportadas deixam 18 em âmbito: nove nomes, sete unidades e dois
pacotes; Coucou excluído. Essa fila não certifica a reconstrução integral.
Só este relatório/VALIDATION foram acrescentados depois da árvore testada.
Relatórios native-cli-launcher-*, claude-public-*, claude-native-* e hf-public-*
ficam em local/. Sem mudanças no anfitrião, commits ou publicação; HEAD permanece
9d9808c. P1, P2, intenção PAM e entrega assinada continuam abertos.
