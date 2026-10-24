# Entrada externa tesy-ssd

HOME/.local/bin/tesy-ssd é uma entrada simbólica da conta observada na baseline.
Uma leitura limitada de 24-10 confirmou o tipo/owner e o texto literal sob /mnt,
sem seguir, abrir, enumerar ou executar o destino. A finalidade continua
desconhecida; o nome não prova que seja uma ferramenta de teste de discos.

## Responsabilidade e consulta

```sh
sysworkspace inspect external-ssd-entry --json
sysworkspace paths external-ssd-entry --json
sysworkspace inspect binary:tesy-ssd --json
```

Estas consultas são offline. O recurso conserva OBSERVED, manager=none e nenhuma
instalação desejada. capture-policy.json declara preservação manual apenas do
link publicado em account-local-bin, com destino external-uninspected. Não é
um provider, requisito global, backup do destino ou declaração de montagem.
Outro tipo/local ou falta de metadados mantém essa parte da revisão aberta.

O [layout Linux](https://www.freedesktop.org/software/systemd/man/latest/file-hierarchy.html)
e o [contrato de links](https://www.gnu.org/software/coreutils/manual/html_node/ln-invocation.html)
explicam a separação entre entrada e destino. Não autenticam esta instalação.
Não se atribuem creator/projeto, consumidores, permissões do destino ou intenção
de reconstrução por existir um link. As referências storage do catálogo não
criam uma dependência do grupo optional-ssd ou de qualquer dispositivo físico.

## Alterar, validar e recuperar

Conservar a entrada atual enquanto a finalidade/consumidores não forem revistos.
Antes de a alterar, rever lstat/readlink do caminho exato e guardar o texto,
owner e identificação do backup num local privado. Não usar resolve, stat do
destino, cópia recursiva, execução ou mount como forma de inventariar este link.
O snapshot selecionado ficou privadamente em local/tesy-ssd-link-readonly-20261024.json,
0600. Contém só metadados da entrada, sem os dados ou programa externos.

Noutro Fedora, levar o backup separadamente e confirmar os consumidores,
armazenamento e destino apropriados antes de optar por recriar o link. Não
copiar o path de outro disco automaticamente. Este repo não tem apply para essa
entrada: a recuperação é manual, exige validar a ausência/tipo do destino local
e preservar qualquer entrada concorrente. Retirar a política reabre só a revisão;
não remove, recria ou muda o link nativo.

O texto literal permite recuperar uma referência, não o seu destino. Não foram
provados disponibilidade, integridade, permissões, funcionamento, criador
histórico, dados ou recuperação funcional. Não há execução de workloads ou
transferência de responsabilidade de projetos para sysworkspace.
