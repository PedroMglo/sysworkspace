# Segurança

Este repositório contém configuração pessoal e ferramentas com capacidade de
alterar HOME e `/etc`. Rever os planos antes de aplicar alterações. Os backups,
locks, validação de caminhos e rollback fazem parte do modelo de restauro.

Para reportar uma vulnerabilidade, usar o reporte privado de vulnerabilidades
do GitHub, se disponível, ou contactar o proprietário do repositório em privado.
Nunca publicar tokens, cofres ou configurações autenticadas num issue ou PR.
Se houver exposição, revogar/rodar a credencial afetada; apagar o ficheiro do
último commit não elimina o segredo do histórico.

A manutenção acompanha o branch `main`. As alterações são propostas por PR e
verificadas em CI. Os hooks locais são instalados por clone; não substituem a CI
nem a revisão. Um resultado sem findings não garante ausência de vulnerabilidades.

Ver [instalação dos hooks, verificações e atualização](docs/SECURITY.md).
