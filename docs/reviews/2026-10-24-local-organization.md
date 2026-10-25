# Organização local aplicada — 24-10-2026

O caminho principal `/home/pmglo/sysworkspace` contém agora a estrutura por onze
domínios e a branch platform/sysctl-recovery da entrega. A CLI global usa esse
checkout, incluindo quando é chamada de /tmp. A ambiguidade entre o repositório
aberto pelo utilizador e a worktree usada pela gestão foi eliminada. Não houve
merge em main. [Decisão e procedimento](../adr/0029-canonical-local-organization.md).

## Antes e depois

| Recurso | Antes | Depois |
| --- | --- | --- |
| Checkout principal | revisao/desktop-recursos, HEAD d5e1da6, layout anterior e seis mudanças preparadas | platform/sysctl-recovery, fontes em domains; a migração partiu da proposta assinada 4741247 |
| Registo da CLI | local/worktrees/fedora-management | /home/pmglo/sysworkspace, aplicado pelo gestor HOME |
| Trabalho de outra sessão | Seis mudanças no checkout principal | Mesma branch/HEAD/árvore preparada, bytes e modos em local/worktrees/preserved-desktop-recursos-20261024 |
| Worktree técnica | Branch da entrega ativa | Checkpoint detached 4741247; preserva os registos privados e permite recuperação |
| Layout antigo remanescente | Nove caches .pyc em home, system/root e packages | Movidos sem leitura de conteúdo ou apagamento para local/legacy-layout-20261024; inodes/modos/owners/tamanhos/mtime preservados |
| Exemplo gerado por atalhos | Indicava home/.local/bin/atalhos, inexistente no novo layout | Indica o script e a configuração domains/desktop; execução do comando documentado comprovada em teste |

Não existem agora home/, system/, packages/ ou profiles/ na raiz física principal.
Não eram configurações ativas do Linux: depois do checkout continham apenas caches
de código antigo. O inventário limitado recusou symlinks, nested Git e qualquer
ficheiro que não fosse .pyc antes de mover. Nenhum workload, ficheiro pessoal,
credencial ou recurso de outro projeto foi inspecionado ou movido.

As fontes ficam próximas por domínio. Os destinos instalados continuam em /etc,
XDG, ~/.local/bin e restantes caminhos contratados; consultar paths para o mapa
real. Alterações no checkout, no índice e na máquina continuam estados distintos.
Não se instalou uma segunda cópia do motor nem se criaram symlinks privilegiados.

## Preservação do trabalho concorrente

A árvore do índice original e da cópia de preservação coincide:
`d8cc1f7d79f5cb72466fa74fe0d33ca118a6a345`. As seis mudanças continuam preparadas,
sem commit em nome da outra sessão. São os dois documentos SECURITY/WORKSTATION,
a preferência FAB nova e os manifestos applications/files/tooling do ramo antigo.
Também foram comparados bytes e modos de cada ficheiro, sem adotar esse patch
como estado desejado adicional.

Um patch binário 0600 e o journal privado foram escritos antes de retirar as
mudanças do caminho principal. Os guards verificaram HEAD, branch, árvore do
índice e fingerprints; não havia alterações unstaged/untracked. A mudança de
checkout usou Git normal, sem stash, force checkout, reescrita de históricos,
desativação de hooks/assinatura ou remoção de worktrees alheias.

## Adoção e verificações

O registo .config/sysworkspace/repository teve uma transação HOME própria, com
segunda aplicação sem alterações e preflight de rollback aprovado. O launcher
continuou igual. A correção do comando documentado em atalhos foi adotada numa
segunda transação seletiva, também idempotente e com preflight de recuperação;
não houve geração de atalhos/preferências DMS na sessão real.

A leitura posterior encontrou os 144 alvos HOME selecionados conformes às suas
políticas, incluindo um namespace externo preservado sem seguir o link; 31
ficheiros system relidos conformes e quatro protegidos conservam a prova
autenticada anterior de 18:12 UTC. Os 12 verificadores passaram; as 30 unidades
selecionadas não têm recarga pendente. Doctor, fora do checkout, encontra catálogo
válido e nenhuma recuperação pendente. A consulta passiva dos 23 tipos SELinux
anteriores propõe zero mudanças. Esta operação não renovou serviços ou políticas
de rede/autenticação, nem alterou contas, discos, modelos ou dados de aplicações.

A publicação HOME do helper substitui o inode de atalhos, preservando os
metadados suportados. O rollback antigo de tipos SELinux exige revisão nesse
inode; não o forçar. O backup HOME específico é o mecanismo para esta publicação.

O ambiente .venv/security do checkout principal foi reconciliado com o lock que
já existia na entrega, por pip --require-hashes: filelock, certifi, virtualenv e
TOML Kit ficaram nas versões declaradas e pip check passou. Isto é um ambiente
do projeto; não houve instalação Python global/user ou alteração do cache externo
indisponível. Os hooks e a assinatura permanecem ativos.

Quatro cenários Git isolados comprovaram preservação, bloqueio perante edição
posterior, recuperação após interrupção e um ficheiro novo preparado. O teste do
comando de regeneração falhou antes da correção (ficheiro inexistente) e passou
depois; nove testes de atalhos, cinco de layout e Ruff dos dois Python alterados
passaram. A árvore preparada dcae221 passou depois 1835 testes nativos sem
dispensas e 1835 no Fedora isolado com 33 dispensas, scanners e auditoria dos
locks. Benchmark restore=1,6901 s/diff=0,0645 s, nos limites. Ver
[VALIDATION](../VALIDATION.md) para os tempos, hashes e âmbito; não confundir
estes ensaios com provas novas de hardware, login físico ou políticas VPN completas.

O utilizador suspendeu novos commits após o plano assinado 4741247. A migração
operacional está verificada; a correção e o registo final permanecem preparados,
sem commit/publicação dessa proposta. A PR #18 foi entretanto integrada
remotamente em 7d7ff23 com a revisão b57f720; esta continuação local não fazia
parte desse merge. Não se declara a operação integralmente versionada enquanto
faltar esse registo; a suspensão não autoriza desativar assinatura ou hooks.

## Recuperar esta migração

Backups HOME exatos:

- Registo da CLI: `~/.local/state/hyprland-setup/backups/repo-20261024-215106-0mjzmfqg`.
- Comando documentado de atalhos: `~/.local/state/hyprland-setup/backups/repo-20261024-215827-ypq2pj76`.

Usar manage.py rollback --backup DIR --dry-run, a partir do checkpoint técnico
ainda existente, e executar a reposição revista sem --dry-run. Não selecionar
automaticamente o último backup. O registo pode voltar à worktree técnica sem
reconfigurar o Fedora. O helper tem a sua transação independente.

Para reverter também o checkout, seguir a sequência do ADR: preservar qualquer
edição posterior, libertar a branch antiga na worktree de preservação, voltar a
ela no principal e aplicar o patch binário verificado ao índice compatível.
Reassociar depois a branch da entrega à worktree técnica. O patch/journal ficam
em local/worktrees/fedora-management/local/local-organization-20261024/.

Os caches podem regressar antes do checkout antigo por rename dos três diretórios
guardados, apenas se os destinos originais estiverem ausentes e as identidades
forem as registadas. Não substituir caminhos novos nem apagar o arquivo para
aparentar limpeza. A recuperação Git não reverte dependências de um venv, dados
de aplicações ou as transações Fedora anteriores. Conflitos exigem revisão.
