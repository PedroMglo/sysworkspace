# ADR 0029 — Organização local e checkout autoritativo

Estado: migração aplicada e verificada; 24-10-2026.

[Resultado real, preservação e recuperação](../reviews/2026-10-24-local-organization.md).

O utilizador confirmou que a entrega inclui a organização física local, além das
fontes no Git. A aceitação anterior cobria a plataforma e a adoção seletiva, mas
deixava uma ambiguidade concreta: a CLI usava a worktree da entrega e
`~/sysworkspace` continuava na branch antiga, com seis alterações preparadas de
outra sessão. Abrir o caminho principal mostrava uma estrutura diferente da usada
pelo gestor. O fecho é reaberto para resolver essa incoerência.

## Decisão

`/home/pmglo/sysworkspace` passa a ser o checkout da branch da entrega e o registo
da CLI aponta para esse caminho. A árvore física por onze domínios fica visível
no local principal, sem merge em main. A worktree técnica conserva um checkpoint
detached; a branch anterior e as seis alterações preparadas passam intactas para
uma worktree de preservação. Não se eliminam worktrees ou históricos alheios.

Para os destinos instalados, o domínio organiza a fonte e o manifesto define o
destino e gestor. Caminhos configuráveis próprios só mudam com benefício e prova
por componente; não se impõe um segundo XDG_CONFIG_HOME a todas as aplicações.
Configuração, dados, estado, cache e credenciais mantêm responsabilidades distintas.

| Classe local | Organização escolhida |
| --- | --- |
| Fontes de gestão | Checkout principal por domains; manifests e gestores mapeiam o deployment. |
| Configuração exigida pelo Fedora/aplicação | /etc, XDG e paths declarados normais, com as cópias instaladas pelos gestores. Sem symlinks privilegiados para um checkout mutável. |
| Comandos públicos da conta | ~/.local/bin é o ponto de entrada normal; não criar vinte wrappers adicionais apenas para uma semelhança visual. |
| Recursos internos próprios | ~/.local/lib/sysworkspace ou diretórios de dados da aplicação quando justificado, com contrato e migração por consumidor. A mudança não é automática pela aparência de um nome. |
| Estado/backup/transações | Manter caminhos históricos e recuperação; não limpar local/, locks ou journals para reduzir duplicação aparente. |
| Projetos, dados e exclusões | Sem captura, mudança ou remoção; mantêm-se as decisões Coucou/Mochi, AI Local/Symbiont, namespaces privados e LinuxToys. |

A [especificação XDG](https://specifications.freedesktop.org/basedir-spec/latest/)
separa configuração, dados, estado e cache. A documentação
[file-hierarchy do systemd](https://www.freedesktop.org/software/systemd/man/250/file-hierarchy.html)
coloca comandos públicos em ~/.local/bin e recursos internos em ~/.local/lib.
A nossa escolha de agrupamento por domínio é uma decisão do projeto, não uma
exigência dessas especificações. Mover todos os caminhos nativos acrescentaria
consumidores/compatibilidade sem um benefício demonstrado.

## Migração do checkout, sem perder trabalho

1. Confirmar HEAD, branch, árvore do índice e os seis paths preparados. Recusar
   mudanças não registadas na proposta, ficheiros não versionados ou edições novas.
   Guardar fingerprints de bytes/modo/inode/mtime/ctime e o patch binário completo
   em local/ com permissões restritas. Verificar segredos antes de guardar.
2. Criar uma worktree detached no HEAD antigo. Aplicar o patch com git apply
   --index e verificar a árvore do índice idêntica e os bytes/modos dos seis
   ficheiros; também o ficheiro novo. Não fazer commit do trabalho alheio.
3. Concluir o commit assinado da proposta na branch da entrega. Libertar essa
   branch na worktree técnica, mantendo o checkpoint detached recuperável.
4. Revalidar a baseline original imediatamente antes de alterar o checkout
   principal. Só após a cópia de preservação estar comprovada, retirar dali as
   seis mudanças já preservadas e mudar para a branch da entrega. Não usar stash,
   checkout forçado, reset destrutivo ou merge em main.
5. Voltar a associar a branch antiga à worktree de preservação, conservando as
   seis mudanças preparadas. Comparar de novo árvore do índice e ficheiros.
6. A partir do checkout principal, plan/apply apenas do alvo HOME
   .config/sysworkspace/repository, pelo gestor existente. Launcher e restantes
   fontes não precisam de ser reinstalados; sem reload de aplicações/serviços.
7. Verificar CLI fora do checkout, paths por domínio, Git limpo na branch da
   entrega, trabalho preservado na branch antiga e journals sem recuperação
   pendente. Registar caminhos e resultados reais antes de declarar concluído.

## Falhas e recuperação

O patch e a worktree de preservação existem antes de retirar qualquer mudança do
checkout principal. Uma interrupção após essa retirada não perde as alterações:
no HEAD antigo e num índice compatível, git apply --index repõe o patch. Não o
aplicar sobre outra árvore ou usar force quando houver trabalho novo.

Para desfazer a adoção, reverter primeiro o registo HOME pelo backup específico,
usando o gestor a partir do checkpoint técnico ainda existente. Depois libertar
a branch antiga na worktree de preservação, regressar a ela no caminho principal
e repor o patch verificado. A branch da entrega pode então voltar à worktree
técnica. Não há rollback de Fedora, autenticação ou rede nesta operação de Git.
Se houver novas edições em qualquer árvore, preservá-las e rever a recuperação.

## Prova

Quatro cenários passaram em repositórios Git descartáveis: migração e rollback com
árvore preparada/bytes preservados, bloqueio perante uma edição posterior e
recuperação após retirar as mudanças do caminho principal; um cenário adicional
confirma a preservação/recuperação de um ficheiro novo preparado. O fixture também
inclui um path com espaços. Só esses fixtures isolam a configuração Git global;
hooks e assinatura do repositório real não são desativados. O scan das seis
mudanças reais preparadas passou, com conteúdo redigido na saída do scanner.

A prova não implica apagar cópias locais ou configurações sem owner conhecido.
Qualquer limpeza ou migração adicional exige os mesmos consumidores, preflight,
backup, validação e recuperação previstos na adenda original.
