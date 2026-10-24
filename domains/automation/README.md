# Automação e contexto dos agentes

Este domínio contém a integração da CLI e instruções/preferências revistas dos
agentes globais (Codex/Claude e a skill/perfil da estação). O manifesto HOME seleciona ficheiros,
não exporta diretórios de sessões, providers, MCP, tokens ou memória privada.
Os projetos continuam a gerir os seus ambientes e workloads.

Consultar `paths --domain automation`, `inspect codex-context` e `coverage`.
As regras de estação têm uma fonte no Git e deployment normal para os destinos
selecionados. Alterar essas origens, rever plan HOME e aplicar só o âmbito revisto;
novas sessões carregam instruções, sessões abertas podem precisar de as reler.

O piloto [Ansible](../../automation/ansible/README.md) é automação do repositório,
sem outro estado desejado: consulta doctor, não gere destinos em concorrência.
O [LinuxToys](LINUXTOYS.md), instalado e nunca usado segundo o utilizador,
fica preservado manualmente: em 24-10 o utilizador cancelou a remoção.
Não é requisito de reinstalação nem recebe gestão dos recursos dos outros managers;
a decisão não alterou pacotes, fila offline ou registo privado de ações.
Timers observados não são adotados. Validação nos testes/gates e recuperação pelo
backup HOME; credenciais e hooks privados continuam sob gestão local separada.

A CLI global é um launcher regular em `~/.local/bin/sysworkspace`; o apontador
`~/.config/sysworkspace/repository` é renderizado a partir do checkout que a
instala, com modo 0600 e captura desativada. Não há cópia do motor Python fora do
Git nem fallback silencioso para outro checkout. A variável explícita
`SYSWORKSPACE_REPO` permite uma seleção temporária. Fonte, destinos e procedimento:
`inspect sysworkspace` e [registo da CLI](../../docs/OPERATIONS.md#registar-a-cli-na-conta).
O bootstrap e o motor usam /usr/bin/python3 -I, sem PYTHONPATH ou arranque do user
site; subprocessos dos gestores conservam contratos próprios. A captura de
proveniência Python lê metadados, sem importar as distribuições observadas.

Copilot e Gemini reutilizam a fonte revista de instruções globais; o manifesto
mapeia vários destinos para a mesma origem, evitando cópias independentes.

## Interação gráfica dos assistentes

`inspect pet-desktop`, `paths pet-desktop` e `dependencies pet-desktop` relacionam
a fonte [pet-desktop](home/.local/bin/pet-desktop), as instruções globais revistas
e os pacotes utilizados. `manage.py` instala o executável regular em
`~/.local/bin/pet-desktop`, através do mapeamento único em files.json. Não depende
da instalação de Coucou. A fonte veio do commit local 642d74b e coincidiu por
SHA-256 com o executável instalado em 21-10; essa constatação não prova quem o
instalou historicamente. A conciliação não o executou nem reinstalou.

Hyprland/hyprctl e systemd/loginctl fornecem janelas e estado da sessão; grim
captura a região visível; wtype fornece escrita; wlrctl, no grupo opcional
manutencao, fornece click/scroll. AT-SPI usa python3-gobject e depende do suporte
da aplicação. Não há serviço novo, polling ou captura recursiva. As ações exigem
sessão desbloqueada/ecrã ligado; um endereço de janela exato e verificações de
foco reduzem erros de alvo, mas não eliminam todas as corridas com o compositor.
Campos de password não são operados pela interface de acessibilidade.

Alterar a fonte no domínio e rever `manage.py plan --target .local/bin/pet-desktop`;
aplicar só esse alvo quando autorizado. Os backups/rollback/recover HOME mantêm
os caminhos legados e o contrato de metadados. Os testes em
[test_pet_desktop.py](../../tests/test_pet_desktop.py) usam mocks e diretórios
temporários: verificam limites de alvos, foco, argumentos literais, bloqueio de
sessão e capturas exclusivas 0600; não provam todas as aplicações. Capturas,
conteúdo acessível, tokens e estado de sessão permanecem privados, fora do Git.

`sysworkspace test` centraliza a pré-visualização dos ensaios do próprio projeto.
O [contentor](../../automation/testing/README.md) valida suite e restauro sem
serviços; a [VM Fedora](../../automation/testing/VM.md) prova aplicação real
limitada, reboots e recover. Só `--execute` inicia o ambiente. Nenhum assume
workloads externos ou usa credenciais/autenticação do anfitrião.

## Restante registo local do sysworkspace

app:sysworkspace-account preserva o restante namespace .config/sysworkspace,
sem o capturar ou duplicar o mapa de deployment. O registo repository conserva
repository_template, modo 0600 e capture=false; o launcher também mantém a
exclusão de captura. `plan --component sysworkspace --layer home --json` continua
a selecionar apenas esses dois ficheiros. O agrupamento de preservação não tem
targets próprios nem alarga apply/capture.

O [código/manifestos do projeto](https://github.com/PedroMglo/sysworkspace) são a
autoridade dos inputs suportados; a seleção SYSWORKSPACE_REPO e o checkout usado
efetivamente não são inferidos da existência do namespace. Consultar
[registo e recuperação da CLI](../../docs/OPERATIONS.md#registar-a-cli-na-conta)
para mudar o apontador com plano/backup/rollback HOME. Não copiar credenciais,
logs, memória .codex ou configuração de projetos. Os restantes estados continuam
locais; a decisão é administrativa e não prova criação, integridade ou instalação.
