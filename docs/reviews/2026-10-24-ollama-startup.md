# Ollama: intenção de arranque e recuperação — 24-10-2026

O utilizador escolheu arranque automático do servidor, depois de distinguir
servidor disponível de modelos carregados por pedidos. O grupo opt-in
ollama-startup de system.json declara só enable persistente, com requires_unit.
O gestor system continua único; não há nova lógica privilegiada ou writer Ansible.
[Operação, pré-requisitos e limites](../../domains/services/OLLAMA.md#arranque-automático-escolhido-para-reconstrução).

O fragmento base permanece file-only em ollama-service; a afinação e o seu
try-restart ficam em ollama. Os treze grupos anteriores, os seus ficheiros/defaults
e payloads mantêm os contratos anteriores. O novo grupo não instala runtime,
conta ou modelos, não faz start/restart nem pré-carrega modelos. O catálogo deriva
enable/gestor da mesma declaração, mantendo instalador histórico, overrides,
execução e todos os pedidos não verificados. O pedido histórico da Stack continua
consultivo; os projetos ignorados não foram consultados, adotados ou alterados.

## Prova e limites

O run 5309a84723d24749b51245339d0ae142 passou três boots/dois reboots na árvore
00db50d08fb0153bd03be49eb85b29b35de2643e, sempre com SELinux enforcing. Usa o
payload real e uma unidade própria que executa sleep com rede/dispositivos privados.
Não instala/executa Ollama ou modelos. Provou link persistente, ausência de start
imediato, idempotência, rollback e interrupção após o enable nativo.

O boot seguinte iniciou o consumidor sintético; o journal interrompido bloqueou
novo apply até recover. Recover retirou enablement sem parar o consumidor já
iniciado; o fixture parou apenas esse processo próprio. O terceiro boot confirmou
disabled/inactive e permitiu remover o ficheiro próprio conferido. QEMU terminou,
imagem original intacta e credenciais temporárias removidas. A prova não certifica
o daemon real, bibliotecas/GPU, modelos, todos os clientes ou a política do host.
As provas anteriores de bundle/API e dos grupos base/afinação conservam os seus
hashes e âmbitos; não se apresentam como novamente executadas.

A árvore dfc64a78575a0d278021bfe1914caea2a0e59a4c passou 114 testes dirigidos,
incluindo seis novos, 1831 nativos em 206,690 s sem dispensas e 1831 no Fedora 44
isolado em 159,684 s com as mesmas 30 dispensas/35 payloads. check.py, Ruff estrito
dos nove Python alterados e scanners dos gates passaram. Benchmark restore
mediano 2,5707 s/diff 0,0646 s, dentro do contrato.

O primeiro ensaio completo encontrou uma expectativa antiga que confundia o grupo
base sem ativação com a ausência de uma política global. O fixture passou a omitir
só a nova ação para continuar a provar esse contrato negativo; os seis testes novos
provam a intenção positiva e a sua retirada. Ambos os resultados falhados ficaram
privados e as suites completas foram repetidas com sucesso, sem remover controlos.
Entre a VM e a árvore final só mudou esse fixture; helpers e manifestos são iguais.

A CLI global em /tmp mostrou fonte/owner/enable e preview da seleção. O plano nativo
do grupo encontrou enabled, e dry-run mostrou apenas o payload, sem preflight root
ou ações. A leitura selecionada anterior encontrou enabled/active/running, sem
consultar API/modelos. Não se atribui esse estado a esta intervenção.

## Compatibilidade e fecho da revisão

O grupo usa campos e payload versão 2 já existentes; nenhum schema de journal,
helper, backup, lock ou path de recuperação mudou. Reverter enablement não para
consumidores e não recupera modelos/dados. Retirar a intenção reabre só a revisão
da ativação, mantendo as fontes e fronteiras de projetos. Não houve aplicação nativa.

São 2493 recursos/2265 relações e 253 referências/250 fontes. A fila bruta conserva
apenas Coucou, excluído pelo utilizador; não há outra revisão nesta baseline.
Das dezasseis originais, catorze têm decisões concluídas nos âmbitos documentados
e duas exclusão atual. Isto satisfaz o conjunto condicional de revisão, sem provar
reconstrução integral ou concluir P1/P2. Só documentação de evidência após a árvore
testada; resultados ollama-startup-* ficam privados em local/.
