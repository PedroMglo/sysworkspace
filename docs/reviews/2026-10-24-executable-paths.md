# Localizações observadas de executáveis — 24-10-2026

O critério P1 de localizar ficheiros tinha uma falha concreta: paths
binary:cloud-upload devolvia todas as listas vazias apesar de já existir uma
observação publicada da entrada da conta. A correção projeta esses metadados
em observed_executables, separado das fontes geridas. Reutiliza o catálogo e
o mapa de seis raízes em executable_catalog; não introduz scanner, gestor,
inventário paralelo ou adoção automática. [Consulta e limites](../OPERATIONS.md#localizar-executáveis-observados).

## Contrato de consulta

Cada referência identifica recurso, domínio, gestor atual, localização, anchor,
target, data e origem da observação. source=null, deployment=false e
native_path_verified=false distinguem referência datada de ficheiro desejado
ou presença atual. Em HOME, target é relativo à conta; nas raízes do sistema,
é absoluto. Não se resolve o HOME desta máquina ou de uma reconstrução futura.

O snapshot de metadados permite mostrar regular, symlink ou non-program-entry,
execute_bits, provider_status e as categorias de target/alias já publicadas.
Não se mostra o destino privado de links nem se segue esse destino. A associação
de provider continua disponível no inspect/binary; os paths não a promovem
a gestor, intenção de instalação ou prova de integridade.

Todas as localizações presentes na captura selecionada são preservadas, incluindo
directory_alias_of. Não se escolhe um executável pela ordem de PATH nem se contam
aliases como instalações físicas independentes. A ausência numa raiz não é um
path presente e não prova ausência no resto da máquina. Sem snapshot de metadados,
os nomes antigos podem indicar a localização com tipo desconhecido, sem permissão
executável inferida. Capturas não se misturam para preencher ausências.

Os 291 registos projetados vêm das observações existentes, com datas próprias.
Não se renovaram essas datas ou leram conteúdos para produzir a consulta. As
fontes, links, request_sources, membros do catálogo, planos e perfis mantêm
os contratos anteriores. Filtrar por domínio ou recurso restringe também a lista
nova; o perfil não altera localizações observadas da conta.

## Validação

A árvore 441cba2238d2050a85e337629837e08bea03b663 passou:

- Oito testes novos: helper sem fonte e sem backend, seleção de plano preservada,
  seis raízes e aliases, links sem exposição de targets privados, metadados antigos
  desconhecidos, ausência explícita, entradas não observadas, filtros/perfil e CLI.
- Suite nativa: 1688 testes em 156,373 s, sem dispensas. Fedora 44 isolado:
  1688 testes em 113,997 s, com as mesmas 30 dispensas desse ambiente; restauro
  HOME, idempotência, rollback e construção dos 34 payloads sem aplicação system.
- check.py, Ruff nos ficheiros alterados, política de segurança, Gitleaks do
  índice/histórico, Bandit, Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,3795 s e diff mediano 0,0633 s, dentro do contrato.
- CLI global chamada de /tmp com SYSWORKSPACE_REPO explícito: confirmou a worktree,
  o path da conta, a data antiga e ausência de fonte/deployment/verificação nativa.

O catálogo conserva 2471 recursos/2209 relações e 36 revisões reportadas/35 após
excluir Coucou. Localizar um ficheiro não encerra a sua revisão de responsabilidade.
Não se alteraram manifestos, observações, configuração nativa, workloads, journals,
locks ou formatos de planos. Os campos JSON são aditivos; reverter código e
documentação retira esta projeção, sem operação nativa a desfazer.

Depois da árvore testada acrescentaram-se apenas este relatório e a entrada
de validação. Os logs e relatórios executable-paths-* ficam em local/. P1/P2,
decisão PAM, LinuxToys adiado e entrega Git continuam abertos. HEAD permanece
9d9808c e commits/publicação continuam suspensos.
