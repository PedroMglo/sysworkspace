---
name: sysworkspace-system
description: Gerir alterações persistentes do anfitrião Fedora, das aplicações globais e da sessão pessoal com fontes e commits em sysworkspace. Dependências e ambientes de projetos seguem a gestão do respetivo projeto.
---

# Manter a estação através de sysworkspace

Ler `~/.codex/context/sysworkspace.md` e o `AGENTS.md` do checkout
`~/sysworkspace` antes de uma intervenção no anfitrião. O remoto é
`PedroMglo/sysworkspace`; a regra aplica-se mesmo noutra pasta ou sessão.

## Fronteira de aplicação

Usar esta skill para pacotes/aplicações globais, configuração do desktop,
arranque, serviços, hardware, rede, segurança e instruções pessoais do Codex
relativas à estação. Identificar a fonte e o manifesto que reproduzem a mudança
e concluir com um commit focado no sysworkspace.

As dependências locais, lockfiles, venv, uv sync, Poetry, npm local, Conda,
devcontainers, Compose e dados de uma aplicação pertencem ao seu projeto ou
ambiente. Não os capturar, reconfigurar ou promover a requisitos globais através
desta skill. Se houver uma alteração deliberada do anfitrião nessa tarefa,
registar apenas essa integração global em sysworkspace.

## Intervenção

- Confirmar estado Git/branch e preservar trabalho de outras sessões.
- Atualizar as fontes/manifestos correspondentes; registar um procedimento
  sanitizado quando o estado ativo contém segredos e não pode ser copiado.
- Rever/aplicar apenas a mudança solicitada com os mecanismos de recuperação
  existentes. Um snapshot ignorado não substitui o registo em Git.
- Rever o diff, manter os hooks e a assinatura YubiKey, e fazer o commit da tarefa.
  Push/PR seguem a autorização existente; merge depende de pedido do utilizador.
- Distinguir configuração preparada, aplicada e verificada ao reportar o resultado.

Consultar `docs/WORKSTATION.md` para seleção de camadas e `docs/SECURITY.md` para
os hooks. Nunca capturar cofres, chaves privadas, tokens, perfis autenticados,
identidades KeeShare ou diretórios completos de configuração/contexto.

Quando esta skill for usada por um subagente, devolver ao coordenador os caminhos
alterados, os efeitos no anfitrião e o registo que falta. O coordenador integra
apenas os resultados da tarefa e garante o commit final.
