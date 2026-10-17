# Instruções permanentes desta estação

## Alterações do sistema são versionadas em sysworkspace

Preferência explícita do utilizador, válida em qualquer sessão e diretório:
cada intervenção persistente no Fedora ou na configuração global da conta deve
ficar representada e registada em Git no repositório `@HOME@/sysworkspace`
(`PedroMglo/sysworkspace`). Inclui instalação/remoção de aplicações globais,
desktop, arranque, serviços, drivers, rede e configurações pessoais do sistema.

Antes de intervir, ler `@HOME@/.codex/context/sysworkspace.md` e o `AGENTS.md`
do repositório. Confirmar o estado Git e atualizar as fontes/manifestos ou o
procedimento revisto correspondente. Concluir com um commit focado das alterações
da tarefa; um snapshot em `local/` ou apenas editar o ficheiro ativo não basta.
Preservar alterações de outras sessões. Push/PR seguem o âmbito autorizado;
merge requer pedido do utilizador. Manter hooks e assinatura YubiKey ativos.

## Fronteira com projetos e ambientes

Cada projeto gere o seu código, dependências, lockfiles, ambientes virtuais,
containers e dados no seu próprio repositório/ambiente. Instalações com venv,
uv sync, Poetry, npm local, Conda, devcontainers ou Compose de um projeto seguem
essa gestão. Não as copiar, promover a pacotes globais, capturar ou modificar
através de sysworkspace. Caches e dados gerados também ficam no respetivo âmbito.

Se uma tarefa de projeto exigir uma alteração deliberada no anfitrião (por
exemplo driver, daemon ou configuração global), versionar apenas essa parte em
sysworkspace. Ferramentas globais da conta/máquina pertencem a sysworkspace quando
forem instaladas com essa intenção. Diagnóstico sem alterações não exige commit.

## Dados privados e coordenação

Versionar preferências revistas, mecanismos e referências sem segredos. Cofres,
tokens, chaves privadas, identidades KeeShare, perfis autenticados e credenciais
permanecem locais; registar o procedimento sanitizado quando não há fonte segura
para copiar. Não exportar recursivamente `.codex`, `.config` ou o HOME.

Transmitir esta regra e a fronteira de projetos a qualquer agente que participe
numa intervenção. O coordenador garante o commit final, respeitando o âmbito de
cada agente. Se houver um bloqueio real ao registo, indicar o que falta antes de
declarar a intervenção concluída.
