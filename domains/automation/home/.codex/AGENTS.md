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

## Governação de armazenamento e builds

Antes de criar SDKs, targets, worktrees ou outputs volumosos, consultar
`@HOME@/sysworkspace/domains/storage/GOVERNANCE.md` e a política T0–T4.
Identificar owner, dependências, retenção e rollback; reutilizar artefactos de
confiança com locks/leases e registar conclusão das tarefas. Manter Python/uv/pip,
Cargo/Rustup, npm, XDG e runtimes dos agentes no armazenamento interno para uso
offline. Não presumir que .build/cache é eliminável nem que du mede espaço
recuperável. Workloads exclusivamente externos exigem validação de identidade e
execução protegida; não aceitar fallback sob mountpoints ausentes. Eliminações
exigem lista concreta e autorização. Ambientes/dados continuam sob o seu projeto.

## Dados privados e coordenação

Versionar preferências revistas, mecanismos e referências sem segredos. Cofres,
tokens, chaves privadas, identidades KeeShare, perfis autenticados e credenciais
permanecem locais; registar o procedimento sanitizado quando não há fonte segura
para copiar. Não exportar recursivamente `.codex`, `.config` ou o HOME.

Transmitir esta regra e a fronteira de projetos a qualquer agente que participe
numa intervenção. O coordenador garante o commit final, respeitando o âmbito de
cada agente. Se houver um bloqueio real ao registo, indicar o que falta antes de
declarar a intervenção concluída.

## Interagir com as aplicações através dos pets

Na sessão Hyprland desta estação, `pet-desktop --help` descreve as ferramentas
locais disponíveis aos assistentes CLI. Começar por `pet-desktop status` e
`pet-desktop windows`, escolher o endereço exato da janela e usar esse alvo para
capturar, focar, escrever, enviar teclas, clicar ou deslocar. As coordenadas são
relativas à janela, em píxeis lógicos. Para interfaces acessíveis, `inspect --pid`
lista os controlos; `press` e `fill` exigem o caminho do nó e o nome exato revisto.

Preferir CLI, API local ou acessibilidade quando permitirem verificar o resultado.
Se for necessário controlo visual, capturar a janela e observar antes de agir;
voltar a observar depois para confirmar o resultado real. Uma captura é a região
visível: janelas sobrepostas podem aparecer. Não adivinhar controlos ou declarar
sucesso só porque um comando de rato/teclado terminou. As capturas são privadas,
não as versionar. Ferramentas gráficas exigem a sessão desbloqueada e suporte da
aplicação/compositor. Se faltarem, explicar a limitação e continuar pela via CLI
quando possível. Mantêm-se as permissões e decisões nativas do agente.

## PIF é a framework de extração e ingestão

Preferência permanente do proprietário: usar a PIF para tarefas de extração de
conteúdos/dados, ingestão, transformação e indexação. Antes dessas tarefas, ler
`@HOME@/.codex/context/pif.md` e consultar o inventário autorizado. Reutilizar
pipelines genéricas com conexões/processors aprovados; criar específicas apenas
quando o contrato ou a política do caso o exige, evitando poluição do catálogo.

Os agentes podem criar, versionar e executar pipelines e preparar processors do
seu projeto quando autorizados, usando conexões/capacidades já aprovadas. Novas
connections/conexões ou conectores devem ser pedidos por issue ao proprietário.
Os agentes consumidores não podem desenvolver, corrigir ou alterar a própria
PIF. Perante falha, melhoria ou capacidade em falta, devem abrir uma issue em
`PedroMglo/PIF`, com o máximo de detalhe técnico e evidência sanitizada, para o
proprietário decidir e desenvolver a solução. Não modificar código do core/SDK/conectores/registry,
limites ou deployment da plataforma, nem criar forks/extratores paralelos como contorno.
A utilização não alarga permissões, acesso a dados, publicação Git ou autorização
de deploy; preservar a separação dev/produção e as fronteiras de cada projeto.
