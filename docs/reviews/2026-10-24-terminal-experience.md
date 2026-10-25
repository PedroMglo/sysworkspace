# Continuação UX — primeira experiência funcional

Branch: `ux/daily-management`, baseada no checkpoint `474124708e0b` e no overlay
validado da migração local. A PR #18 foi integrada por outra intervenção; esta
continuação não faz parte dessa PR. Os commits permanecem suspensos.

## Antes e depois demonstrados

| Percurso | Baseline reproduzida | Continuação funcional |
| --- | --- | --- |
| Abrir sem argumentos | Exit 2, mesmo em PTY 80x24 | Interface em TTY; resumo e exit 0 sem TTY |
| Compreender Tailscale | `inspect` com 736 linhas JSON | Pesquisa VPN → componente legível → relações → routing/Proton → fontes → voltar |
| Alteração HOME | Combinar consultas e gestores | Diferença classificada → manter, preparar adoção, aplicar proposta ou repor commit escolhido |
| Editar | Localizar manualmente a fonte | Componente → fontes e ações → editor da fonte → plano → confirmação seletiva |
| Recuperar | Escolher e coordenar comandos | Histórico com journal/data/alvos → operação exata → preflight → confirmação → resultado |
| Registo Git | Rever manualmente índice e checkout | Revisão focada da única fonte, referência e patch; execução integrada de commit ainda pendente |

Nenhuma consulta é apresentada como saúde global. Um ficheiro diferente é uma
decisão, não necessariamente um defeito. Desconhecidos, namespaces externos,
seeds e restrições de escrita mantêm âmbito explícito. A referência Git, as
propostas do checkout e a observação datada da máquina são estados distintos.

## Segurança e reutilização

O gestor HOME continua a escrever, criar backups e manter journals/locks. Foram
extraídos resultados estruturados de captura e acrescentados preconditions de
publicação/recuperação sem substituir o protocolo. A política de conteúdo foi
extraída para um módulo stdlib partilhado com os hooks; não foi enfraquecida.
Textual, CLI e testes usam as mesmas operações/seletores.

Repor um commit materializa só dados regulares selecionados, nunca scripts
históricos. A captura só inclui os campos que o manifesto já permite e exige
scanner disponível. Token, fontes, políticas e destinos são verificados novamente
antes da escrita e sob o lock. Estado privado não aparece no patch ou nos modelos
exportados. JSON/TOML é validado quando aplicável; os restantes formatos não têm
uma promessa de validação semântica.

`guided_write_holds` protege Coucou/Mochi e inputs partilhados DMS/atalhos no
novo percurso sem ocultar diferenças, apagar recursos ou remover os gestores.
Uma recuperação que inclua esses inputs não reduz o journal silenciosamente.

## Verificações executadas

- Interação real com Pilot: pesquisa, relações, voltar, ajuda, resize, sem cor,
  cópia, leitura lenta/cancelada e erros; terminal 80x24.
- Entrada real por PTY, a partir de `/tmp`, com Python do sistema e reexecução no
  ambiente UI do mesmo checkout. Não requer Textual global.
- HOME/Git temporários: edição simulada → plano → aplicação → verificação;
  captura JSON seletiva sem token/ficheiros pessoais; reposição de commit com
  checkout sujo preservado; índice alheio preservado; conflitos de fonte,
  destino, inode, modo, política e publicação concorrente.
- Recuperação de operação selecionada, preflight sem writer lock, interrupção
  após publicação, retomada, idempotência e recusa de `latest`/backup externo.
- Suite nativa completa, Ruff, verificações estruturais, política de conteúdo,
  Gitleaks fixado sobre fontes tracked **e propostas novas**, Bandit e actionlint.
  A UI tem job CI próprio; a CLI continua testável sem a dependência opcional.

Resultado: **1886 testes nativos em 191,723 s**, com 11 dispensas da UI opcional;
**51 testes dedicados em 21,937 s**, incluindo a interação, sem dispensas.
Os resultados completos ficam em `local/` da worktree. A política e o scanner de
segredos também passaram sobre 871 ficheiros tracked/propostos; o lock UI passou
a auditoria estrita, sem vulnerabilidades conhecidas nessa consulta. Não anunciar testes CI
remotos desta continuação antes de os publicar/executar.

## Demonstração na máquina real e limites

Só leitura: navegação/pesquisa/fontes e plano avaliado do Kitty para um commit
identificado, sem diferenças nesse alvo. O launcher global continua no checkout
canónico. Os novos ambientes/dependências/scanners estão isolados na worktree do
projeto. Não foram aplicadas novas políticas Fedora, autenticação, rede, serviços,
boot, drivers ou preferências de desktop por esta demonstração.

A leitura inicial do catálogo/Git mediu cerca de 0,35 s; a pesquisa VPN medida
foi de 0,016–0,024 s, sem recolha do anfitrião por tecla. São amostras locais,
não garantia universal. Aproximações de pesquisa são apenas navegação.

## Trabalho restante

1. Concluir execução do versionamento focado com hooks/assinatura, falha de
   assinatura e concorrência do índice; testar em fixtures sem contrariar a
   suspensão de commits reais. Revisão de patch não é commit concluído.
2. Percurso global de aplicações com intenção, origem, seleção exata e limites
   reais de recuperação; não aplicar grupos inteiros escondidos.
3. Análise guiada por domínio/triagem, propostas sustentadas pela evidência e
   regressão/demonstração final. A comparação HOME não substitui esse percurso.
4. Rever a adoção da versão final pelo launcher global e a publicação quando
   autorizada. Não alterar o apontador nem fazer merge automaticamente.
