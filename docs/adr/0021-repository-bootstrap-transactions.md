# ADR 0021 — Bootstrap de repositórios no motor transacional existente

Estado: aceite para implementação; sem aplicação de repositórios à estação.

## Problema e alternativas

packages.py copiava fontes/chaves por sudo install antes de DNF. A comparação de
ficheiros existentes recusava bytes diferentes, mas não oferecia o journal,
exclusão e recuperação já existentes em system_root.py; podia ainda ler tipos
indevidos ou criar alguns ficheiros antes de encontrar um conflito posterior.
RPMs de bootstrap também podem atualizar as suas definições de repositório.
A associação do ficheiro Proton ao RPM instalado confirmou esse âmbito distinto.

Manter cópias isoladas exigiria duplicar o protocolo de falhas/recuperação.
O módulo [Ansible yum_repository](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/yum_repository_module.html)
oferece check/diff e escritas atómicas; a adoção aqui exigiria transferir a autoridade
dos ficheiros e integrar os nossos locks/journals. A sua edição também pode remover
comentários. Não é uma vantagem suficiente para acrescentar outro escritor nesta
responsabilidade já coberta. Ansible mantém o papel previsto para lacunas próprias.

## Decisão e organização

Manter as fontes em domains/packages e seleção em packages.json. O adaptador
scripts/workstation_core/repository_bootstrap.py converte o plano já existente num
payload privado para o helper privilegiado. packages.py continua a orquestrar
pré-requisitos, downloads e DNF, conservando a API Python plan e flags existentes.
O catálogo deriva install_policy, transaction_manager e âmbito desse contrato,
sem lista duplicada de destinos ou promoção de RPMs observados a requisitos.

O root aceita create-or-verify apenas para repos/chaves, com root:root 0644,
tamanho limitado e sem ações/mistura de ficheiros de substituição. Valida todos
antes da publicação e volta a verificar no início da transação. Ficheiros idênticos
não são substituídos; diferenças bloqueiam. Ficheiros ausentes são publicados por
hardlink exclusivo do inode preparado no mesmo diretório, seguido da remoção do
nome temporário. [Interface os.link](https://docs.python.org/3/library/os.html#os.link).
Restorecon tem de passar. Não há fallback para substituir um destino concorrente.

A identidade/publicação e o staging próprio ficam no journal antes da reclamação
do nome. Recover pode distinguir uma criação própria de outra criação com bytes
iguais, limpar o staging e preservar substituições vendor, mesmo com force. Esta
propriedade não converte o bootstrap em gestor de atualizações RPM ou de credenciais.

RPM Fusion usa links públicos cujo destino é um irmão regular 2020. Recusá-los
indiscriminadamente quebraria a instalação de pacotes da estação. A autoridade
repository_key_links em packages.json aceita só os dois nomes relativos revistos,
com owner/modo/hash do irmão verificados e diretórios root não graváveis por outros.
O leitor abre o irmão por caminho independente nofollow, sem seguir o link nem
aceitar cadeias. O gestor preserva esses aliases e nunca os cria; quando ausente,
instala a fonte regular. Drift usa o mesmo leitor do helper em modo biblioteca,
sem subprocessos privilegiados, e conserva o tipo observado na consulta.

## Migração e compatibilidade

Não há movimentação de fontes, destinos Linux, locks, backups ou estado legado.
O lock e journal são os mesmos de system.py; uma operação interrompida bloqueia
também o bootstrap. O novo journal version=3 exige este helper atualizado; não
usar versões antigas para o recuperar. Journals normais version=2 conservam o
contrato anterior e a leitura/recuperação existentes. A mudança só é usada pela
delegação de repositórios; não muda os payloads normais do manifesto system.

Plan normal passa a mostrar o bootstrap transacional e os seus limites; não
executa preflight nem promete diferenças efetivas. O preview JSON do coordenador
continua a listar comandos sem execução. Referências repetidas ao mesmo repo
em vários grupos geram uma única entrada. Não há novo requisito de instalação.

## Validação, recuperação e limites

[Operação](../../domains/packages/REPOSITORIES.md) e [recuperação](../RECOVERY.md).
Os testes exercitam ficheiros reais em raízes temporárias, publicação exclusiva,
falha de contexto, conflitos, edição/substituição posterior, falhas/interrupções e
recuperação de processos terminados sem cleanup. A [prova VM](../../domains/packages/VALIDATION.md)
complementa-os: três boots, root/SELinux, 12 fontes reais, idempotência, rollback,
staging recuperado e publicação independente preservada. Não comprova power loss,
ACLs/xattrs gerais, todos os filesystems ou efeitos de DNF/scriptlets.

Uma falha do bootstrap impede downloads/DNF. Uma falha posterior de DNF não desfaz
automaticamente o bootstrap: RPM/scriptlets/dados têm recuperação própria, e um
provider pode entretanto ter substituído o ficheiro. Não há transação global.
