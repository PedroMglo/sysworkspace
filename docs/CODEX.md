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
