# ADR 0002 — Todas as fontes geridas por domínio, destinos Linux explícitos

Estado: implementado no Git; complementa ADR 0001. 20-10-2026.

A primeira entrega só migrou a rede. Isso não completava a adenda: a maior parte
das fontes continuava organizada por destino e vários consumidores presumiam um
HOME físico no checkout. A arquitetura D mantém-se, mas deixa de ser uma exceção
para networking. Todas as fontes selecionadas são agrupadas por responsabilidade.

## Organização efetiva

`domains/{system,networking,security,services,packages,containers,storage,hardware,
desktop,development,automation}/` reúne fontes e guias. Não se criam subdiretórios
vazios obrigatórios: HOME usa `home/`, configuração privilegiada `files/`, perfis
ficam em `profiles/PERFIL/home/` dentro do domínio, SELinux tem `selinux/`, e o
software tem `repos/`, `optional-repos/` e `keys/` no domínio packages.

Os manifestos centrais permanecem contratos únicos e transversais. Cada entrada
HOME/sistema declara `domain`, `source`, destino e metadados; variantes têm um
mapa `profiles`. O manifesto packages declara os três diretórios de fontes. Estes
campos são autoritativos; não existe uma segunda lista de conteúdos em Ansible.
`workstation_core.sources` resolve e valida caminhos relativos ao checkout, sem
seguir pais/folhas symlink, e recusa estado local/caches como fonte de instalação.

As origens mudam; os destinos não. `/etc`, XDG, PAM, unidades e arquivos de estado
continuam nos caminhos exigidos pelo Linux. Não há links privilegiados para o
checkout nem dependência do seu local para iniciar a máquina. Nenhuma configuração
ativa é aplicada nesta migração. Journals, backups e locks legados não mudam.

## Migração e consumidores

204 ficheiros foram movidos nesta continuação; os 11 de rede já estavam no domínio.
São 212 origens principais e três variantes portáteis. Gestores, testes, hooks,
receitas e referências foram atualizados. Os testes resolvem alvos pelo manifesto, e não por literais da árvore física.
O desktop-doctor recebe um argumento
opcional com fontes explícitas para o gestor de pacotes; a consulta da sessão
instalada continua a ler HOME da mesma forma. É a única alteração funcional num
script de deployment nesta migração, identificada na fixture e testada. O contexto
Codex também atualiza referências de documentação, sem aplicação à sessão.

O fallback dos manifestos antigos permanece no resolvedor para compatibilidade;
não existem fontes ativas nesse layout no Git atual. `paths --domain DOMÍNIO`
mostra o mapa real e `coverage` verifica a cobertura. O worktree de desenvolvimento
fica sob `local/worktrees/`, não depende de `/tmp`; outro clone pode ficar noutro
caminho, como prova o teste de restauro com checkout arbitrário.

## Validação e recuperação

A fixture anterior comprova conteúdo e contrato dos payloads HOME (original e
portable), symlinks e todos os ficheiros privilegiados; a exceção funcional do
scanner de comandos é explícita. Um teste copia só fontes declaradas para outro
checkout temporário e executa restauro, segunda aplicação e rollback sem iniciar
scripts, serviços ou aplicações capturadas. Os validadores de segredos/repos RPM
e ShellCheck acompanham os novos caminhos; testes antigos continuam a correr.

Para reverter a organização, reverter fontes, manifestos e consumidores em conjunto.
As transações antigas guardam destinos e backups, e não precisam das origens antigas
para recuperar. Não correr apply para confirmar uma simples mudança de pasta.

A adoção de todo o Fedora continua separada da migração: `coverage` mostra recursos
sem responsável revisto, verificações indisponíveis e relações ainda não resolvidas.
Fontes reorganizadas não transformam observações em estado desejado.
