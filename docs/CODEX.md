# Contexto persistente do Codex para esta estação

O utilizador determinou que cada intervenção persistente no anfitrião Fedora e
na sua sessão tenha fontes/procedimento revistos e um commit em sysworkspace,
independentemente da sessão ou do diretório em que o Codex foi iniciado.

## Projetos e ambientes mantêm a sua gestão

Esta política abrange o anfitrião e as aplicações globais. Cada projeto gere o
seu código, dependências, lockfiles, ambientes virtuais e workloads. Um venv,
`uv sync`, Poetry, npm local, Conda, devcontainer ou Compose de um projeto não
é capturado nem alterado através de sysworkspace, mesmo fora da pasta do projeto.
Se o trabalho exigir instalar um driver ou alterar um daemon global, só essa
integração do anfitrião entra neste repositório.

## Ficheiros carregados

| Ficheiro instalado | Função |
| --- | --- |
| `~/.codex/AGENTS.md` | regra global carregada nas novas sessões |
| `~/.codex/context/sysworkspace.md` | fronteiras, repositório e procedimento operacional |
| `~/.agents/skills/sysworkspace-system/SKILL.md` | skill de intervenção no anfitrião |
| `~/.codex/agents/sysworkspace-maintainer.toml` | perfil de agente de manutenção, com modelo/permissões herdados |

As fontes selecionadas estão em `domains/automation/home/` e são declaradas em
`manifests/files.json`. Não é exportada a pasta `.codex` completa. Autenticação,
configuração de providers/MCP, sessões e memória de outros projetos continuam locais.

As instruções globais incluem o uso da interface local pet-desktop. A fonte do
helper e os contratos de operação/recuperação estão no
[domínio automation](../domains/automation/README.md#interação-gráfica-dos-assistentes).
O código é selecionado explicitamente no manifesto; imagens, árvores acessíveis
e dados das aplicações não são capturados. A conciliação das instruções não
substitui automaticamente o ficheiro ativo de uma sessão aberta.

O resumo automático `~/.codex/memories/memory_summary.md` pode receber um apontador
curto para esta regra, preservando todo o contexto existente. O conteúdo completo
desse resumo fica fora do Git; a autoridade durável é o conjunto acima.

## Instalação e atualização

Os ficheiros são restaurados pelo gestor HOME existente. Numa reconstrução da
estação, rever `manage.py plan` e aplicar o perfil pretendido conforme
[WORKSTATION](WORKSTATION.md). Numa sessão em curso, uma atualização destes quatro
caminhos deve usar a transação/backup do gestor restrita a estes alvos.

O Codex lê as instruções globais no início de cada sessão. Uma sessão já aberta
deve ler os ficheiros novos explicitamente ou ser reiniciada. Um `CODEX_HOME`
alternativo ou um `AGENTS.override.md` global tem de preservar esta regra ao
substituir o perfil. A skill é descoberta no diretório de skills do utilizador;
o agente dedicado é disponibilizado como perfil, sem iniciar delegação automática.

Referências oficiais: [instruções globais](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
[skills locais](https://learn.chatgpt.com/docs/build-skills),
[agentes pessoais](https://learn.chatgpt.com/docs/agent-configuration/subagents).

## REA e o executável Node após reiniciar

Nesta estação o instalador do REA 6.10.1 registou um Node de fnm através de
`/run/user/<uid>/fnm_multishells/…/bin/node`. Essa entrada desapareceu após
reiniciar. O executável da instalação persistente de fnm é o Node v24.22.3.
O motor exigido pelo pacote admite `^22.23.4 || ^24.22.1 || >=26.12.1`.
O Node v22.23.1 do RPM instalado fica abaixo desse mínimo.

Depois de configurar o REA, confirmar a versão do executável persistente:

```sh
"$HOME/.local/share/fnm/node-versions/v24.22.3/installation/bin/node" --version
```

No registo **já existente** `[mcp_servers.rea]` de `~/.codex/config.toml`,
substituir apenas o valor de `command` pelo caminho absoluto desse executável.
O TOML do Codex requer que `$HOME` seja expandido antes de gravar. Conservar
os argumentos e o ambiente existentes. Para rollback, guardar o valor anterior
de `command` num ficheiro privado com modo 0600 e restaurar apenas esse campo.
Se o executável antigo tiver desaparecido, esse rollback repõe o defeito observado.

Validar através de MCP por stdio com o comando, os argumentos e o ambiente do
registo. Executar `initialize`, enviar `notifications/initialized`, consultar
`tools/list` e chamar `list_unknowns` com argumentos vazios. Numa sessão nova
do Codex, repetir a chamada através do cliente. A prova direta de stdio
abrange o launcher inscrito. Uma sessão aberta pode conservar a sua ligação
anterior. A remoção futura da versão Node ou do pacote no cache npx requer
nova verificação dos caminhos e da compatibilidade.

Em 21/11/2026, o processo novo da CLI reconheceu a entrada corrigida. Com
`PATH=/usr/bin:/bin`, a ligação direta ao REA 6.10.1 enumerou 263 ferramentas
e a chamada a `list_unknowns` terminou com sucesso.
