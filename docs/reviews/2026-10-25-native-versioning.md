# Continuação UX — versionamento HOME

O percurso HOME já inclui edição/captura, plano, aplicação seletiva, recuperação
e versionamento focado. A execução usa Git/pre-commit/GPG nativos, com controlo
do conteúdo efetivo no hook. [ADR 0031](../adr/0031-focused-native-versioning.md).

Resultados executados:

- Suite nativa: **1908 testes em 264,310 s**, com 13 dispensas da UI opcional.
- Suite dedicada: **73 testes em 99,795 s**, sem dispensas, incluindo interação
  e assinaturas reais em repositórios/chaves descartáveis.
- O ajuste final de mensagens públicas passou em três testes focados: nenhum
  output de autenticação/fonte é devolvido como explicação de erro.
- Ruff, verificações estruturais, Bandit e actionlint passaram. A política e o
  scanner fixado passaram em **880 ficheiros públicos tracked/propostos**.
- Preservação novamente confirmada: seis ficheiros/staging de outra sessão,
  overlay staged da migração, HEAD de trabalho e registo canónico da CLI.

Os ensaios cobrem sucesso assinado, falha de assinatura depois de aplicação HOME,
edição após o último preflight, falta de hook, diferenças staged concorrentes,
substituição staged explicitamente revista e prova histórica após o commit.
O snapshot da fixture exclui ficheiros pessoais untracked. A chave descartável
fica num GNUPGHOME próprio, fora do snapshot Git, e não envolve a YubiKey real.

A atualização de uma preferência também atualiza, quando necessária e após
confirmação dos dois patches, a prova de conteúdo existente. Os contratos/hashes
históricos anteriores permanecem. O teste de migração original passa depois da
alteração versionada; nenhuma baseline foi simplesmente recalculada para esconder
um desvio. Propostas alheias no mesmo ficheiro de prova exigem conciliação.

A amostra de preparação passou de 3,46 s para 0,67 s; a preparação explícita do
registo passou de 6,83 s para 1,27 s. O scanner corre uma vez para fragmentos
separados, em ficheiros privados temporários com nomes neutros. O teste confirma
a deteção de um segredo sintético no segundo fragmento e a política por nome
original. Não houve tuning do Fedora nem remoção de verificações.

**Publicação pendente:** não foram criados commits novos no repositório real,
nem push ou merge. Os controlos precisam de estar na versão aprovada antes de
a nova UI poder efetuar commits nesse checkout; os ensaios positivos usam versões
descartáveis com esse contrato instalado. O launcher global continua canónico.

Faltam o percurso de aplicações globais, análise guiada/triagem por domínios e a
validação/adoção final da experiência. Estes resultados não concluem a missão
completa nem demonstram autenticação física com a YubiKey nesta entrega.
