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

## Missão atual: utilização diária simples

Por instrução posterior de 24-10-2026, a usabilidade deixou de ser P3 adiada e é
agora a missão principal. Implementar uma interface de terminal real, pesquisa,
componentes legíveis e percursos completos de alteração/recuperação, reutilizando
os gestores. Seguir [docs/UX-DELIVERY.md](docs/UX-DELIVERY.md); não voltar a adiar
a interface com base na ordem histórica abaixo. A PR #18 já foi integrada; esta
continuação preserva a migração local validada e o trabalho concorrente.

Em 25-10-2026, o utilizador retomou a entrega final junto da YubiKey: commits
focados/assinados, publicação da continuação e adoção do código no checkout
canónico estão autorizados. Manter hooks/assinatura; não fazer merge automático
nem aplicar grupos/configurações do Fedora como parte dessa adoção. Testes Git
sintéticos em diretórios temporários conservam o seu âmbito isolado.

Análise guiada: `experience/analysis*` e `observations.py`; CLI/TUI partilham o
modelo da ADR 0036. Não transformar inventário/cache em intenção desejada ou
autorização de escrita. Sondas automáticas não pedem autenticação; não reintroduzir
firewalld/sshd efetivo nesses workers sem um contrato seguro revisto. As ações
encaminham para gestores existentes e seleção exata; nunca corrigir um grupo
apenas porque os sintomas aparecem juntos.

Intenção pós-instalação: `--after-installation` mantém a prova privada original;
`--related-operation` inicia uma decisão nova ligada ao journal aplicado, com RPM
atual e campos novamente escolhidos (ADR 0037). Não ler arquivos root com sudo
num worker de consulta nem inventar a intenção perdida. A adoção global tem plano
em `docs/UX-ADOPTION.md`; consultar aí a execução e a validação efetivas.

## Experiência do utilizador e revisão histórica de qualidade da PR #18

O utilizador continua livre para trabalhar e experimentar localmente sem Git; as regras de commit para **intervenções persistentes executadas por agentes** não impõem versionamento a pastas ou dados pessoais. A experiência simples pretendida, a distinção entre comandos atuais e futuros e os limites da recuperação estão em [docs/DAILY-WORKFLOW.md](docs/DAILY-WORKFLOW.md).

A ordem P1/P2/P3 em [docs/DELIVERY.md](docs/DELIVERY.md) regista a entrega anterior.
A [auditoria final](docs/FINAL-CONFIGURATION-REVIEW.md) continua a ser referência
para deltas, segurança e evidência; não repetir todos os ensaios históricos antes
de entregar a UI. Manter exclusões, transações e recuperação. Não confundir esta
missão com tuning de performance ou autorização para limpeza/reconciliação.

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
