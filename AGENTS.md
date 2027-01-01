# sysworkspace

## Governação de armazenamento

Antes de criar grandes SDKs, targets, worktrees ou outputs, consultar
`domains/storage/GOVERNANCE.md` e a política `domains/storage/policies/governance.json`.
Usar `scripts/storage_governance.py audit --summary` e o inventário de builds;
registar owner, tier, identidade do SDK/toolchain, retenção e rollback. Reutilizar
targets de confiança com leases/locks quando adequado e manter o protocolo de
concorrência já usado pelo projeto. Concluir tarefas com recibos e revisão de
retenção; não multiplicar cópias completas de ambientes por omissão.
Fontes não publicadas, checkpoints, dados e dependências offline são protegidos.
Não adotar T2 a partir apenas do nome cache ou .build, nem usar cargo clean global.
Python/uv/pip, Cargo/Rustup, npm, XDG e agentes ficam no armazenamento interno.
Workloads exclusivamente externos devem validar UUID/filesystem e executar com
o guard de namespace privado; não aceitar fallback para o diretório interno do
mountpoint. Um guard preparado não prova integração dos consumidores antigos.
PIF e Knowledge Base pessoal foram descontinuados; ingestão pertence aos
consumidores atuais e respetivos gestores. Eliminações exigem revisão concreta
e autorização do utilizador.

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
- Preparação DNF avaliada: `scripts/workstation_core/package_preparation.py` e
  contrato em `package_transactions.py`; apresentação em `experience/installation*`.
  Revisão em `package_review.py`; execução em `package_execution.py`, pelo
  `system_root.py package-apply` e lock legado. A preparação isolada não instala;
  execução exige token/confirmação e autenticação nativa. Não converter o preview
  legado de argv numa alegada simulação. Registos RPM não são rollback HOME.
  Revisão incerta: `package_closure.py`, autoridade em `package_records.py`,
  exclusão nativa em `package_native_locks.py`; contrato na ADR 0035. Não apagar
  marcadores, trocar o protocolo `fcntl` por `flock` ou certificar efeitos de
  scriptlets só por igualdade de versões. O ACK humano não é um teste/backup.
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

## Missão atual: estabilidade e recuperação primeiro

O roadmap autoritativo é [#97](https://github.com/PedroMglo/sysworkspace/issues/97),
com desenho em `docs/STABILITY.md` e contrato de leitura em `docs/MACHINE-CONTRACT.md`. Priorizar descobrir o estado real, provar
recuperação, avaliar candidatos e validar o arranque/sessão; só depois integração
UX e otimização. Fedora é o alvo primário; Contabo é opcional. A CLI/TUI atual
continua suportada, mas não justifica duplicar gestores nem criar serviços novos.

As decisões de execução da ADR 0036/0037 mantêm-se: leitura não é autorização,
planos usam seleção exata, tokens e journals; não inferir saúde ou corrigir por
associação. `--after-installation` preserva a prova privada e
`--related-operation` requer nova intenção revista. Não alterar autenticação,
boot, firewall, retenção ou estado nativo por adoção do checkout. Para recuperação
sem desktop usar `docs/RECOVERY.md`, `docs/RESTORE.md` e `docs/STABILITY.md`.

Histórico de UX: `docs/UX-DELIVERY.md`, `docs/UX-ADOPTION.md`, `docs/DELIVERY.md`
e `docs/FINAL-CONFIGURATION-REVIEW.md` conservam evidências e restrições, não são
novos roadmaps. O utilizador continua livre de trabalhar sem Git; não capturar
projetos pessoais. Preservar compatibilidade e assinatura/hook local YubiKey.

## Compatibilidade e validação

A continuação Security Center segue `domains/security/CENTER.md` e ADR 0038:
observações privadas em local/, metadados por aprovação explícita e planos sem
executor de credenciais. Não executar os três helpers KeePassXC para descoberta,
abrir cofres, ler chaves privadas, ativar Secret Service ou alterar fatores.
Enrolment, distribuição, revogação e escritas no hardware exigem revisão e
autorização próprias. Projetos continuam donos dos seus secrets e workloads.

Preservar os caminhos legados de transações/locks documentados em
`docs/WORKSTATION.md`; mudar esses caminhos exige uma migração que também
preserve recuperação e exclusão mútua com as versões antigas.

CI: `python3 scripts/check.py` e `python3 -m unittest discover -s tests`.
Para os ficheiros Python alterados, usar também `ruff check`; rever o diff e
verificar segredos antes de publicar. Testes de restauro usam diretórios
temporários e simulação, sem executar scripts capturados ou modificar a sessão.
