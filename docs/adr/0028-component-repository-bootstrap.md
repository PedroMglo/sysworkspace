# ADR 0028 — Bootstrap de repositórios junto do componente

Estado: aceite em 24-10-2026; aplicação no anfitrião não faz parte desta migração.

## Problema e alternativas

ChatGPT tem repo e chave fornecidos pelo seu RPM. Colocar a chave no diretório
legado keys faria todos os planos de pacotes copiá-la, mesmo sem selecionar a
aplicação. Duplicar os ficheiros em Ansible ou num instalador novo criaria outro
writer; aumentar o limite do revisor de artefactos para acomodar um RPM em cache
não resolveria a origem de download nem a gestão do provider.

Compararam-se uma quarta árvore global optional-keys e uma declaração explícita
por componente. A declaração permite co-localizar repo/chaves no domínio funcional,
evita impor outro diretório comum e mantém os três diretórios antigos inalterados.
DNF/RPM conserva instalação, versões, dependências e updates. O motor system já
fornece publicação create-or-verify, lock, journal, backups e recuperação; é mantido.

## Contrato

repository_sources em manifests/packages.json associa um filename .repo a source
e a um mapa de nomes de chaves/source. O grupo referencia o filename em repos.
O destino Linux é derivado exclusivamente do tipo e basename: /etc/yum.repos.d
ou /etc/pki/rpm-gpg. As fontes regulares ficam dentro de domains/ ou packages/,
sem aliases simbólicos, travessias, paths absolutos, duplicação dos diretórios
legados ou fontes distintas para a mesma chave. Cada repo tem pelo menos um grupo.
Fontes respeitam o limite de 1 MiB do bootstrap. Não há fetch, importação de chaves,
leitura dos destinos ou execução de código na resolução destas declarações.

Só selecionar um grupo que referencia o repo acrescenta as suas chaves ao plano.
Partilhas do mesmo source são deduplicadas. Catálogo, domínios e relações
bootstrap-key derivam dessa mesma declaração; não há outra lista de ficheiros.
O gestor continua a recusar diferenças existentes em vez de repor uma cópia antiga
sobre updates vendor. O Git define a expectativa de bootstrap; RPM/DNF gere o
provider após instalação. Ansible não escreve nestes alvos.

A declaração posterior de um pacote conserva a observação histórica e o alias
observed-package:NOME. A classificação datada não se torna uma prova de presença,
origem ou integridade, nem substitui a política desejada condicional.

## Migração, compatibilidade e limites

Os 25 planos de grupos antigos foram comparados em modos normal/locked, bem como
as seleções default/--todos: não mudam. Não se alteram system.py, system_root.py,
source/path helpers comuns, versões de transações ou paths de locks/recuperação.
O novo produtor emite o mesmo bootstrap schema=3 sem ações. Código/dados devem
ser atualizados juntos. O leitor anterior não conhece o source de componente;
a seleção nova falha por source legado ausente antes de devolver comandos ou
escrever. Não adicionar uma segunda cópia no caminho antigo como compatibilidade.

O grupo ChatGPT é manual e opt-in. O seu repo/chave reproduzem a confiança nativa
revista, não uma autenticação independente da autoridade oficial. Não importam
confiança no anfitrião por serem versionados. Instalação, scriptlets, rede, estado
privado e recuperação de pacotes são operações DNF distintas e exigem plano.
O limite 512 MiB dos revisores e os controlos de assinatura/gpgcheck não mudam.
[Procedimento e estado dos artefactos](../../domains/development/CHATGPT-DESKTOP.md).
