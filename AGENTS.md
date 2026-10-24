# sysworkspace

Este repositório gere o estado reproduzível da estação Fedora. Hyprland e DMS
são uma das suas camadas. As aplicações continuam a escrever nos caminhos
normais do sistema; o Git guarda cópias revistas e manifestos explícitos.

## Regra permanente entre sessões

Cada intervenção persistente no anfitrião Fedora e na configuração global da
conta deve atualizar as fontes/manifestos ou o procedimento revisto neste
repositório e concluir com um commit focado. A regra aplica-se em qualquer sessão
ou diretório. Preservar trabalho de outras sessões; push/PR seguem a autorização
existente e merge exige pedido. Hooks e assinatura YubiKey permanecem ativos.

Os projetos e ambientes gerem o seu código, dependências, lockfiles, venv, uv
sync, Poetry, npm local, Conda, devcontainers, Compose e dados. Não os capturar,
alterar ou promover a requisitos globais através de sysworkspace. Quando uma
tarefa de projeto exige uma alteração deliberada no anfitrião, registar aqui
apenas essa integração global. Diagnóstico sem mudanças não exige commit.

As instruções globais, contexto, skill e perfil de agente estão documentados em
`docs/CODEX.md` e têm fontes selecionadas em `domains/automation/home/`. A memória privada completa
do Codex e as credenciais permanecem locais.

## Onde fazer alterações

- Pacotes/grupos/comandos: `manifests/packages.json`; origens em `domains/packages/`.
- Preferências HOME: fontes em `domains/*/home/`, fragmentos em `domains/*/fragments/` e entradas em `manifests/files.json`.
- Hardware: overrides em `domains/*/profiles/portable/home/` para outro computador.
- Sistema: origens `source` em `domains/*/files/` (fallback legado só para manifestos antigos), `manifests/system.json` e os gestores existentes.
- Aplicações: relacionar pacotes, caminhos e passos locais em
  `manifests/applications.json`.
- Inventário e coordenação: `scripts/workstation.py`. Snapshots observados em
  `local/` não são requisitos de instalação nem entram no Git.
- Transações HOME: `scripts/workstation_core/home_transactions.py`; planos,
  formatos e IO em `scripts/manage.py`. Contrato e journals antigos em
  `docs/adr/0009-durable-home-recovery.md`; não remover o lock para o contornar.
- Metadados HOME: `scripts/workstation_core/home_metadata.py` e
  `docs/adr/0010-home-inode-metadata.md`; snapshots de atributos são privados,
  nunca configuração desejada no Git. Schema=3 exige o gestor atualizado.

Ao gerir uma alteração do sistema através deste projeto, atualizar as fontes e
os manifestos correspondentes. Usar `plan` para rever a aplicação e os mecanismos
existentes de backup/rollback. Respeitar o âmbito autorizado pelo utilizador;
alterar o repositório não implica aplicar todos os seus grupos à máquina ativa.

## Conteúdo privado

Capturar só ficheiros declarados; usar fragmentos INI ou `json_keys` para
preferências de aplicações. Não copiar `.config` recursivamente, cofres/backups
KeePass, identidades KeeShare, keyrings, tokens, perfis de browsers, chaves
SSH/GPG ou estado autenticado de VPN/sincronização. A seleção e os segredos de
YubiKey ficam locais. Um restauro de preferências não deve mudar fatores de
autenticação nem programar a chave.

## Experiência do utilizador e revisão de qualidade da PR #18

O utilizador continua livre para trabalhar e experimentar localmente sem Git; as regras de commit para **intervenções persistentes executadas por agentes** não impõem versionamento a pastas ou dados pessoais. A experiência simples pretendida, a distinção entre comandos atuais e futuros e os limites da recuperação estão em [docs/DAILY-WORKFLOW.md](docs/DAILY-WORKFLOW.md).

**Não desviar da missão principal.** Seguir a ordem de [docs/DELIVERY.md](docs/DELIVERY.md). Apenas após concluir a entrega principal, e **antes de declarar a PR pronta**, realizar a [auditoria final de coerência entre Fedora e sysworkspace](docs/FINAL-CONFIGURATION-REVIEW.md): fontes/writers duplicados, configurações sobrepostas, symlinks mal resolvidos, serviço/autostart/timer indevido, resíduos e permissões, com provas e aprovação antes de alterações críticas/remoções. **Não confundir esta auditoria com tuning de performance.** Melhorias de UX e comandos novos são P3 opcionais e diferidos, segundo [docs/POST-DELIVERY-OPTIMIZATION.md](docs/POST-DELIVERY-OPTIMIZATION.md).

## Compatibilidade e validação

Preservar os caminhos legados de transações/locks documentados em
`docs/WORKSTATION.md`; mudar esses caminhos exige uma migração que também
preserve recuperação e exclusão mútua com as versões antigas.

CI: `python3 scripts/check.py` e `python3 -m unittest discover -s tests`.
Para os ficheiros Python alterados, usar também `ruff check`; rever o diff e
verificar segredos antes de publicar. Testes de restauro usam diretórios
temporários e simulação, sem executar scripts capturados ou modificar a sessão.
