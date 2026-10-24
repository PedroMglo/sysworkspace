# DBeaver e Docker Sandbox: preservação nativa explícita — 24-10-2026

A regra manual-source já existente para os dois RPMs tem agora lifecycle e
responsibility_review explícitos, pelo contrato package_policy existente.
DNF/RPM conserva as transações e a associação administrativa dos payloads;
o instalador histórico é aceite como desconhecido e a reinstalação não é pedida.
Não se introduziu instalador, writer ou lista de requisitos paralelos.
[Procedimento e limites](../../domains/packages/MANUAL-RPM.md#preservação-administrativa-dos-pacotes--24-10-2026).

## Evidência e decisão

Os candidatos oficiais, hashes e identidades continuam apenas nas receitas dos
domínios. A revisão anterior de 21-10 verificou bytes e cabeçalhos dos artefactos,
sem instalação; os downloads foram removidos. Nesta etapa, a consulta dos dois
cabeçalhos instalados voltou a encontrar identidades coincidentes com as receitas.
Não se descarregaram novamente os candidatos nem se leram payloads, scriptlets,
aplicações, ligações, workspaces ou sandboxes.

Essa correspondência não identifica o ficheiro que instalou cada pacote, verifica
assinatura ou bytes instalados, certifica suporte Fedora ou recupera dados.
A classificação atual deixou de dizer que não existiam candidatos fixados.
O motivo original observado em 20-10 permanece no snapshot datado; a política
administrativa atual tem autoridade e data próprias, sem reescrever observações.

A revisão cobre preservação dos payloads associados ao RPM e o procedimento
manual para uma operação futura. Overrides, configuração privada, estado efetivo
e recuperação nativa continuam unverified. A reconstrução opcional exige escolha
explícita do candidato, prepare, revisão da transação, dependências, consumidores,
compatibilidade e artefacto anterior recuperável. Não é reconciliada a versão
observada de uma aplicação nem executado o cliente para validar o inventário.

[DBeaver](../../domains/development/DBEAVER.md) conserva ligações, drivers adicionais,
credenciais e workspace no âmbito próprio. [Docker Sandbox](../../domains/containers/DOCKER-SANDBOX.md)
conserva permissões/KVM/rede como revisão do anfitrião separada e workloads/dados
nos projetos. A disponibilidade do artefacto não prova compatibilidade da
distribuição ou recuperação dos formatos privados após downgrade.

## Resultado e compatibilidade

O catálogo conserva 2471 recursos/2209 relações, IDs, candidatos e relações
manual-artifact-candidate anteriores. manager=none, classificação MANUAL,
declarative=false e ausência de desired permanecem nos dois pacotes. Não se
alteraram receitas, aplicações, observações, manifestos de instalação ou ficheiros
da estação. Há 64 decisões administrativas de pacotes e 36 revisões reportadas/35
após excluir Coucou: dois pacotes, onze unidades e 22 nomes executáveis.
ChatGPT e LinuxToys não herdam a revisão; a remoção do segundo continua adiada.

Retirar a revisão reabre estes dois casos, preservando candidatos/IDs/relações
e requisitos. Um candidato ou associação RPM isolados continuam insuficientes.
O leitor anterior deve ser atualizado antes de receber lifecycle manual-source;
o rollback de código/metadados é conjunto. Não mudaram schemas de observações,
formatos de planos, journals, locks ou caminhos legados de recuperação.
Reverter a decisão Git não desfaz transações RPM nem recupera dados das aplicações.

## Validação

A árvore b2f337bc7af0fbca570c933c414efa8a645626af passou:

- 36 testes dirigidos: 17 de política, oito de observações/ownership e onze de
  artefactos RPM. Dois testes novos cobrem preservação sem adoção e reabertura
  ao retirar a revisão. Dois testes anteriores passaram a retirar explicitamente
  essa decisão na fixture, mantendo os checks de que candidatos/associações não
  fecham a revisão por si próprios. Os casos sem decisão continuam a exigir
  revisão, sem remover testes ou flexibilizar os campos de segurança.
- Suite nativa: 1680 testes em 156,058 s, sem dispensas; Fedora isolado:
  1680 testes em 112,994 s, com as mesmas 30 dispensas desse ambiente.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck, pelos validadores existentes.
- Benchmark: restauro mediano 2,3897 s e diff mediano 0,0648 s, dentro do contrato.
- 1151 caminhos locais em links Markdown antes deste relatório, sem faltas;
  não é validação de anchors/URLs externas. A CLI global, de /tmp e com
  SYSWORKSPACE_REPO explícito para a worktree, confirmou a política sem consulta nativa.

As leituras de cabeçalhos e os relatórios manual-package-preservation-* permanecem
privados em local/. Depois da árvore testada acrescentaram-se apenas este
relatório e a entrada de validação. Não houve transação DNF/RPM, execução de
aplicação ou alteração de workloads, configurações ou atualização offline.
P1/P2, decisão PAM, LinuxToys adiado e entrega Git continuam abertos. HEAD permanece
9d9808c, com commits/publicação suspensos.
