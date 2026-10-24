# Zram: consulta integrada e revisão de inputs — 24-10-2026

O componente externo zram e o [guia do domínio](../../domains/hardware/ZRAM.md)
reúnem duas referências de unidades e onze localizações convencionais. inspect,
paths e dependencies funcionam com as interfaces existentes, sem novo scanner,
writer ou configuração desejada. As fontes continuam nos domínios; os inputs
nativos mantêm os caminhos exigidos pelas aplicações. O catálogo passa a
2468 recursos/2206 relações, com as mesmas 40 revisões reportadas/39 após excluir
Coucou. Localizar inputs candidatos não encerra a revisão de valores ou intenção.

## Diagnóstico e responsabilidade

A leitura nativa de oito caminhos explícitos encontrou ficheiros regulares em
/usr/lib/systemd/zram-generator.conf e /etc/systemd/zram-generator.conf. Os outros
dois ficheiros principais e os quatro diretórios de drop-ins estavam ausentes
nessa leitura. Não houve recolha recursiva, parser ou execução do generator.
O ficheiro vendor associa-se a zram-generator-defaults; o SHA-256 coincide com
o cabeçalho RPM local. O texto do input administrativo não foi lido/capturado.
Assinatura, histórico, política carregada e efeitos de memória/swap conservam
revisão própria. A observação SourcePath=not-reported continua sem um input
atribuído: não foram inventadas relações generated-from para os candidatos.

A allowlist de boot aceita agora systemd.zram sem valor e os literais 0/1.
Valores desconhecidos permanecem omitidos; duplicados conservam as ocorrências,
sem inferência de precedência ou política efetiva. A leitura selecionada de
/proc/cmdline não encontrou essa opção, sem concluir ausência de zram/defaults.
Os testes verificam também a omissão de valores privados e opções de nomes
semelhantes. Não há setter, reconciliação ou reinício associado à consulta.

A consulta paths mostra onze referências externas e zero ficheiros para
deployment. plan --layer home --component zram recusa a seleção por não haver
alvos HOME declarados. A publicação de um componente consultável não autoriza
aplicar um pacote, input ou unidade. O guia explica a preparação de alteração,
backup e recuperação, separando reposição de ficheiros dos efeitos na memória.
Não houve swapoff, mkswap, escrita sysfs, restart, reload ou reboot na estação.

## Regressão encontrada e corrigida

A árvore inicial 131415744a361b28a779f061c1a51015baefb2a6 falhou 13 testes nos
dois ambientes. O componente referenciava diretamente um generator e um pacote
que só existiam com os snapshots correspondentes. Sem observações, isso criava
endpoints inexistentes. Retiraram-se essas duas referências do componente;
proveniência e generator mantêm as relações derivadas quando há evidência.
As duas referências convencionais de unidades usam o contrato de consulta
simbólica já existente. Não se fabricaram pacotes ou generators para resolver
a falha, nem se enfraqueceram testes/validadores ou os checks de desconhecidos.

## Validação da correção

A árvore 936731c8d65d3e42e7ab0ef813389a2b7cd8b74e passou:

- 136 testes dirigidos de boot, catálogo, geração, observações RPM, fontes
  externas e políticas de aplicações, incluindo os cenários que tinham falhado.
- Suite nativa: 1661 testes em 153,151 s, sem dispensas; Fedora isolado:
  1661 testes em 109,264 s, com as 30 dispensas próprias desse ambiente.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck, pelos mecanismos existentes.
- Benchmark: restauro mediano 2,3880 s e diff mediano 0,0636 s, mantendo o contrato.
- 1134 caminhos locais em links Markdown antes deste relatório; não é validação
  de anchors ou URLs externas. Consultas CLI e recusa do plano foram verificadas.

Os relatórios zram-component-* e a baseline sanitizada de metadados permanecem
privados em local/. Depois da árvore testada acrescentaram-se apenas este
relatório e a entrada de validação. SSH local mantém o seu guia e os limites
anteriores; as duas revisões de inputs gerados zram/SSH continuam abertas.
P1/P2, decisão PAM, LinuxToys adiado e entrega Git ainda não estão concluídos.
HEAD continua 9d9808c, com commits/publicação suspensos e sem alterações
persistentes de configuração no anfitrião.
