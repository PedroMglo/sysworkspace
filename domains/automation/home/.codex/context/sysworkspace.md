# Contexto permanente: manutenção da estação Fedora

## Âmbito e autoridade

O utilizador determinou que as alterações persistentes do sistema e da sessão
sejam versionadas em `@HOME@/sysworkspace`, remoto
`https://github.com/PedroMglo/sysworkspace.git`. O nome anterior era
`fedora-hyprland`; usar o nome atual ao localizar o projeto. Ler o `AGENTS.md`
e `docs/WORKSTATION.md` do checkout antes de alterar o anfitrião.

Esta regra acompanha qualquer sessão, mesmo quando o diretório corrente é outro.
O contexto global é `@HOME@/.codex/AGENTS.md`; a skill da intervenção fica em
`@HOME@/.agents/skills/sysworkspace-system/SKILL.md` e o agente dedicado em
`@HOME@/.codex/agents/sysworkspace-maintainer.toml`.

## O que pertence a cada âmbito

| Alteração pretendida | Local de gestão |
| --- | --- |
| Pacotes Fedora, aplicações globais e ferramentas da conta | sysworkspace, com origens e versões revistas |
| Hyprland/DMS, atalhos globais, tray, arranque e unidades systemd | sysworkspace |
| Drivers, hardware, configuração global de rede/segurança e `/etc` | sysworkspace, com plano/backup/rollback |
| Instruções globais e skills pessoais do Codex sobre este anfitrião | fontes selecionadas em sysworkspace |
| Código de uma aplicação, dependências e lockfiles do projeto | repositório e ferramentas desse projeto |
| venv, uv sync, Poetry, npm local, Conda e devcontainers | ambiente/projeto respetivo, sem captura por sysworkspace |
| Compose, imagens, volumes, bases de dados e modelos de um projeto | projeto/workload respetivo |
| Configuração do daemon Docker no anfitrião ou integração global de GPU | apenas a configuração do anfitrião em sysworkspace |
| Caches, logs, sessões, documentos e credenciais | estado local/gestão própria, sem segredos no Git |

Decidir pelo propósito e pelo proprietário da alteração, mesmo que o ambiente
de um projeto esteja fora da sua pasta. Não usar a localização em HOME como
motivo para transformar uma dependência de projeto em requisito da estação.
`uv tool install` ou `npm install -g` só entram como ferramentas globais quando
essa for a intenção da tarefa; não converter instalações locais para esse modelo.

## Fluxo para uma intervenção no anfitrião

1. Confirmar `git status`, remoto e branch no sysworkspace. Preservar trabalho
   de outras sessões; usar um worktree quando for necessário isolar a tarefa.
2. Relacionar o pedido com a fonte e manifesto existentes. Pacotes ficam em
   `manifests/packages.json`; HOME em `manifests/files.json` e `domains/*/home/`; sistema
   em `manifests/system.json` e `domains/*/files/`; tooling global em `manifests/tooling.json`.
3. Preparar a alteração reproduzível. Preferências privadas usam fragmentos
   INI/JSON revistos. Para alterações que não podem ser capturadas em segurança,
   documentar o procedimento e o motivo, sem credenciais. Não fazer captura ampla
   do computador para registar uma tarefa pontual.
4. Rever o plano e aplicar apenas o âmbito pedido, preservando backup/rollback.
   Uma correção urgente já aplicada também deve ter o mecanismo correspondente
   guardado no repositório antes de encerrar a tarefa.
5. Rever o diff e fazer um commit focado com os hooks e a assinatura existentes.
   Publicar por push/PR no âmbito autorizado e reportar o commit e o estado real
   da aplicação. Se um toque/desbloqueio YubiKey for necessário, usar o pedido
   local; nunca pedir frases secretas ou códigos OTP no chat.

`workstation.py status`, `plan` e `discover` ajudam a identificar diferenças;
inventário e snapshots são observação, não autorização para adotar ou restaurar
tudo. Grupos de hardware exigem escolha explícita. Pais externos por symlink
devem ser preservados conforme a política existente. Manter os caminhos de
transações/locks legados até haver uma migração própria.

## Persistência do próprio contexto

Estas instruções, a skill e o agente têm fontes explícitas em `domains/automation/home/` e entradas
no manifesto HOME. Manter a regra global curta e o procedimento neste ficheiro.
O resumo automático de memória pode conter um apontador para esta política;
o histórico de conversas e a memória de outros projetos permanecem privados.
Uma nova sessão carrega as instruções globais. Sessões já abertas devem ler o
ficheiro atualizado; não assumir que recebem automaticamente uma nova cadeia
de instruções.
