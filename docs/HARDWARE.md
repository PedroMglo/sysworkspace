# Perfis e periféricos

| Elemento original | Comportamento |
| --- | --- |
| AOC AG456UCZD | 3440×1440, 240 Hz, escala 1; perfil externo em 0×0 |
| Samsung ATNA33AA08-0 | 2880×1800, escala 2; desativado no perfil externo |
| AMD integrada + NVIDIA dedicada | Drivers existentes; sem forçar GPU globalmente |
| Teclado PT/US | Atalhos de workspace usam códigos físicos |
| Touch/stylus ELAN | Associados a eDP-1 no perfil original |
| MX Master 4 / MX Keys S | OpenLogi 0.8.3; bindings preservados por identificador |

Os conectores DP mudam ao ligar a dock. As regras usam descrição do monitor.
A configuração original verifica os conectores DRM e recupera o painel quando
não há saída externa. Perfis guardados no DMS: externo, portátil, estendido,
espelho e gaming. Ter um perfil guardado não prova que todos foram testados.

`portable` evita desativar saídas ou mapear touch a partir destes identificadores.
Na mesma máquina, usar `original`. Noutro conjunto de periféricos, emparelhar
normalmente e recriar as ações em OpenLogi; o repositório não contém chaves Bluetooth.

O menu `openlogi-action-ring` é floating 360×360, colocado junto ao cursor,
limitado ao monitor e sem alterar tiles. Este tamanho corresponde a OpenLogi
0.8.3; rever após atualização. Não há mouse binds para os botões laterais.

`nvidia-run` reutiliza o offload fornecido por switcherooctl quando disponível.
Não instala drivers, não altera boot/kernel e não configura workloads CUDA.
`performance-run` pede um perfil temporário; não muda o perfil base ao instalar.
