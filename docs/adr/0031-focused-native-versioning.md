# ADR 0031 — Guardar exatamente a revisão confirmada

Estado: implementado/testado na continuação UX; publicação/commits reais suspensos.

## Decisão

O fluxo HOME termina em “Guardar e assinar”, depois de mostrar referência Git,
fonte proposta e proposta staged. A execução usa `git commit --gpg-sign --only`
para os caminhos explícitos, com os hooks nativos. Não usa add global, bypass de
hooks, alteração da chave ou push. Uma proposta staged diferente na mesma fonte
precisa de confirmação específica; o resto do índice fica preservado.

Uma comparação anterior não basta: a fonte pode mudar antes de o Git construir
o commit. O gate existente passou a verificar um plano privado apenas quando
`SYSWORKSPACE_FOCUSED_COMMIT_PLAN` é fornecido pelo novo fluxo. Confere HEAD,
caminhos, modos e SHA-256 no índice temporário que o Git transmite ao hook.
Preserva `GIT_INDEX_FILE`; não consulta por engano o índice normal. A confirmação
do gate, os bytes efetivamente versionados, o parent, o âmbito, a assinatura e
o índice alheio são verificados antes de anunciar sucesso.

Os commits normais mantêm os controlos anteriores. O runner/configuração do
pre-commit não foram substituídos. A interface exige que guard/gate/configuração
já estejam publicados e correspondam ao checkout: o pre-commit pode guardar
temporariamente alterações unstaged e executar a versão anterior. Instalações
sem esse contrato, assinatura ativa ou hook nativo são recusadas com explicação.
Hooks adicionais de mensagem/uma operação Git interrompida exigem revisão própria,
sem desativar esses mecanismos. A suspensão de commits reais não é contornada.

## Provas históricas e metadados pertinentes

Os testes existentes fixam conteúdo aprovado durante as migrações. Guardar uma
preferência legítima sem atualizar a sua prova criava um commit que falharia CI.
`source_reviews` propõe o patch correspondente no ficheiro de prova **existente**,
sem criar uma segunda configuração desejada ou tornar o teste dinâmico.

A atualização preserva contratos e hashes `before`, altera apenas os hashes
`after` pertinentes e o motivo revisto. Perfis original/portable ficam separados.
O patch é mostrado junto da fonte e preparado apenas quando o utilizador confirma
guardar, ou escolhe a preparação explícita. Outra proposta local/staged nesse
ficheiro é preservada e exige conciliação; migrações especiais não são normalizadas
automaticamente. O teste histórico continua a detetar edições sem prova e passa
depois de uma revisão suportada. A chave e o histórico anteriores mantêm-se.

## Falhas e limites

Falha de assinatura mantém fonte/metadados como propostas, sem anunciar rollback
do Fedora. Depois de uma aplicação HOME conhecida, o resultado explicita “máquina
alterada; registo Git pendente” e conserva o backup selecionado. Se HEAD mudou mas
o resultado não pode ser provado, preservar a versão e pedir revisão; não repetir
ou reescrever história automaticamente. Saída nativa não é exportada: os motivos
públicos são mensagens fixas, sem snippets, identidades ou dados de autenticação.

Scanner arranca uma vez para projeções explícitas, separadas em ficheiros privados
temporários com nomes neutros; mantém limites/políticas e nenhuma exceção de path
novo. Não junta fragmentos que possam mudar o significado das regras. Os dados
privados que os formatos HOME excluem não entram nas projeções.

## Evidência

Os testes usam Git/pre-commit/GPG reais em repositórios descartáveis e um
GNUPGHOME próprio. Cobrem assinatura, falha do signer, alteração depois do último
preflight, índice/worktree alheios, substituição staged autorizada e prova de
migração após o commit. Os snapshots da fixture incluem só fontes públicas
declaradas, verificadas antes de criar objetos Git; ficheiros pessoais untracked
não entram. Pilot testa o percurso aplicado → assinatura falhada → recuperação,
sem autenticação real ou commits no checkout de trabalho. Não prova presença
física da YubiKey nesta entrega, nem conclui a missão completa de UX.
