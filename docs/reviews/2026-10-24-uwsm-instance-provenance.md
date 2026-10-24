# UWSM: instância, template RPM e datas independentes — 24-10-2026

O componente uwsm-session reúne o pacote e os três inputs HOME já declarados,
com procedimento no [domínio desktop](../../domains/desktop/UWSM.md). owners
--instance acrescenta uma consulta seletiva pelos adaptadores systemd/RPM
existentes. Não introduz scanner, daemon, gestor de sessão ou instalador novo.

## Evidência e resultado

A leitura selecionada confirmou Id exato, LoadState=loaded, Transient=no,
NeedDaemonReload=no e FragmentPath=/usr/lib/systemd/user/wayland-wm@.service,
associado pelo RPM a uwsm. As propriedades foram conferidas novamente depois da
consulta RPM. Não se recolheram corpos/EnvironmentFiles, executaram programas da
unidade, enumeraram outras instâncias ou fizeram ações de serviço.

Foi publicada uma entrada para wayland-wm@hyprland.desktop.service, com método
rpm-loaded-instance-template e loaded_template/path/data próprios. As 935 entradas
únicas antigas, a entrada ambígua com revisão partilhada, a data global e os scopes
da enumeração ficaram iguais. O diff de ownership.json tem onze linhas novas,
sem atualizar a data de uma observação que não foi repetida.

A enumeração futura conserva seleções não enumeradas com as datas anteriores.
Uma atualização selecionada substitui só essa identidade, incluindo transições
entre provider único e ambíguo; candidatos ambíguos não são escolhidos e uma
observação anterior não substitui outra mais recente. Falhas mantêm a baseline.

O catálogo tem 2472 recursos/2216 relações: um componente com cinco referências
e uma associação RPM adicional, sem requisitos ou fontes desejadas novos. Os
245 mapeamentos/242 fontes conservam-se. Há 32 revisões reportadas/31 após
excluir Coucou: dois pacotes, nove unidades e vinte nomes executáveis.

O fornecedor do template não é o instalador histórico ou gestor dos overrides.
O drop-in HOME conserva manage; ativação, runtime e restante configuração da
instância continuam desconhecidos no catálogo offline. declaration_review não
fica completa por publicar o provider. Não se verificaram bytes, assinaturas,
configuração efetiva, efeitos em GPU/plugins ou autenticação/sessão pessoal.

## Compatibilidade

uwsm-session é a vista completa. A consulta antiga uwsm continua a selecionar
apenas env-hyprland no plano HOME. Os três inputs só entram na seleção nova
quando esta é explicitamente pedida; não se alteraram os seus mapeamentos.

O primeiro ensaio completo da árvore 341361d91c7161a9b74168c3331f47d98576269d
detetou nos dois ambientes uma colisão do novo id com uwsm, que ampliava a
seleção antiga. Corrigiu-se o id, mantendo o teste anterior e acrescentando uma
asserção do contrato legado à fixture nova. Não se flexibilizou a seleção.

O formato fechado de observações exige atualizar o leitor antes de publicar o
novo método. Testou-se o parser da árvore anterior
f82330e7f1c0a8d98505e8ab4d2a034c79ead298 num diretório temporário, com subprocessos
nativos proibidos: aceita a baseline anterior, recusa o método novo e volta a
aceitar os dados compatíveis. Recuar código exige recuar os dados em conjunto,
sem alterar as datas antigas. Isto não certifica todos os leitores históricos.
Os journals, locks, payloads e recuperação dos gestores diretos não mudam.

## Validação

A árvore corrigida 9d06d53e203eb4b1f6dbfa5583040a3afbf2e692 passou:

- 41 testes dirigidos de instâncias/ownership, observações, fragmentos RPM
  partilhados e proveniência; onze novos cobrem seleção, instabilidade, ausência,
  ambiguidade, datas/merge, enumeração, campos privados, CLI e componentes sem
  snapshots. Os 27 testes de estado das aplicações passaram também sem mudanças.
- Suite nativa: 1713 testes em 165,130 s, sem dispensas. Fedora 44 isolado:
  1713 testes em 121,820 s, com as mesmas 30 dispensas; restauro HOME,
  idempotência, rollback e 34 payloads construídos sem aplicação system.
- check.py, Ruff, política, Gitleaks do índice/histórico, Bandit, Actionlint,
  Zizmor e ShellCheck pelos gates existentes. Benchmark: restauro mediano
  2,3926 s e diff mediano 0,0643 s, dentro do contrato.
- CLI global de /tmp com SYSWORKSPACE_REPO explícito: inspect/paths do componente
  e planos JSON dos dois seletores confirmaram um alvo legado/três na vista nova,
  execute=false e ausência de ativação desejada para a instância.

Depois da árvore testada acrescentaram-se apenas este relatório e a entrada de
validação. Relatórios uwsm-instance-* em local/ incluem o ensaio inicial falhado,
o diff seletivo e o teste do leitor anterior. P1/P2 e entrega permanecem abertos.
Não houve mudanças persistentes no Fedora, commits ou publicação remota;
HEAD permanece 9d9808c e a suspensão de commits/push mantém-se.
