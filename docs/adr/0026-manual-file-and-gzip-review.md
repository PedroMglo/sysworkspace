# ADR 0026 — Rever ficheiros e tar.gz manuais sem os instalar

Estado: aceite em 24-10-2026.

## Problema e alternativas

O AppImage Bruno e o executável Lazydocker têm correspondência com candidatos
públicos, mas prepare só suportava revisão RPM/tar.zst e um instalador específico
de prefixo manual. Acrescentar instaladores, get_url concorrente com os gestores
ou pôr os programas no Git confundiria observação, candidato e estado desejado.
Comandos sha256sum avulsos não dão a mesma validação de inputs/registo e saída
JSON já usada pela CLI.

## Decisão

Reutilizar contratos e snapshots privados: file-artifact-review verifica tamanho/
SHA256 do ficheiro completo e remove o temporário, sem parser ou execução.
archive-artifact-review aceita também tar.gz e seleciona GNU tar/gzip no sandbox
existente. Mantêm-se 512 MiB para ficheiros, 2 GiB para arquivos, 128 MiB por membro
e os limites de tempo/CPU/memória/saída. O gzip do anfitrião é pré-requisito validado;
não se acrescentam bibliotecas Python, downloads ou instalação automática de ferramentas.

Centralizar a validação do registo único da receita para os três leitores
standalone, preservando caminhos/flags RPM e archive. A validação comum recusa
schema booleano. As receitas vivem nos domínios das aplicações, com URL/tamanho/
hash fixos; nenhuma declara instalação. Preservação das entradas e estado privado
mantém as fontes anteriores, separadas dos candidatos.

Reutilizar o componente Bruno e manter inspect bruno. Usar a nova aplicação/vista
lazydocker-native para preservar inspect lazydocker como consulta do recurso-nome.
A preparação não amplia alvos HOME/system, writers, runtimes ou workloads.

Referências binary explícitas dos componentes também têm de sobreviver à falta
de observações. O catálogo cria só o nome consultável, com query_reference,
origin em catalog.json e estado unknown, sem paths, provider ou preservação
comprovados. Isso permite adicionar uma consulta sem fabricar um snapshot.
A vista Lazydocker referencia a política local por relação consultiva, sem
depender da existência de uma linha observed-config ou tomar posse do grupo inteiro.

## Compatibilidade, migração e recuperação

Leitores anteriores não suportam os contratos novos: o tar.gz é recusado e o modo
file não fornece preparação. Atualizar código, receitas e registos em conjunto.
Para downgrade, reverter as receitas/registos novos juntamente com o código;
não carregar esses dados num leitor antigo. RPM/tar.zst e o fluxo de prefixo
anterior continuam suportados. Não mudam caminhos Linux, privilégios, journals,
backups ou locks legados.

Reverter a capacidade remove revisão consultiva; não instala/desinstala ou recupera
programas. Recuperação nativa exige plano, backup e compatibilidade da aplicação/dados.
Fingerprints não autenticam publisher, instalador ou comportamento. O download
Bruno terminou em timeout duas vezes; os bytes nativos coincidentes validam o
leitor, sem provar disponibilidade remota. O arquivo Lazydocker foi descarregado
e validado; nenhum dos programas foi executado.
