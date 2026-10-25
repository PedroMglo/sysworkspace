# ADR 0033 — Preparar aplicações com transações nativas DNF5

Estado: preparação implementada/testada; execução na [ADR 0034](0034-native-package-execution.md).

## Contexto

A seleção RPM exata da ADR 0032 evita aplicar grupos por engano, mas o seu
preview de argv não resolve dependências. A UX precisa de mostrar candidato,
origem, efeitos e limites antes de qualquer instalação. Não reimplementar um
solver nem raspar tabelas humanas do DNF.

O projeto já utiliza store/replay no
[bootstrap da sessão da VM](../../automation/testing/vm_session_bootstrap.py),
com inventário, snapshots root e recuperação de um bundle fixo. Reaproveitar
esse padrão e as suas garantias ao integrar execução. O bootstrap tem guardas
exclusivas da VM e não deve ser convertido num instalador do anfitrião retirando
essas guardas. O adaptador novo trata seleção interativa e origens configuradas,
sem duplicar o solver ou prometer a mesma recuperação do bundle fixo.

## Decisão

Usar os contratos estruturados do DNF5: `repo list --json`, `repoquery --qf`
e `install --store`. DNF mantém resolução e produção dos RPM; o adaptador
valida a seleção guardada. A API libdnf5 de serialização está identificada como
instável; a integração atual valida estritamente o schema de transação DNF
`1.0`, em vez de depender dos bindings Python ou aceitar campos desconhecidos.

Consulta de origens não utiliza rede nem exporta URLs/credenciais. A versão
é escolhida explicitamente numa origem existente; não escolher “a mais recente”
por ordenação textual, nome aproximado, provides ou caminho de ficheiro.
Experiências não criam requisitos; dependências de projetos saem deste percurso.
Requisitos permanentes precisam de finalidade/grupo e manifesto conciliado.

Preparação sem sudo, dentro de bubblewrap: raiz de leitura, plugins DNF
desativados e apenas cache/área desta operação graváveis. Sem autorização de
descarga, rede isolada e cache-only. Autorizar descargas permite consultar a
rede e guardar RPM, mas continua sem acesso de escrita ao anfitrião. Os mounts
graváveis são criados **depois** do tmpfs `/tmp`, incluindo HOME temporário.

A área privada fica em `~/.local/state/hyprland-setup/packages/`: cache e
`plans/<id>/` com logs, RPM, transação e plano. Isto não é configuração desejada
nem backup do sistema. Não entra no Git; não percorrer HOME nem projetos.
Reutilizar o lock HOME existente ao preparar diretórios, sem mudar os caminhos
de locks/journals anteriores. Não manter esse lock durante descargas demoradas.

O parser valida nomes/origens, NEVRA, schema/campos únicos, razões e ações.
Recusa remoções, obsoletions entre nomes, grupos e ficheiros fora de `packages/`.
Upgrade/reinstall/downgrade preservam o registo da versão substituída.
Verificar cabeçalho RPM real, SHA-256 e tamanho, sem seguir links/hardlinks ou
carregar RPM grandes integralmente em memória. Mudança da base RPM durante a
preparação invalida o plano. Falha/cache incompleta fica indisponível, não saudável.

A interface mostra a transação e os limites em português. A CLI oferece a mesma
API, sem alterar os JSON legados. Nenhum destes comandos executa a instalação.

## Execução e recuperação

A execução da ADR 0034 revalida fontes, intenção, plataforma, artefactos, base RPM,
alterações críticas e atualização offline. Usa snapshot root, lock legado,
autenticação e histórico nativos; não acrescenta `ignore-*`, `skip-*` ou remoções
silenciosas. Mostra resultado e permite continuar para adoção/versionamento sem
perder a intenção. Navegação/encerramento de revisões RPM ainda estão pendentes.

O ensaio executado em raiz temporária usa replay nativo sem rede e RPM assinados
por chave descartável. A chave pública só é importada nessa raiz; verificar
assinaturas com política RPM `all` e manter `gpgcheck`/`localpkg_gpgcheck` ativos.
Repetir a mesma transação é recusado pelo replay estrito. Nenhum RPM/chave foi
instalado no anfitrião. Estes ensaios não autorizam aplicar ao Fedora ativo.

DNF não oferece reversão universal de scriptlets, dados e versões indisponíveis.
Um plano com hashes não é backup. Os novos registos não podem aparecer como
transações HOME reversíveis; a recuperação tem de explicar o âmbito nativo.

Referências primárias:
[guardar uma instalação](https://dnf5.readthedocs.io/en/latest/commands/install.8.html),
[replay e divergências](https://dnf5.readthedocs.io/en/latest/commands/replay.8.html),
[política RPM](https://rpm.org/docs/6.1.x/man/rpm-config.5).
