# Validação

## Organização física do checkout e registo global — 24-10-2026

A [migração local](reviews/2026-10-24-local-organization.md) foi aplicada: branch
da entrega e onze domínios no caminho principal, CLI registada para esse checkout,
seis mudanças preparadas preservadas com a mesma árvore/bytes/modos noutra
worktree e nove caches antigos guardados sem leitura dos conteúdos ou apagamento.
Quatro provas em repositórios Git descartáveis passaram migração/rollback,
bloqueio por edição posterior, recuperação após retirada das mudanças e novo
ficheiro preparado. Não se alteraram hooks ou configuração Git global reais.

O comando de regeneração anunciado pelo helper atalhos ainda referia home/ e
falhou com exit2 no novo checkout. A correção limita-se ao comando documentado;
o teste executa os argv sem shell/redirecionamento e passou depois. Nove testes
de atalhos, cinco de layout e Ruff dos dois Python alterados passaram; o guard
de preservação conserva o before histórico e uma única alteração revista.
O helper foi publicado seletivamente pelo gestor HOME; não se geraram dados
DMS/atalhos na sessão. O registo da CLI e o helper têm backups independentes,
segunda aplicação sem mudanças e preflights de rollback aprovados.

Após a migração: 144 HOME conformes, 31 system relidos conformes/quatro com prova
protegida anterior explícita, 30 unidades sem recarga pendente, 12 verificadores ok,
zero correções propostas nos 23 tipos e doctor válido fora do checkout. Nenhum
serviço ou política de rede/autenticação foi renovado por esta continuação. O
venv security foi reconciliado com o lock existente e pip check passou; não houve
instalações Python globais ou mudança do cache externo indisponível.

A árvore preparada dcae221d3e58b31a422fc41901b1ca47c50bb730 passou 1835 testes
nativos (194,490 s, sem dispensas) e 1835 no Fedora 44 isolado (163,188 s,
33 dispensas). Scanners e auditoria estrita dos dois locks passaram. O benchmark
nativo, após os ensaios concorrentes, mediu restore=1,6901 s/28,0 MiB e
diff=0,0645 s/34,6 MiB, dentro dos tetos existentes. Os resultados, logs e árvore
ficam nos registos privados da migração. Só estas notas documentais foram
acrescentadas após congelar o código testado.

O utilizador suspendeu novos commits durante esta continuação. O plano 4741247
já estava assinado localmente antes da suspensão; a correção/registo final ficam
preparados e não publicados. A máquina está alterada com backups, e o registo Git
final permanece pendente por essa instrução. Os checks remotos de b57f720 não
validam automaticamente esta proposta local; publicação/CI posteriores continuam
a exigir os hooks e a assinatura normais.

## Adoção final seletiva e fecho P2 — 24-10-2026

A [adoção nativa](reviews/2026-10-24-native-adoption.md) terminou: 144 alvos HOME
selecionados, um comentário Kitty alterado, segunda aplicação sem alterações e
preflight de rollback aprovado. O payload system selecionou só três ficheiros
e daemon-reload: PAM greetd e unidade Ollama com aprovação específica, mais a
remoção da repetição sysctl sem alterar valores persistentes/kernel. O journal
terminou done, com backup; MainPID Ollama=1411 permaneceu active/running e os
escalares kernel 20/100 foram preservados. Sem restart, logout ou alterações aos
dados/inscrições e componentes excluídos.

O mesmo payload passou aplicação/idempotência/rollback, falha após publicação
e recover após corte em raízes temporárias, com comandos simulados. O preflight
nativo da unidade em Bubblewrap passou separadamente. A primeira invocação
privilegiada parou antes de escrever por uma comparação de modo em formatos
diferentes; a correção do invocador local preservou o helper e os três snapshots.
A consulta passiva inicial de labels usou HOME relativo ao checkout; a repetição
com caminhos absolutos passou. Resultados falhados e corretos foram preservados.

Após a adoção: 31 ficheiros system relidos conformes, quatro protegidos com prova
autenticada anterior explicitamente datada, seis intenções de ativação conformes,
30 unidades sem recarga pendente, 12 verificadores ok, authselect check válido,
SELinux Enforcing e zero mudanças propostas nos 23 tipos. Doctor não reporta
recuperação pendente nos históricos legíveis. Dois defeitos confirmados resolvidos
no [fecho P2](reviews/2026-10-24-final-configuration-review.md#fecho-p2-no-âmbito-auditado);
dock física separada e não bloqueante, por decisão do utilizador.

Os 53 testes dirigidos de pacotes/bootstrap/sources passaram. O hook recusou
adicionar uma linha vazia final às duas fontes RPM Fusion; essa tentativa foi
retirada, mantendo hooks, bootstrap estrito e ficheiros vendor. A equivalência INI
fica documentada como exceção, sem afirmar nova aplicação ou bootstrap idempotente
desses dois ficheiros existentes. As provas completas abaixo mantêm os seus hashes.

## P1 aceite no âmbito funcional e revisão P2 — 24-10-2026

Os quinze commits assinados até c1110b8 passaram os dez checks de push/PR,
incluindo a auditoria filelock. Sete exemplos dos novos guias passaram; planos
JSON continuam a mostrar comandos sem execução ou validação de destinos.
O relatório [P1/P2](reviews/2026-10-24-final-configuration-review.md) relaciona
evidência, âmbito, desvios e recuperação, sem certificar uma imagem da estação.

A conciliação de quatro fontes do overview preserva comportamento já instalado
e presente em d47b66f. Três testes comportamentais reproduziram a regressão antes
da correção. O primeiro ensaio completo bloqueou os novos payloads no contrato
de preservação; quatro entradas revistas guardam hashes antes/depois e motivo,
sem mudar os baselines ou desativar o controlo. A árvore
22fd09537869b678f112484cd028ac9e967bc80c passou 1834 testes nativos (216,781 s,
sem dispensas), Fedora isolado (165,659 s, 33 dispensas, incluindo os três novos
testes Node indisponíveis nesse contentor), scanners e benchmark 2,8138 s/0,0662 s.

P2 comparou 147 HOME/35 system, sete links, 30 unidades e 37 sondas limitadas.
As quatro leituras protegidas passaram. O alinhamento explícito de 23 tipos
SELinux preservou bytes/inodes/modos/owners e user/role/range, sem ação de serviços.
Depois passaram os 12 verificadores; zero recargas pendentes nas 30 unidades,
zero alterações propostas na consulta passiva e SELinux Enforcing. O ensaio
descartável validou consulta, mudança de tipo e recuperação de atributos; não é
prova de todos os consumidores. Dock física e restantes limites estão no relatório.

## Lock de segurança filelock — 24-10-2026

A auditoria CI rejeitou filelock 4.2.0 por seis vulnerabilidades. O lock agora
fixa 4.2.1, com mínimo explícito e dois hashes conferidos no PyPI; nenhuma outra
versão mudou. A instalação com hashes no venv do projeto, pip check, auditoria
estrita dos locks de segurança/Ansible e gates ci/push passaram. Foram executados
1831 testes nativos (219,005 s, sem dispensas); o benchmark registou restore
2,9059 s e diff 0,0650 s. Não se acrescentaram supressões, testes que apenas
repetem o pin, ou alterações de workflows/hooks.

Esta etapa muda apenas a dependência dos validadores e documentação. As provas
Fedora/VM anteriores conservam os seus hashes e limites; não foram repetidas
para esta atualização. A publicação posterior c1110b8 passou os dez checks remotos
antes da aceitação funcional P1 e do início P2. Esta etapa filelock não fez
mudanças persistentes no Fedora.
[Finding, correção e recuperação do ambiente](SECURITY.md).

## Ollama: intenção explícita de arranque — 24-10-2026

O grupo opt-in ollama-startup reutiliza system para enable persistente. Não instala
runtime/conta/modelos, não inicia imediatamente ou altera os grupos base/afinação.
A VM passou três boots, link nativo, idempotência/rollback, início após reboot e
recover de enable interrompido, com preservação do consumidor já em execução.
O consumidor é sleep próprio, separado da prova anterior do daemon/bundle/API.

A árvore dfc64a78575a0d278021bfe1914caea2a0e59a4c passou 114 testes dirigidos,
seis novos, 1831 nativos (206,690 s, sem dispensas), Fedora isolado (159,684 s,
30 dispensas), check/Ruff/scanners e benchmark 2,5707 s/0,0646 s. Um fixture antigo
foi corrigido para isolar o contrato file-only; as suites completas foram repetidas.
Helpers/manifestos da VM permanecem iguais; só esse teste mudou entre árvores.
[Provas, compatibilidade e limites](reviews/2026-10-24-ollama-startup.md).

Restam apenas a observação Coucou excluída e as limitações documentadas; das
dezasseis originais, catorze decisões estão concluídas e duas excluídas por escolha
atual. P1/P2 continuam abertos; zero na triagem não prova a entrega integral.
Não houve alteração ativa de serviço/modelos/autenticação. Só evidência após a
árvore validada; commits assinados e remoto seguem a condição do utilizador.

## Sete entradas locais preservadas por decisão do utilizador — 24-10-2026

observation_preservations em catalog.json regista a escolha explícita para quatro
nomes cloud/Beszel e três unidades user. inspect/coverage distinguem essa decisão
das exclusões AI Local/Symbiont. Não atribui origem, gestor de ficheiros, ativação
ou reconstrução. Consultas/paths permanecem disponíveis; ausência de captura
mantém referências simbólicas e presença desconhecida. [Contrato e recuperação](../domains/services/LOCAL-OBSERVED.md).
O utilizador escolheu também manter password-auth já no Git para reconstrução
do greetd, sem alterar a autenticação ativa. [Âmbito da escolha](../domains/security/AUTHENTICATION.md).

A árvore ebcc4581c70ebf8b9181b93f0aef0fd66c7a0905 passou 109 testes dirigidos,
incluindo oito novos. Passaram 1825 testes nativos em 209,347 s, sem dispensas;
1825 no Fedora 44 isolado em 162,837 s, com as mesmas 30 dispensas e 35 payloads.
check.py, Ruff estrito dos cinco Python, gates/scanners e benchmark passaram:
restore mediano 2,6629 s/diff 0,0651 s. CLI global em /tmp verificada sem sondas.
Grafo, fontes desejadas e payloads/helpers/journals/locks anteriores não mudam.
O leitor 5f98569 ignora a decisão nova e reabre conservadoramente as sete revisões,
sem alterar grafo/writers; código/dados atuais são necessários para a vista nova.

O primeiro ensaio completo encontrou três erros com snapshots ausentes e uma
expectativa antiga de Beszel pendente. A construção passou a validar/criar apenas
referências simbólicas explícitas, sem fabricar observações, e o teste antigo
passou a exigir a decisão do utilizador e a revisão genérica ainda incompleta.
Acrescentaram-se dois testes para ausência/nomes inválidos; a suite completa foi
repetida com sucesso. Ambos os resultados falhados ficaram privados. Nenhum teste
ou controlo foi removido. Resultados local-observed-entries-* ficam em local/.

São 2492 recursos/2263 relações e 253 referências/250 fontes. Restam duas revisões
brutas/uma sem Coucou: ativação do Ollama global. Das dezasseis originais, treze
decisões estão concluídas nos seus âmbitos, duas têm exclusão atual e uma permanece
pendente. P1/P2 e a condição Git continuam abertos. Só evidência após a árvore
testada, sem alteração ativa, commit, push ou merge.

## SSH: inputs nativos preservados sem captura — 24-10-2026

A política ssh-local em generated_inputs conserva argumentos/credenciais na
gestão nativa/privada. O catálogo projeta-a só para o socket exato com metadata
completa/fresca, provider systemd e três autoridades externas explícitas. Outro
writer ou intenção declarativa bloqueia a delegação. inspect mostra a decisão
sem inventar SourcePath, ficheiro de input ou listeners desejados. A revisão
genérica mantém os seus limites; retirar só a política reabre só este socket.
[Operação, reconstrução privada e recuperação](../domains/security/SSH-LOCAL.md#preservação-dos-inputs-nativos).

A árvore afa6255cd1a8dd98ae7e07f60cd9e2b27745a746 passou 85 testes dirigidos,
incluindo seis novos de ausência de captura/adoção, retirada da política, metadata
incompleta, autoridades/escritores concorrentes e reprojeção sem revisão obsoleta.
Passaram 1817 testes nativos em 202,415 s, sem dispensas; 1817 no Fedora 44
isolado em 156,705 s, com as mesmas 30 dispensas e 35 payloads construídos.
check.py, Ruff estrito dos quatro Python e scanners dos gates passaram. Benchmark
restore mediano 2,5659 s/diff 0,0665 s, dentro do contrato. A CLI global em /tmp
mostrou preservação e SourcePath não reportado, sem consultas nativas de SSH.

O leitor anterior 7461770 recusa o tipo novo antes do inventário: atualizar/reverter
código e dados juntos. Grafo, fontes desejadas, payloads/helpers privilegiados,
journals, locks e paths Linux não mudam. As duas ocorrências SourcePath não
reportadas mantêm-se; não se substitui esse metadado por inferência. A prova VM
SSH anterior conserva o âmbito e os helpers; não foi repetida sem alterações ao
cenário. Só documentação de evidência depois da suite; resultados ssh-native-inputs-*
ficam privados. A leitura Zram adicional confirmou unidade ativa/sem reload pendente,
SourcePath vazio e input administrativo igual ao Git; não prova precedência efetiva.

São 2492 recursos/2263 relações e 253 referências/250 fontes. Restam nove revisões
brutas/oito sem Coucou: quatro nomes e quatro unidades. Do conjunto original há
seis decisões concluídas nos seus âmbitos, duas exclusões atuais e oito pendências.
P1/P2 e a condição Git continuam abertos; nenhuma configuração ativa, credencial,
serviço, swap, projeto, commit, push ou merge foi alterado nesta etapa.

## SSH local: ativação por ligação sem autenticação — 24-10-2026

As autoridades de fragmento/ativação e a relação condicional socket/template
têm agora contratos explícitos, effective=false. O alias fica revisto nesse
âmbito; o socket mantém inputs pendentes e SourcePath não reportado. A VM passou
uma ligação ao socket normal do guest, identificação SSH e limpeza da instância
própria, sem enviar credenciais ou tentar autenticar. Os fixtures sintéticos
continuam sem ativação; a configuração da estação não foi tocada.

A árvore e01ed8f47b4bb1895eccfe77b7a01f9a02282558 passou 1811 testes nativos
(218,947 s, sem dispensas), Fedora isolado (156,847 s, 30 dispensas), 67 dirigidos,
check/Ruff/scanners e benchmark 3,3439 s/0,0639 s. Helpers executados na VM são
iguais aos finais; só metadados, teste e documentação mudaram entre as árvores.
[Provas, árvores e limites](reviews/2026-10-24-ssh-socket-activation.md).
Restam dez revisões brutas/nove sem Coucou. Do conjunto original há cinco decisões
concluídas, duas exclusões atuais e nove pendências; condição Git e P1/P2 abertos.
Só documentação de evidência após a árvore testada; sem publicação.

## Zram: fonte consultável sem SourcePath inventado — 24-10-2026

O contrato separa input público gerido e restantes inputs preservados. A unidade
continua dinâmica, SourcePath não reportado e sem desired swap. paths encontra a
fonte por relação declarada com deployment=false; não expande aplicação da saída.
O tipo novo exige atualização de código/dados; planos e helpers root não mudam.

A árvore afc234df2662c821919f40dce8b6b8cd3006c061 passou 1807 testes nativos
(220,627 s, sem dispensas), Fedora isolado (161,229 s, 30 dispensas), 94 dirigidos,
check/Ruff/scanners e benchmark 3,0875 s/0,0658 s. A CLI global comparou o input
nativo como ok, sem ativação. Os dois primeiros ensaios completos expuseram um
fixture vendor demasiado amplo; a seleção foi corrigida e a suite inteira repetida.
[Provas e limites](reviews/2026-10-24-zram-declared-input-contract.md).
Restam onze revisões brutas/dez sem Coucou. Do conjunto original há quatro decisões
concluídas, duas exclusões atuais e dez pendências; condição Git e P1/P2 abertos.
Sem escrita na configuração ativa ou publicação. Só evidência após a árvore.

## Antigravity e link externo: preservação manual — 24-10-2026

O candidato Antigravity 1.4.7 passou o manifesto SHA512 e o leitor opaco por
SHA256, sem instalar/executar. Difere do ELF nativo, cuja versão continua
desconhecida e cuja cópia foi retida só privadamente. A referência 1.4.1 fica
intacta. tesy-ssd tem preservação apenas do link, sem seguir o destino sob /mnt.
Nenhuma nova vista incorpora HOME ou converte candidatos em versões desejadas.

A árvore 788f704d93a6227a26d0425290bb69f645061c51 passou 1800 testes nativos
(203,709 s, sem dispensas), Fedora isolado (145,824 s, 30 dispensas), 66 dirigidos,
check/Ruff/scanners e benchmark 3,0366 s/0,0637 s. Código de produção e payloads
anteriores mantêm-se. [Evidência, compatibilidade e limites](reviews/2026-10-24-native-entry-preservation.md).
A fila tem doze revisões brutas/onze sem Coucou. Do conjunto original há três
decisões concluídas, duas exclusões atuais e onze pendências; condição Git ainda
por cumprir. P1/P2 continuam abertos, sem alteração ativa, commit ou push.
Só documentação de evidência após a árvore testada.

## AI Local e Symbiont ignorados, preservados na máquina — 24-10-2026

A decisão explícita do utilizador fica em scope_exclusions do catálogo: sete IDs
exatos, com exclusão de triagem/consultas nativas e sem remoção, desativação ou
adoção. Ollama partilhado conserva gestão independente; histórico permanece.
Uma exclusão não pode ocultar recursos com writer/desired declarado.

A árvore 4d420128a9ee29515b03d930e39743dfde2c5c29 passou 1800 testes nativos
(215,422 s, sem dispensas), Fedora isolado (153,909 s, 30 dispensas), 101 dirigidos,
check/Ruff/scanners e benchmark 3,2869 s/0,0653 s. CLI global verificada de /tmp.
[Âmbito, compatibilidade e reversão](reviews/2026-10-24-ai-local-exclusion.md).
Há 14 revisões brutas/13 sem Coucou. Das dezasseis originais, uma está concluída,
duas excluídas por decisão atual e treze pendentes. Condição de commits/push
por cumprir; P1/P2 abertos, sem mudança nativa. Só evidência após a árvore testada.

## ChatGPT: bootstrap por componente e histórico preservado — 24-10-2026

O grupo chatgpt é manual/opt-in; repo e chave pública ficam no domínio development
com seleção derivada de packages.json. Os 50 planos dos 25 grupos anteriores,
defaults e --todos mantêm-se. O alias da observação antiga conserva o histórico,
sem provar presença atual. A chave representa a confiança nativa observada,
sem autenticação independente da autoridade; o limite de 512 MiB não mudou.

A árvore c261e4e0f13d279cdf299bcbe2ac5a873450ba92 passou 1794 testes nativos
(212,579 s, sem dispensas) e Fedora isolado (150,805 s, 30 dispensas), 106 dirigidos,
check/Ruff/scanners e benchmark 3,4292 s/0,0645 s. A VM passou três boots/dois
reboots, dois seeds, owner/mode/SELinux, idempotência, rollback e recuperação
interrompida; não instalou ChatGPT nem importou confiança. [Provas e limites](reviews/2026-10-24-chatgpt-bootstrap.md).
São 16 revisões brutas/15 sem Coucou; faltam fechar quinze das dezasseis originais
para cumprir a autorização condicional de commits/push. Sem alteração nativa ou
publicação; P1/P2 continuam abertos. Só documentação de evidência após a árvore.

## SSH gerado: contrato upstream e ensaio nativo — 24-10-2026

A implementação dos dois outputs locais fica consultável através de referências
externas fixadas, sem lhes atribuir configuração ou ativação. O cenário VM
ssh-generator passou um boot com SELinux enforcing e quatro casos sintéticos
em Bubblewrap: auto ligado/desligado e pedidos adicionais por cmdline/credencial.
Nenhum fixture foi ativado. O pré-requisito Bubblewrap reutiliza o pin existente,
foi instalado/verificado só na VM e removido para repor a baseline do cenário.
Não se recolheram credenciais reais ou alterou autenticação/listeners da estação.

A árvore 121fb812872b3b5096f7ddddffcc162b3b2da44d passou 1783 testes nativos
(184,631 s) e Fedora isolado (139,306 s, 30 dispensas), 57 dirigidos, check/Ruff/
scanners e benchmark 2,4363 s/0,0637 s. A lacuna do artefacto ChatGPT permanece:
as consultas locais oficiais continuam com HTTP 403. O índice e o guia RPM
passam a refletir a remoção LinuxToys cancelada. São 2486 recursos/2243 relações;
17 revisões/16 sem Coucou, sem fechar inputs desconhecidos pelo nome do gerador.
[Provas, falhas corrigidas e limites](reviews/2026-10-24-ssh-generator-native.md).
Só relatório, esta entrada e rótulo no índice foram alterados após a árvore
validada. Sem commits, publicação ou alterações críticas; P1/P2 continuam abertos.

## Zram sem ativação e LinuxToys preservado — 24-10-2026

O input público Zram tem fonte no domínio hardware, aplicação isolada opt-in,
validação estática repetida no preflight root e nenhuma ação de ativação. Os doze
payloads/defaults anteriores mantêm-se iguais; a prova nativa antiga conserva os
seus hashes, sem nova execução dessas VMs com o helper alterado. O novo cenário
passou cinco boots/quatro reboots em SELinux enforcing, com ram / 2 e ram / 4
consumidos após reboot, swap ativo preservado durante escrita/rollback/recover e
baseline do cenário reposta. Os dois RPMs já existiam; foram verificados por
identidade/assinatura, sem prova de reinstalação nessa execução. O parser nativo
passou em Bubblewrap sem dispositivos/rede/HOME do anfitrião.

O utilizador cancelou a remoção LinuxToys: instalação preservada, sem transação
DNF, leitura do registry, nova instalação desejada ou ação offline pendente.
A árvore eba2498d7f3e2e0f0400f76a56c52c4b97ec29b8 passou 1776 testes nativos
(198.494 s, sem dispensas), Fedora isolado (147.767 s, 30 dispensas),
41 dirigidos/19 de política RPM, check/Ruff/scanners e benchmark 2.6029 s/
0.0654 s. O ensaio de contentor agora constrói os grupos separadamente,
preservando cobertura dos 35 destinos. São 17 revisões reportadas/16 sem Coucou;
13 grupos/35 destinos declarados, com limites de prova explícitos. Só relatório,
esta entrada e a clarificação do âmbito no guia VM foram alterados após a árvore
testada. [Resultados, correções e limitações](reviews/2026-10-24-zram-deferred-input.md).
Sem alterações críticas no anfitrião, commits ou publicação; P1/P2 continuam abertos.

## Copilot: candidato opaco, sem versão atual presumida — 24-10-2026

A entrada global tem preservação manual e uma receita pelo leitor de ficheiro
existente; a aplicação conserva o seu alvo HOME e a nova vista não o incorpora.
O arquivo público histórico difere em tamanho do ELF nativo. Dois diagnósticos
de cópia isolada não confirmaram versão; a instalação e a sessão não foram
alteradas. A árvore 6884e1680994f199e93baf1c41bebe5b5170fcbc passou 1757 testes
nativos (180,157 s) e Fedora isolado (137,066 s, 30 dispensas), 40 dirigidos,
check.py/scanners e benchmark 2,3702 s/0,0637 s. prepare real confirmou o arquivo
fornecido, mantendo as flags de instalação/assinatura/execução false. São
2483 recursos/2237 relações e 18 revisões/17 sem Coucou.
[Relatório e limitações dos diagnósticos](reviews/2026-10-24-copilot-candidate.md).
Sem código de produção novo, mudanças nativas, commits ou publicação; P1/P2 abertos.

## Links de CLI nativa e manifesto Claude — 24-10-2026

O contrato de preservação tem agora âmbito explícito de symlink para três entradas
globais, sem seguir destinos ou adotar prefixos. O ficheiro Claude coincide com
um manifesto público cuja assinatura passou em GnuPG isolado; prepare confere
apenas os bytes fornecidos, mantendo as provas separadas. A árvore
4f61d9f23cb7096163511bee9bd99a14ddf58d59 passou 1757 testes nativos (179,807 s)
e Fedora isolado (137,574 s, 30 dispensas), 48 dirigidos/oito novos,
check.py/scanners e benchmark 2,4041 s/0,0642 s. Seletores, writers e manifestos
desejados mantiveram-se; retirada da decisão reabre exatamente três revisões.
São 2481 recursos/2234 relações e 19 revisões/18 sem Coucou.
[Relatório, recuperação e limites](reviews/2026-10-24-native-cli-links.md).
Sem mudanças nativas, autenticação, commits ou publicação; P1/P2 continuam abertos.

## Recibo global pipx e responsabilidade sem adoção — 24-10-2026

O adaptador binary identifica agora o pacote principal no layout pipx padrão,
com recibo limitado, campos públicos selecionados e recusa de colisões/âmbitos
não suportados. catt 0.13.1 foi associado por metadados, sem execução, captura de
credenciais ou instalação declarada. A árvore db36669b2911cd873ce7f8ebb229183e28837a07
passou 1749 testes nativos (176,198 s) e Fedora isolado (133,134 s, 30 dispensas),
58 dirigidos/oito novos, check.py/scanners e benchmark 2,3943 s/0,0632 s.
A CLI global passou de /tmp; datas dos restantes nomes e manifestos desejados
mantiveram-se. São 2478 recursos/2229 relações e 22 revisões/21 sem Coucou.
[Relatório, compatibilidade e limites](reviews/2026-10-24-pipx-provenance.md).
A definição de greeter foi clarificada, sem alteração de autenticação. Sem
mudanças nativas, commits ou publicação; P1/P2 e entrega integral continuam abertos.

## Candidatos Bruno/Lazydocker e consultas sem snapshot — 24-10-2026

prepare verifica agora ficheiro opaco e tar.gz pelos contratos existentes, sem
instalar ou executar o programa. O registo único dos três leitores foi consolidado;
seletores antigos mantêm-se e nomes explicitamente referenciados continuam unknown
quando faltam observações. A árvore 92e4585f944885b0c093438636ad522e1bd1e885 passou
1741 testes nativos (175,705 s) e Fedora isolado (133,043 s, 30 dispensas), 104
dirigidos, check.py/scanners e benchmark 2,3755 s/0,0655 s. Os dois prepare reais
passaram de /tmp, sem tocar em perfis/runtimes/workloads. O arquivo Lazydocker
foi descarregado/conferido; o download Bruno terminou em timeout duas vezes e
usou-se o ficheiro nativo coincidente com o digest publicado. São 2477 recursos,
2228 relações e 23 revisões/22 após excluir Coucou, sem candidatos virarem estado
desejado. [Relatório, migração e limitações](reviews/2026-10-24-global-app-artifacts.md).
Sem mudanças críticas, commits ou publicação; PR remota ainda tem dois commits
documentais unsigned e o seu CI verde não cobre esta fonte local. P1/P2 abertos.

## Três entradas auxiliares locais KeePassXC/YubiKey — 24-10-2026

A vista MANUAL keepassxc-local-helpers agrupa três nomes observados e a decisão
de preservação existente, sem ler código/fatores ou acrescentar targets. A consulta
keepassxc e os quatro alvos anteriores mantêm-se; retirar a política reabre
exatamente três revisões. A árvore d689bb3d845d25e13cbb51ad25c244195de22291 passou
1731 testes nativos (172,630 s) e Fedora isolado (130,026 s, 30 dispensas), nove
de preservação e 85 existentes, check.py/scanners e benchmark 2,3789 s/0,0647 s.
A CLI fora do checkout e os hashes dos manifestos de instalação mantiveram-se.
São 2473 recursos/2222 relações, sete preservações manuais e 25 revisões/24 após
excluir Coucou. Finalidade/código/consumidores/recuperação nativa continuam não
comprovados; [relatório e âmbito](reviews/2026-10-24-keepass-helper-preservation.md).
Sem mudanças de autenticação, cofres, pacotes, commits ou publicação; P1/P2 abertos.

## Pedido externo de reinício do Ollama — 24-10-2026

O catálogo relaciona o pedido de reinício da Stack com o Ollama global, usando
fonte pública fixada/hash conferido e condição explícita. A projeção exige dono
EXTERNAL e referência ao próprio repositório, sem executar o projeto ou atribuir
ativação/enablement completo. A árvore 0f4f8430b295ddcf085f319b2185e0d598156915
passou 1729 testes nativos (170,749 s) e Fedora isolado (127,213 s, 30 dispensas),
77 dirigidos, check.py/scanners e benchmark 2,3989 s/0,0639 s. CLI fora do checkout
e leitores anteriores mantêm a autoridade em aberto e a seleção anterior.
Os 2472 recursos têm agora 2219 relações; a fila conserva 28/27 após excluir Coucou.
[Relatório e limites](reviews/2026-10-24-ollama-project-request.md). Sem ações de
serviço, gestão de workloads, commits ou publicação; P1/P2 continuam abertos.

## Ativação pelos pedidos declarados — 24-10-2026

Duas decisões explícitas no catálogo identificam os requesters de netmap-dump e
rede-vigiar, exigindo fontes completas e pedido confirmado, sem enablement próprio,
autorização/execução presumidas ou aumento dos alvos de aplicação. A árvore
dfe24888d852778b4a074e0ee54d8ca6f083d6bf passou 1724 testes nativos (167,990 s)
e Fedora 44 isolado (125,339 s, 30 dispensas), 72 dirigidos, check.py/scanners e
benchmark: restauro 2,3923 s/diff 0,0632 s. Fontes/manifestos de aplicação mantêm-se;
o catálogo tem 2472 recursos/2218 relações e 28 revisões/27 após excluir Coucou.
As duas fixtures antigas conservam a revisão pendente quando falta a decisão;
a primeira falha completa e as repetições estão registadas. Compatibilidade com
os dois leitores anteriores, CLI fora do checkout e seleção do plano passaram.
[Relatório, âmbito nativo e recuperação](reviews/2026-10-24-request-activation.md).
Sem mudanças críticas no anfitrião, commits ou publicação; P1/P2 continuam abertos.

## ShellCheck fixado no projeto e duas preservações globais — 24-10-2026

A [revisão P1](reviews/2026-10-24-shellcheck-trivy.md) corrige a seleção PATH do
ShellCheck nos gates: o lock/cache do projeto controla os dois consumidores,
com os mesmos argumentos/severidade. As entradas globais ShellCheck/Trivy ficam
preservadas manualmente, sem requisito novo, provider ou gestão dos dados de scans.
A árvore 793d3c2b76319c7cdeedb5f7950ea7bbda08bd43 passou 1718 testes nos dois
ambientes, scanners e benchmark. Cinco testes novos cobrem a seleção segura do
membro/programa e os âmbitos separados. O catálogo e os snapshots mantêm-se;
há quatro preservações manuais e 29 pendências em âmbito. A cache de desenvolvimento
foi preparada, sem alteração das cópias globais. P1/P2 e entrega continuam abertos,
sem mudanças persistentes no Fedora, commits ou publicação remota.

## UWSM e proveniência seletiva de instâncias — 24-10-2026

A [revisão P1](reviews/2026-10-24-uwsm-instance-provenance.md) publica uma associação
RPM do template carregado com data própria, preservando os 936 registos e a data
da enumeração anterior. uwsm-session reúne inputs existentes; uwsm conserva a
seleção antiga. O primeiro ensaio completo detetou essa colisão e o id foi
corrigido, sem alterar o teste anterior. A árvore
9d06d53e203eb4b1f6dbfa5583040a3afbf2e692 passou 1713 testes nos dois ambientes,
scanners e benchmark. Onze testes novos e o leitor anterior verificado sustentam
os limites e a migração conjunta de código/dados. Há 2472 recursos/2216 relações
e 31 pendências em âmbito; origem histórica, bytes e ativação efetiva não são
provados por associação RPM. P1/P2 e entrega abertos, sem alterações nativas,
commits ou publicação remota.

## Autoridade manual da unidade SSD — 24-10-2026

A [correção P1](reviews/2026-10-24-manual-service-authority.md) liga a unidade à
administração manual e aos três templates já existentes. Inspect/paths mostram
autoridade e candidatos, sem deployment ou enablement novo. A árvore
6d1a38ef53ee24fa153b145ddfa35ea4b0b835a3 passou 1702 testes nos dois ambientes,
scanners e benchmark. Oito testes novos cobrem ausência de observações, conflitos,
inferência, validação e limites de seleção; a fixture anterior conserva o teste
de que templates isolados não atribuem autoridade. Há 2471 recursos/2210 relações
e 32 pendências em âmbito. Configuração efetiva, parâmetros e recuperação nativa
continuam não provados; P1/P2 e entrega abertos, sem alterações nativas, commits
ou publicação.

## Preservação manual de dois executáveis globais — 24-10-2026

A [revisão P1](reviews/2026-10-24-manual-executable-preservation.md) distingue as
cópias globais de Gitleaks/Actionlint das dependências de teste do projeto. A
decisão manual é explícita, sem provider, writer ou requisito global novo; origem
histórica aceite como desconhecida e recuperação nativa não provada. A árvore
91b9e8312697410cd72397b7c65b9016b52e6735 passou 1694 testes nos dois ambientes,
scanners e benchmark. Os seis testes novos preservam os limites e a reabertura
ao retirar a decisão. O catálogo conserva IDs/relações/observações e há 33
pendências em âmbito. P1/P2 e entrega continuam abertos, sem alterações nativas
de configuração, commits ou publicação.

## Paths de executáveis observados — 24-10-2026

A [correção P1](reviews/2026-10-24-executable-paths.md) resolve a consulta vazia
de nomes com localização já publicada: 291 referências datadas em campo separado,
sem backend nativo, fontes/targets novos ou alteração de seleção. A árvore
441cba2238d2050a85e337629837e08bea03b663 passou 1688 testes nos dois ambientes,
scanners e benchmark. Os oito testes novos cobrem filtros, planos, aliases,
links privados e limites de observações incompletas/antigas. O catálogo e as
35 pendências em âmbito conservam-se. P1/P2 e entrega continuam abertos,
sem alterações nativas, commits ou publicação.

## Preservação administrativa de dois RPMs manuais — 24-10-2026

A [revisão P1](reviews/2026-10-24-manual-rpm-preservation.md) aplica o contrato
nativo existente a DBeaver/Docker Sandbox, sem requisito de reinstalação, adoção
de configuração ou prova do instalador histórico. A árvore
b2f337bc7af0fbca570c933c414efa8a645626af passou 1680 testes nos dois ambientes,
scanners e benchmark. IDs, candidatos, relações, observações e requisitos ficaram
iguais. Há 64 decisões de pacotes e 35 pendências em âmbito; estado efetivo e
recuperação nativa continuam com limites explícitos. P1/P2 e entrega seguem abertos,
sem alterações nativas, commits ou publicação.

## Paths de serviços, links e chamadores — 24-10-2026

A [revisão P1](reviews/2026-10-24-service-request-paths.md) expõe links declarados
e fontes dos chamadores diretos em campos de consulta separados, sem ampliar
resources, membership ou planos. A árvore e7d52cdb2c7321b63fc716509f3106043192fcb6
passou 1678 testes nos dois ambientes, scanners e benchmark. Sete testes novos
cobrem separação de seleção, máscaras, rotas, domínio e ausência de leitura de
targets nativos. O catálogo e as 37 pendências em âmbito conservam-se; os pedidos
não declaram ativação ou execução. Sem alterações nativas, commits ou publicação;
P1/P2 e entrega continuam abertos.

## Relatórios uv Python explícitos e proveniência — 24-10-2026

A [revisão P1](reviews/2026-10-24-uv-python-reports.md) acrescenta importação
opcional de JSON uv, com correspondências de links/prefixos e alias minor exato,
sem executar uv/Python na descoberta. Só mudaram duas observações; os requisitos
declarados e os outros nomes/datas ficaram iguais. A árvore
d573ed6e6a0eb78fffe48b90f8ceac435117720d passou 1671 testes nos dois ambientes,
scanners e benchmark. Há 38 registos reportados/37 para triagem; autenticidade do
relatório, histórico e bytes não são certificados. P1/P2 e entrega continuam
abertos, sem alterações nativas de configuração, commits ou publicação.

## Zram: consulta de inputs e argumento selecionado — 24-10-2026

A [revisão P1](reviews/2026-10-24-zram-inputs.md) acrescenta a consulta integrada
de zram e o argumento público systemd.zram, sem adoção de inputs ou ativação.
A árvore corrigida 936731c8d65d3e42e7ab0ef813389a2b7cd8b74e passou 1661 testes
nativos e no Fedora, scanners e benchmark. Corrigiu-se a dependência indevida
do componente em recursos disponíveis apenas com certos snapshots, preservando
todos os testes de inventários parciais. Os 40 registos reportados/39 para triagem
mantêm-se: origem, conteúdo administrativo e política efetiva não são inferidos.
P1/P2 e entrega continuam abertos, sem alterações nativas, commits ou publicação.

## Fstab manual e autostart privado inicial — 24-10-2026

A [revisão P1](reviews/2026-10-24-manual-generated-inputs.md) distingue sete saídas
fstab com administração local e o bootstrap privado create-only do KeePassXC,
sem adotar valores, montagens ou ativação. Há 40 registos reportados/39 para triagem.
A árvore e08c8db4af91531e973a642daec155b3745c3d32 passou 1660 testes nativos e
no Fedora, scanners e benchmark. Não mudou schemas de observação, IDs/relações,
journals ou locks; identidade, conteúdo atual e efeitos conservam limites próprios.
P1/P2 e entrega continuam abertos, sem alterações nativas, commits ou publicação.

## Inputs autostart vendor com preservação explícita — 24-10-2026

A [revisão P1](reviews/2026-10-24-vendor-autostart.md) acrescenta a decisão nativa
para onze inputs públicos com evidência RPM/generator, sem declarar instalação
ou ativação e sem adotar inputs privados. Há 48 registos reportados/47 para triagem.
A árvore 07dc3060c819a0c5ab1a38b9a1b59a69eef81110 passou 1652 testes nativos e
no Fedora, scanners e benchmark. Dados observados e paths/aliases API mantêm
compatibilidade; conteúdo/estado atuais e efeitos continuam não certificados.
P1/P2 e entrega permanecem abertos, sem apply, commits ou publicação.

## Autoridades de fonte e ativação das unidades — 24-10-2026

A [revisão P1](reviews/2026-10-24-unit-authorities.md) identifica dez casos antes
pendentes por declarações existentes, mantendo instalador/conteúdo/estado nativos
não verificados. Há 59 registos reportados/58 para triagem. A árvore
c3c8cad7f9e95413c8bb13c0dcbe1936e2dd91ec passou 1646 testes nativos e no Fedora,
scanners e benchmark. A leitura selecionada encontrou oito loaded e duas masked,
com referências adicionais por inspecionar. Não houve apply, adoção de workloads,
commits ou publicação; P1/P2 continuam abertos.

## Providers e hardware: nove decisões administrativas — 24-10-2026

A [extensão P1](reviews/2026-10-24-providers-hardware.md) conserva a separação entre
bootstrap, payloads RPM, módulos por kernel e procedimentos SDK/toolkit. A árvore
db7df85114b9a2947e67ee35854df6d77b0381d4 passou 1642 testes nativos e no Fedora,
scanners e benchmark. Há 62 decisões nativas revistas e 69 registos reportados/68
para triagem. A leitura das 40 unidades usa show para 39 e a consulta de alias
para o template SSH, sem iniciar consumidores ou fechar as revisões. Não houve
transações/configuração na estação, commits ou publicação; P1/P2 continuam abertos.

## Decisões de responsabilidade e writers declarados — 24-10-2026

A [revisão P1](reviews/2026-10-24-responsibilities.md) separa 53 decisões de
preservação nativa e 28 associações de ficheiros já declarados de origem histórica,
providers e estado efetivo. Restam 78 registos reportados/77 para triagem. A árvore
790f9e8388c30721c769b414c8df0327ef34774f passou 1640 testes nativos e no Fedora,
scanners e benchmark, com limites documentados. Não houve aplicação no anfitrião,
reconciliação DMS/Coucou, commits ou publicação. P1 e P2 continuam abertos.

## Seis ficheiros de sessão e greeter nativo — 24-10-2026

O run 016bd7d8571841a69f133fc3cdb552b1 passou a árvore
3d745a62ddd4372263adc7497649c551d97e4939 em três boots/dois reboots,
com Enforcing, sem cortes de energia ou aplicação de políticas na estação.
O gestor system publicou os seis ficheiros, root:root/modos/labels, manteve o
PID do GDM ativo durante a publicação e passou a reaplicação idempotente.
A troca de consumidor foi depois explícita. Greetd, Hyprland e Quickshell nativos
produziram IPC, zero erros de configuração e uma superfície com geometria/alpha
positivos, cujo PID pertence ao utilizador greeter. Repetiu após os dois reboots.

O helper restore-gdm versionado repôs o daemon GDM antes de retirar os ficheiros
do greetd. Rollback recuperou os estados originais dos seis destinos e a habilitação,
mantendo o GDM ativo. Uma interrupção após mudar o alias para greetd deixou a
ação running; o boot seguinte consumiu a configuração e abriu novamente o greeter.
Novo apply ficou bloqueado até restore-gdm e recover reporem ficheiros/ativação,
com recuperação repetida idempotente. O default.target gráfico, pré-condição
específica da imagem Cloud, voltou à política e ao estado de ficheiro anteriores.

Os 373 pacotes novos foram removidos, a biblioteca C++ reposta no par exato e
apenas as duas chaves COPR acrescentadas foram retiradas. O inventário inicial
de pacotes e confiança regressou; não se promete desfazer todo o estado de
scriptlets. A imagem original permaneceu intacta e as credenciais de controlo
foram removidas no run aprovado. A matriz compara os gestores, sources/paths,
fontes e manifesto usados nas provas: doze grupos/34 ficheiros atuais, com os
limites de consumidores/hardware próprios de cada ensaio.

Duas tentativas anteriores pararam por suposições do observador: o DMS usa exec
para se tornar start-hyprland, e o Hyprland 0.56.2 serializa a string de erros
vazia como [""]. Os diagnósticos nativos confirmaram o handoff, IPC/superfície e
llvmpipe sem alterações de renderer ou Enforcing. A normalização elimina apenas
strings exatamente vazias e recusa mensagens reais/tipos malformados. Os runs
falhados permanecem parados/retidos, sem lhes atribuir a limpeza do aprovado.

A nova vista greeter deriva os seis mapeamentos do grupo session, agrega pacotes
e serviços e preserva o significado anterior de inspect greetd. Uma suite completa
encontrou depois cinco falhas quando faltava o inventário de providers: a referência
GDM dependia apenas da observação RPM. GDM passou a requisito explícito desktop-base
por ser executado pelo helper de recuperação já declarado. Não se promoveu uma
observação de instalação a intenção; o requisito deriva desse contrato existente.
Passaram as 50 regressões dirigidas de catálogo/providers/containers/copropriedade.
A árvore c4d2192b48bc1c11a8093f3d9be41150e3224ec7 passou depois 1635 testes
nativos em 150,936 s, sem skips, e 1635 no contentor Fedora 44 em 103,923 s,
com os 30 skips explícitos. Ruff e scanners completos passaram; benchmark
absoluto restore 2,5073 s/diff 0,0644 s medianos, três amostras, sem alterar a
referência CI ou o motor HOME. A CLI global consultou greeter fora do checkout
com SYSWORKSPACE_REPO explícito. O preview system usa --system-group session;
--component conserva o contrato HOME, sem aceitar seletores ignorados.

Esta prova não autentica utilizadores nem certifica aparência, password, YubiKey
física ou a sessão pessoal. A política PAM desejada continua por esclarecer face
à divergência nativa; não houve adoção ou aplicação dessa diferença. Coucou e os
workloads conservam os seus projetos. Commits/publicação continuam suspensos.

Relatórios privados local/login-vm-final-report.json,
local/login-vm-final-native-gate.log, local/login-vm-final-fedora-report.json,
local/system-group-proof-matrix-current.json, local/login-vm-targeted-tests.log,
local/login-greeter-catalog-tests.log e diagnósticos selecionados em
local/login-vm-ready-diagnostic.log/local/login-vm-endpoints-diagnostic.log.
[Contrato e limites](../automation/testing/VM.md#pré-requisitos-gráficos-emulados-para-o-greeter).

## Bootstrap real do greeter e recuperação — 23-10-2026

O run e319fd9265f947d6ae6b83af9a378486 passou a árvore
396445ab0fd5105ae0a640965968a9d464dde75d em dois boots/um reboot, com
Enforcing. O DNF nativo guardou o plano sem alterar pacotes e executou replay
estrito offline: 373 pacotes novos e só a substituição C++ declarada, preservando
as restantes versões da baseline posterior ao runtime comum. A aplicação repetida
foi um no-op. O Hyprland assinado executou --version como fedora, com ambiente
limpo e diretório runtime de ownership/modo verificados; isso verifica carregamento
e versão, sem abrir ou comprovar a interface gráfica.

O checkpoint antecedeu as duas importações de confiança COPR no guest. Os
snapshots privados incluíram o RPM anterior antes da primeira transação. Uma
interrupção controlada depois da remoção nativa dos pacotes novos deixou a
biblioteca e a confiança por recuperar. Após reboot, nova instalação ficou
bloqueada; rollback repôs a versão C++ exata e o conjunto inicial de fingerprints,
confirmou o inventário de pacotes inicial e passou a repetição idempotente.
Não é uma interrupção dentro da transação RPM nem recuperação de todos os
estados gerados pelos scriptlets. A imagem original permaneceu intacta e as
credenciais de controlo foram removidas no run aprovado.

Os primeiros runs pararam em condições agora tratadas: cabeçalhos virtuais
gpg-pubkey misturados no inventário, RPMs locais ausentes do plano DNF e falta
de XDG_RUNTIME_DIR na chamada root do Hyprland. Os inventários de pacotes e
confiança são agora separados e ambos recuperados; packages/ contém hardlinks
dos snapshots privados verificados, sem editar o JSON DNF. A chamada de versão
usa a conta do ensaio. Os runs falhados ficaram parados/retidos; não lhes é
atribuída a limpeza comprovada no aprovado. [Decisão](adr/0025-native-greeter-test-bootstrap.md).

Passaram os 23 testes diretos da preparação/bootstrap/runner, Ruff e os
validadores do índice. A mesma árvore passou 1625 testes nativos em 150,436 s,
sem skips, e 1625 no contentor Fedora 44 em 102,746 s, com os 30 skips explícitos.
Os scanners completos passaram; benchmark absoluto restore 2,5600 s/diff
0,0654 s medianos, três amostras. A referência CI e o motor HOME não mudaram.

Esta prova fecha os pré-requisitos específicos. Os seis ficheiros session,
consumidores/frontend e autenticação continuam pendentes: a matriz permanece
onze grupos/28 ficheiros. A divergência PAM nativa permanece sem adoção ou
aplicação; a decisão de intenção ainda está pendente. Não se alteraram políticas,
pacotes ou confiança do anfitrião. Commits/publicação continuam suspensos.

Relatórios privados local/session-bootstrap-final-report.json,
local/session-bootstrap-final-native-gate.log,
local/session-bootstrap-final-fedora-report.json e
local/session-bootstrap-targeted-tests.log.

## Preparação gráfica real e isolamento — 23-10-2026

O run 2e32f9539583417f88104ace7a911858 passou a árvore
8d5c1d018c34ea5ce4e5fe37d8493f1cc2a6c545 num boot: GPU virtio 2D, VT1,
teclado/rato emulados e Enforcing. Não partilha rendernode, input ou dispositivos
físicos do anfitrião; display continua none. O comando dos outros cenários conserva
o prefixo anterior, sem os seis argumentos opt-in, verificado por regressão.
Imagem base intacta e credenciais de controlo removidas no run aprovado.

Duas tentativas dfc9c3883e334351b52af3ce2c0e4084 e
8cb0fa7b942a48b1919b72315c95c0f0 ficaram paradas/retidas. A sonda esperava o
driver GPU diretamente em card/device; o kernel expôs o transporte virtio-pci
com virtio_gpu no filho. A última tentativa registou esse estado. A sonda passa
a validar ambas as topologias, binding GPU, vendor/device/class PCI e nós DRM;
transporte isolado ou vendor/dispositivo/classe alheios são recusados por testes.
Não se atribui aos runs falhados a limpeza comprovada no aprovado.

O plano DNF da stack real usou as fontes públicas de repos existentes, sem mounts
ou transação no anfitrião. Fixar a base revelou a exigência GLIBCXX_3.4.36 do
Hyprland real. A composição seguinte fixou os outros 426 NEVRAs e selecionou só
libstdc++ 16.0.1-0.10 → 16.2.1-2 como substituição da base. Não se usaram
skip-broken ou compositor alternativo para esconder a incompatibilidade.

Após um deadline real de 600 s, o contentor foi parado/removido e a cache pública
previamente preservada permitiu concluir o download num novo contentor. Não se
reiniciou por mero timeout de observação. Foram obtidos 735 RPMs, dos quais se
selecionaram 372 ausentes e a substituição/reposição; os restantes coincidiam
com a base. Lua, já instalado no solver mas ausente como executável no Cloud,
foi depois descarregado explicitamente e acrescentado. O contrato recusa a sua
omissão. Os 375 artefactos finais (398453028 bytes) passaram hash/cabeçalho/signer
com RPM nativo e confiança temporária Fedora/COPR; nenhuma chave foi importada
no anfitrião. Os cinco URLs públicos principais responderam ao diagnóstico HEAD.

O preparador não instala pacotes. O bootstrap offline com recuperação da
biblioteca/chaves foi depois aprovado na secção anterior; consumidores e
autenticação/recovery da sessão continuam sem ensaio integral. A matriz continua
onze grupos/28 ficheiros, com os seis de session pendentes.
[Decisão e limites](adr/0025-native-greeter-test-bootstrap.md).

Passaram oito testes gráficos e oito do preparador, Ruff e os validadores do
índice. A árvore 40c210cd1a03a3aa3f81a3d59fbba92dc06d9596 passou 1610 testes
nativos em 147,301 s, sem skips, e 1610 no Fedora 44 em 103,022 s, com os 30 skips
explícitos. Scanners completos e benchmark absoluto passaram: restore 2,3753 s,
diff 0,0632 s medianos, três amostras, sem alterar a referência CI.

A comparação nativa readonly posterior encontrou cinco dos seis destinos session
com bytes/modos/owners coincidentes; /etc/pam.d/greetd difere. A política carregada
inclui system-auth; a fonte Git inclui password-auth, módulos e sessão diferentes.
Authselect reporta o perfil custom/vfoc-yubikey com 2FA; a sequência observada
system-auth inclui pam_u2f required, enquanto password-auth tem alternativas
sufficient. A leitura registou só tokens estruturais/nomes de opções, sem valores
privados ou inscrições. O ficheiro também não coincide com o digest do cabeçalho
RPM; isso não identifica quem o modificou. Greetd está active/running e o default
é graphical.target. Não se aplicou ou adotou esta divergência: a política desejada
exige clarificação do utilizador, sem alterar autenticação nativa nesta etapa.

Relatórios privados local/session-graphics-final-report.json,
local/session-artifact-preparation-report.json, local/session-provider-keys.json,
local/session-prerequisite-resolve-report.json, local/session-curated-prerequisites.json,
local/session-artifacts-full-native-gate.log, local/session-artifacts-fedora-report.json
e local/session-native-readonly-baseline.json. Tokens selecionados em
local/session-pam-structure-review.json e local/session-pam-provider-review.json.

## Onze ficheiros de rede e serviços nativos — 23-10-2026

O run 6274c2c52769484ca95b4e55d36d029a passou a árvore
278a524e0b509ade9889892e5d5f893aa1a0b72a em três boots/dois reboots,
Enforcing e sem cortes de energia. Mantiveram-se gestores, manifesto e fontes
desejadas. A aplicação nativa publicou os onze ficheiros, root:root/modos/labels,
e confirmou idempotência. Enable mudou só a habilitação; o ensaio iniciou depois
os consumidores explicitamente e comprovou persistência no reboot.

Passaram os sete checks derivados das fontes, os dois listeners kernel Cockpit
em loopback e a invocação explícita idempotente do dispatcher. O serviço netmap
concluiu cinco fontes com sucesso e modos revistos; os payloads não foram copiados
para o relatório. /run/netmap expirou no reboot, foi recriado e removido só pela
lista exata revista. Reutilizaram-se os ensaios de routing e tráfego firewall
sintéticos IPv4/IPv6, com namespaces removidos e regras externas preservadas.

A recuperação segue um procedimento explícito: parar os consumidores novos
enquanto os seus ExecStop/execs existem, depois rollback/recover. O gestor não
promete parar serviços apenas porque desfaz enable. Passaram ausência, reposição
de bytes/modo anterior de resolved e preservação de consumidores inativos. Uma
interrupção após habilitar routing deixou running e as restantes ações pending.
No reboot, routing arrancou e firewalld/resolved consumiram os ficheiros pendentes;
novo apply ficou bloqueado até recover. Após a paragem explícita, recover repôs
ficheiros, habilitação, regras/zonas e LLMNR anteriores, renovando as configurações
carregadas pelo boot. Não se infere estado ativo histórico de um campo enabled.

O solver download-only num contentor sem mounts selecionou doze RPMs ausentes da
baseline VM, reutilizando nove pins. O primeiro run cd8e832ce1cf439399f6ea1ef0502302
parou no DNF antes da publicação: a presença de selinux-policy-base exige
cockpit-ws-selinux da mesma versão. Essa condição não existia no contentor mínimo.
Acrescentou-se o RPM x86_64 assinado, cujas dependências já existem na baseline;
um teste recusa versões diferentes do par. Um URL candidato noarch devolveu 404;
o cabeçalho/assinatura do artefacto x86_64 confirmam a identidade fixada. Não se
usaram skip-broken, upgrades ou relaxamento de SELinux. A tentativa preliminar
do solver sem slirp4netns foi removida pelo ID exato; o retry usou pasta já
instalado, sem mapeamento do gateway/portas do host. Não se instalou um backend.

Os treze RPMs foram verificados por bytes, cabeçalho e assinatura, instalados só
no guest offline e removidos só conforme o checkpoint. O inventário original
regressou; não se promete desfazer todos os estados gerados por scriptlets.
Imagem original intacta e credenciais de controlo removidas no run completo;
a tentativa falhada permanece parada/retida, sem essa atribuição de limpeza.

Passaram dez testes novos e os 16/29/12 existentes dos checks, VM e routing.
A mesma árvore passou 1594 testes nativos em 145,165 s, sem skips; a suite Fedora
também passou 1594 em 100,912 s, com os 30 skips explícitos do contentor. Scanners e Ruff
passaram; benchmark absoluto restore 2,3763 s/diff 0,0636 s medianos, três amostras,
sem alterar a referência CI ou o motor HOME. CI remota aguarda publicação.
A matriz atual compara também sources/paths além dos gestores/fontes/TE: onze conjuntos/28
ficheiros com prova, session/seis ficheiros ainda sem ensaio integral. As 159
revisões brutas/155 para triagem, auditoria P2 e entrega assinada permanecem.
Não há prova de VPN autenticada, kill switch real, login Cockpit ou autorização
Polkit local/ativa. Nenhuma política do anfitrião foi aplicada; commits/publicação
continuam suspensos.

Relatórios privados local/network-vm-final-report.json,
local/network-prerequisite-resolve-report.json, local/network-vm-targeted-tests.log,
local/network-vm-existing-checks.log, local/network-vm-full-native-gate.log,
local/network-vm-fedora-report.json e local/system-group-proof-matrix-current.json.
[Contrato e limites](../automation/testing/VM.md#grupo-network-completo-com-serviços-nativos).

## CDI NVIDIA com consumidores sintéticos — 23-10-2026

O run 1bb5e1182b5b4ca59dbf9e25270790ea passou a árvore
9bb7fa8a47e35f86308cd8c847178dd2d392471f em três boots/dois reboots,
Enforcing, sem cortes de energia. Os gestores, manifesto e duas fontes declaradas
não mudaram. Foram publicados root:root/modos/labels e recuperados pelo mesmo
motor system, com plano e idempotência. Dois consumidores sintéticos só usam um
marcador e um path próprio; a guarda recusa unidades/destinos/estado pré-existentes.

O helper instalado correu em systemd com PCI sintético montado só de leitura,
dispositivos e rede privados. PCI vazio omitiu o coletor sem falhar; uma entrada
display NVIDIA sintética permitiu-o. A condição anterior conservou a ordem e a
capacidade de recusa. O path ativo foi reiniciado; consumidores inativos ficaram
inativos. Após reboot, rollback recuperou ausência e depois bytes/modos sintéticos
anteriores. Uma interrupção após daemon-reload deixou o journal running; novo
apply ficou bloqueado até recover, após outro reboot, recuperar ficheiros e
renovar consumidores ativos. Unidades sintéticas removidas, imagem original
intacta e credenciais locais de controlo removidas.

O primeiro run 9af29a5a0311406884ea6740209bdbf1 passou a aplicação/condições,
mas parou na preparação dos originais: o rollback tinha removido o diretório novo.
O fixture passou a recriar os pais com a rotina existente antes de escrever os
originais. A tentativa falhada ficou parada/retida; não se atribui a ela a limpeza
comprovada na execução completa. Passaram sete testes direcionados novos e os
3/29/22 testes existentes do helper, VM e CLI. A mesma árvore passou 1584 testes
nativos em 155,742 s, sem skips, e 1584 no Fedora 44 em 107,730 s, com 30 skips
explícitos. Scanners, Ruff e tetos absolutos do benchmark passaram: restore
2,5250 s/diff 0,0662 s medianos, três amostras. Não mudou a referência CI.

São dez conjuntos/17 ficheiros privilegiados com prova de ficheiros/ações;
session e network (17 ficheiros) continuam sem ensaio integral. O cenário não
instala ou executa toolkit NVIDIA, drivers, geração CDI, WSL ou workloads; não
prova a composição com unidades vendor ou GPU física. Nenhuma configuração nativa
foi aplicada. Commits/publicação continuam suspensos.

Relatórios privados local/nvidia-cdi-final-report.json,
local/nvidia-cdi-targeted-tests.log, local/nvidia-cdi-existing-tests.log,
local/nvidia-cdi-full-native-gate.log e local/nvidia-cdi-fedora-report.json.
[Contrato](../automation/testing/VM.md#cdi-nvidia-com-consumidores-sintéticos).

## Ativação systemd runtime e renovação das provas — 23-10-2026

Um diagnóstico nativo com unidade sintética confirmou um defeito do gestor:
partindo de enabled-runtime/active, disable deixava enabled-runtime/inactive e
rollback criava enabled/active persistente. O run
57d70c4dc99f42ffbbd1c27b43072e1e executou a sonda; runtime_state_preserved=false
regista o resultado negativo, não uma prova de recuperação correta.

O gestor passa --runtime ao desativar e recuperar enabled-runtime. Recusa concluir
disable se a unidade continuar habilitada, incluindo ativações simultâneas nos
dois âmbitos; o rollback preserva-as. Não mudaram schema, campos, locks ou paths.
Três regressões cobrem o âmbito temporário, journal versão 1 interrompido e
recusa/recuperação dos dois âmbitos. Não se generaliza a prova a máscaras/aliases
ou a outras ações sem ensaio próprio.

O cenário unit-states passou no run 3044a6a237944af5b00a152e05a9e42b,
árvore 69ed66cb272327692e5a87ac542e50f0eb94bd9f: três boots/dois reboots,
Enforcing, ligações reais /etc versus /run, apply/rollback nos dois âmbitos,
recusa da ativação dupla e recover do journal antigo após interrupção. Novo apply
ficou bloqueado até recover; a ativação temporária expirou no reboot seguinte.
A unidade sintética foi removida, sem alterações da estação.

Como o gestor partilhado mudou, repetiram-se todas as nove provas integrais
de ficheiros/ações já cobertas. Estas usam a mesma árvore 69ed66c, exceto journald
(1feb4925891e5d43db080a59a0fb7953644790b4); a diferença posterior é só do fixture.
Gestores de produção, fontes e TE foram comparados com os atuais.

| Cenário | Run aprovado |
| --- | --- |
| journald | bdc3d3c6480143c190fbe3add93ac239 |
| performance | 929dbbbc1b674f22ae42db65d1cc4ea3 |
| peripheral-rules | 22fe835a309247588cb75315b50583d1 |
| authentication/yubikey | 225143d2534c456293af3b66665b5718 |
| power | cb82f2d0838b42a88b0b53e6ca8bfc57 |
| ollama-service e ollama | e19e1529a000431caad173a25c6cf59d |
| docker-daemon | 79dc013fd0804c1c89e1d0d2e22f0a8a |
| libvirt-usb-access | 7e4c00fda84d402582e3c7a0e03454c6 |

A primeira renovação journald, 88f33ea832b54731b7ffc4f4ad8b598f, falhou na
preparação, antes do observador: resolved não ficou confirmado inactive. O estado
textual original não foi registado; não se atribui uma causa exata. O fixture
passa a aguardar até cinco segundos por inactive antes da observação, com tentativas
limitadas e estado registado. Failed/indisponível é recusado; não há máscara,
repetição do observador ou relaxamento da asserção inactive posterior. Três testes
cobrem a guarda, transição e recusa. No run aprovado bastou uma tentativa inactive;
os controlos LLMNR e ausência de ativação pelo observador passaram.

A árvore 1feb492 passou 1577 testes nativos em 171,496 s, sem skips, e 1577
no Fedora 44 em 105,897 s, com 30 skips explícitos. Passaram scanners, Ruff e
tetos absolutos do benchmark: restore 3,5304 s/diff 0,0644 s, medianas de três
amostras. A comparação relativa da etapa Docker continua com o mesmo contrato;
não mudaram o motor HOME ou a referência CI. CI remota aguarda publicação.
São nove conjuntos/15 ficheiros privilegiados provados; session, network e
nvidia-cdi (19 ficheiros) continuam sem prova integral. Permanecem 159 revisões
brutas/155 para triagem, a auditoria final P2 e a entrega assinada. Commits e
publicação continuam suspensos.

Relatórios privados local/runtime-unit-vm-final-report.json,
local/runtime-fix-vm-refresh-batch.json, local/runtime-fix-journald-final-report.json,
local/runtime-fix-full-native-gate.log, local/runtime-fix-fedora-report.json e
local/system-group-proof-matrix-current.json. [Contrato do cenário](../automation/testing/VM.md#recuperação-de-ativação-systemd-persistente-e-temporária).

## Energia, SELinux e tuned em VM — 23-10-2026

O cenário power passou primeiro no run 5099bd30b12d4f94aa764351806d5b88,
árvore 089bd7ce0f159297e1daad8df42f9fe190830d37, e foi renovado acima após
a correção do gestor. Quatro boots/três reboots, Enforcing: o motor instalou o
ficheiro NVIDIA e o módulo SELinux compilado nativamente, parou/desativou o tuned
vendor e confirmou idempotência. Rollback recuperou ausência e depois um módulo
sintético anterior, extraído/restaurado com checksum igual, sem inventar marcador
de propriedade. Tuned regressou enabled/active. Interrupções após instalação do
módulo e após desativação tuned foram recuperadas após reboot, bloqueando novo
apply; ações pending não foram executadas indevidamente.

Doze pré-requisitos RPM assinados foram selecionados num solver Fedora isolado,
fixados e instalados offline só no guest; o inventário RPM original foi recuperado.
Não se promete desfazer todos os estados gerados por scriptlets. Não houve GPU,
suspend/resume, driver ou alteração de energia no anfitrião. Imagens originais
intactas e credenciais locais de controlo removidas nos runs aprovados.

O ensaio 0d25912ea27c4265b98ec6d077563e2f parou ao preparar o módulo anterior:
um padrão genérico correspondia a dois blocos. Corrigiu-se para a regra allow
exata. O run 0649f2763773408eb465e32aaf9a90b6 foi parado após a regressão
detetar leitura ASCII de comentário UTF-8; o helper usa UTF-8 e um teste confirma
que require não muda. Um comando composto tinha mascarado essa falha de teste;
as sequências dependentes passaram a falhar imediatamente. Os nove testes do
cenário passaram antes da execução aprovada. Não se atribui aos runs falhados
a limpeza comprovada nos completos. [Contrato e limites](../automation/testing/VM.md#power-módulo-selinux-e-tuned-reais).

## Docker JSON privilegiado sem daemon — 23-10-2026

O run 863e516a48d6462caca3e9c1625d17d0 passou a árvore
25fd7abbee88dc97eaa723f02f376a6f089885e7 em três boots/dois reboots, sem
power cuts. O cenário usa o único grupo docker-daemon e o mesmo motor system,
com Enforcing e guarda do guest antes de paths, artefactos ou comandos. Não
mudou o JSON desejado ou a implementação dos gestores de produção.

O RPM público Docker CE e a sua chave foram conferidos por tamanho/hash;
rpmkeys verificou a assinatura com o fingerprint publicado pelo fornecedor numa
base RPM temporária. O controlador comparou os dois membros regulares/modos
com o cabeçalho assinado; rpm2cpio/cpio nativos extraíram só dockerd/docker-proxy
para ficheiros privados, com limite de output/timeout. Ambos têm de coincidir com
os hashes fixados antes de outro snapshot por run. Nenhuma chave ou pacote foi
instalado no anfitrião, nem se executou nele o Docker selecionado. A receita
fixa ferramentas do teste, sem criar outro requisito desejado para a estação.

O guest recebeu os membros e voltou a conferir os bytes, root:root/modo e labels.
Instalou somente o Bubblewrap Fedora já fixado e executou o validador existente
em namespaces privados, sem daemon, sockets ou dados Docker. Passaram rejeição
de candidatos inválidos, plano/preflight, criação do JSON, idempotência, reboot,
rollback até ausência, backup 0600 e reposição dos bytes/modo de uma configuração
sintética anterior. Uma edição posterior foi conservada. Após interrupção de
outra publicação, apply ficou bloqueado até recover repor o JSON/modo anteriores.
As fixtures/executáveis foram removidos e o inventário RPM do cenário regressou;
imagem original intacta e credenciais locais de controlo removidas.

Duas tentativas anteriores ficaram paradas/retidas. A primeira
445feb99dc1748d7b50ff11799c31f92 parou no plano. Probes nessa VM, com o mesmo
parser público reposto, mostraram que --validate exige docker-proxy para resolver
userland-proxy-path. Acrescentou-se o segundo membro do mesmo RPM; o JSON não foi
alterado para dispensar a dependência. Os membros passam também por fsync para
preservar diagnóstico após terminação do guest. A segunda
7df088a6970c481ea25f7c75ddceb568 passou a criação e parou numa preparação do
fixture: o rollback tinha removido o diretório criado e a próxima fixture tentou
escrever sem o recriar. Corrigiu-se somente essa preparação. Não se atribui aos
runs falhados a remoção de credenciais do run completo.

Passaram 11 testes direcionados, Ruff e 1557 testes nativos em 168,998 s, sem
skips. A mesma árvore passou 1557 no Fedora 44 em 104,765 s, com 30 skips explícitos;
34 payloads construídos, sem aplicação system no contentor. Scanners completos
e tetos absolutos do benchmark passaram. A comparação adicional, em cinco amostras
contra 9d9808c9eb2d3d02895a994ba4fe394a83857ecf, passou a regra relativa com o
mesmo contrato: restore 3,3172/3,2845 s, razão 1,010; diff 0,0661/0,0641 s,
razão 1,031. Não se usou referência alternativa ou alterou a referência da CI;
não é uma promessa de tempo noutro ambiente ou validação remota desta etapa.

A comparação dirigida dos dois executáveis públicos nativos coincidiu com os
membros assinados. São leituras separadas de bytes/metadados, sem prova do
instalador histórico, flags efetivas, runtime NVIDIA ou workloads. O launcher
global aceitou o preview desde /tmp com SYSWORKSPACE_REPO explícito para esta
worktree, sem mudar o registo default ou executar o cenário por esse preview.
Oito grupos/14 destinos têm agora prova integral dos seus ficheiros/ações;
quatro grupos/20 destinos permanecem sem ela. Mantêm-se 159 revisões brutas/155
para triagem, as exclusões de Coucou/projetos e a suspensão de commits/publicação.

Relatórios privados local/docker-daemon-vm-final-report.json,
local/docker-daemon-vm-full-native-gate.log, local/docker-daemon-vm-fedora-report.json,
local/docker-daemon-performance-comparison.json, local/docker-parser-native-public-match.json
e local/docker-daemon-global-cli-preview.json. [Contrato e limites](../automation/testing/VM.md#docker-json-com-parser-público-sem-daemon).

## Regra USB libvirt privilegiada em VM — 23-10-2026

O run 8ae3909977c34a5695f857623e065cdb passou a árvore
d442fe8277da3ffbc18150bdb76054b77ca57979 em três boots/dois reboots, sem power
cuts. As fases root exigiram Enforcing e a guarda de guest antes de NSS, paths
ou comandos. O parser nativo recusou a regra sem o grupo libvirt; depois de
criar um grupo vazio com GID sintético, o gestor system publicou a única fonte
declarada, root:root 0644, com labels conferidos e aplicação idempotente.
Não houve ação de serviço: o watch global de reload não corresponde a /etc/udev.

Após reboot, passaram rollback até ausência e preservação de uma edição
independente posterior. Outra publicação foi interrompida antes das ações;
após novo reboot, apply ficou bloqueado até recover repor ausência. O grupo
sintético foi removido e os hashes das seis tabelas ativas de contas regressaram
à baseline. Imagem original intacta e credenciais locais de controlo removidas;
o overlay/logs continuam privados. Não houve udev control/trigger/test, acesso
USB, libvirt/virsh, mounts ou guests; ACL/uaccess/SELinux de dispositivos e
passthrough reais continuam fora da prova.

O primeiro run 57b54f14461f4b7dabc68aa6e054179c terminou com JSONDecodeError na
delegação: o apply fresco encaminhava stdout do helper para o canal JSON.
A chamada passou a usar diretamente o mesmo motor com Env/stream privado;
idempotência/bloqueio continuam no coordenador. Não se alteraram os gestores,
a fonte udev ou a estação. O run falhado está parado e retido para diagnóstico;
não se atribui a ele a remoção das credenciais feita no run completo.

Passaram sete testes direcionados, Ruff e 1546 testes nativos em 147,253 s,
sem skips. A mesma árvore passou 1546 no Fedora 44 em 102,518 s, com 30 skips
explícitos; foram construídos os 34 payloads, sem aplicação system no contentor.
Scanners completos e benchmark passaram: restore 2,4052 s/diff 0,0644 s medianos
em três amostras, sem mudar a referência. O launcher global desde /tmp aceitou
o preview do cenário com SYSWORKSPACE_REPO explícito para a worktree revista;
não mudou o registo default ou executou o cenário por esse preview.

A matriz passa a sete grupos/13 destinos provados. Faltam cinco grupos/21 destinos
nessa dimensão: session, power, network, nvidia-cdi e docker-daemon. Mantêm-se
159 revisões brutas/155 para triagem após quatro exclusões explícitas. A consulta
readonly adicional ao estado offline do DNF não teve autenticação não interativa;
não se assumiu concluída a atualização nem se removeu LinuxToys.

Relatórios privados local/libvirt-usb-vm-report.json,
local/libvirt-usb-vm-final-full-native-gate.log,
local/libvirt-usb-vm-final-fedora-report.json e local/libvirt-usb-global-cli-preview.json.
Commits/publicação continuam suspensos. [Contrato](../automation/testing/VM.md#regra-usb-libvirt-sem-dispositivos).

## Afinação Ollama e restart nativo — 23-10-2026

O run 134bc74a967b49428ea927026f13f865 passou a árvore
f498f98f82ad95e91aa2fce3d53998044267253e em quatro boots/três reboots, sem
power cuts, com Enforcing obrigatório nas fases de gestão. A prova base do
bundle/conta/unidade mantém-se; a extensão aplica o grupo ollama separado pelo
mesmo motor system. As quatro preferências esperadas são derivadas dos bytes
do drop-in autoritativo, sem duplicação de valores desejados.

Com o daemon privado ativo, aplicação, rollback e recover alteraram InvocationID,
conservaram a API vazia e carregaram/retiraram as quatro propriedades Environment
selecionadas. O controlo inativo passou apply/rollback sem iniciar o serviço:
o restart do gestor usa try-restart. A aplicação combinada foi idempotente, sem
outro journal. Interrupções após publicação e antes das ações foram recuperadas
após reboot, primeiro para a unidade base e depois para o drop-in; novos apply
ficaram bloqueados até recover. A segunda recuperação ocorreu com consumidor
privado ativo e exigiu restart efetivo para retirar a afinação pendente.

A conta/bundle sintéticos foram removidos e as tabelas ativas/inventário RPM
regressaram. Imagem original intacta, credenciais locais de controlo removidas,
overlay/logs privados retidos. Não houve operação no daemon, modelos, rede ou
configuração nativa. Não prova inferência, GPU, benefícios de desempenho,
composição AI Local ou durabilidade do bundle perante power loss.

Passaram 24 testes direcionados e Ruff. A mesma árvore passou 1539 testes nativos
em 155,173 s, sem skips, e 1539 no Fedora 44 em 106,785 s, com 30 skips explícitos.
Passaram scanners completos e benchmark: restore 2,3862 s e diff 0,0637 s medianos
em três amostras, executados em paralelo com os ensaios isolados; não constituem
uma nova referência de desempenho. Os 34 payloads foram construídos sem aplicação
system no contentor. A matriz passa a seis grupos/12 destinos provados, com seis
grupos/22 destinos ainda sem prova integral. A fila de responsabilidades mantém
159 registos brutos/155 para triagem após quatro exclusões explícitas.

Relatórios privados local/ollama-tuning-vm-report.json,
local/ollama-tuning-full-native-gate.log e local/ollama-tuning-fedora-report.json.
O validador commit é apenas preflight do índice: não criou commits ou publicação.
[Contrato do cenário](../automation/testing/VM.md#serviço-ollama-com-bundle-público-e-conta-descartável).

## Renovação de três provas system — 23-10-2026

As provas anteriores de journald, performance e peripheral-rules usavam versões
de system.py/system_root.py diferentes das atuais, embora as fontes dos grupos
coincidissem. Foram repetidas no índice ebf404eaef2e385910b7d59f2701070df84d1fd3,
com três boots por cenário: journald run 6452c87a04fe436a8bac3e3e83db03d2,
performance run 63607fc39a0e4c51b112c8f46a160bda e peripheral-rules run
3451091007b3414a8858bad5573d8a0f. Passaram aplicação, idempotência, rollback,
interrupção controlada e recover previstos em cada cenário. A imagem original
ficou intacta e as credenciais de controlo foram removidas em todos.

A matriz derivada do manifesto e das provas locais identifica cinco grupos/11
destinos com o conjunto de ficheiros/ações ensaiado usando gestores/fontes atuais;
sete grupos/23 destinos ainda sem prova integral identificada. São contagens da
camada system, separadas de HOME, pacotes, tooling e comportamento físico.
[Matriz e limites por grupo](COVERAGE.md#provas-por-grupo-system--23-10-2026).
Não houve mudanças de código após a suite de 1530 testes da etapa Ollama,
apenas documentação e estes ensaios de atualização. Não se aplicaram políticas
na estação nem reconciliou Coucou.

Relatórios privados local/group-refresh-journald-report.json,
local/group-refresh-performance-report.json, local/group-refresh-peripheral-report.json
e local/system-group-proof-matrix-current.json. A versão anterior da matriz fica
em local/system-group-proof-matrix-before-refresh.json, sem reescrever os runs antigos.

## Serviço Ollama privilegiado em VM — 23-10-2026

O run 62fab5264c3340a09cb7379c798e9cb8 passou a árvore
6a5646d26296d5aa17c1ecea314fe1b3fdf92edd em três boots/dois reboots,
sem power cuts e com SELinux Enforcing exigido nas fases de gestão. O mesmo
bundle público fixado foi reconstruído em /usr/local, com os 19 regulares/nove
links, root:root e labels conferidos. A conta ollama era sintética, bloqueada e
com HOME/modelos novos; nenhum UID, identidade ou dado da estação foi adotado.

O gestor system aplicou apenas o grupo ollama-service, com parser nativo,
idempotência pelo coordenador e preservação de disabled. A API v0.24.0 e tags/ps
vazios passaram no namespace privado do processo verificado, antes/depois do
reboot. O rollback do ficheiro passou; uma publicação interrompida antes das
ações bloqueou novo apply e foi recuperada após outro reboot. Tabelas ativas de
contas e inventário RPM regressaram; removeram-se a conta/bundle do fixture e
apenas o Bubblewrap acrescentado. A imagem original ficou intacta e as credenciais
locais de controlo foram removidas. O overlay/logs privados permanecem até cleanup.

Quatro tentativas anteriores, todas paradas, ficaram registadas com as falhas
do fixture: rename entre subvolumes /var e /usr/local; opção useradd -K não
suportada; expectativa de journal idêntico usando diretamente o helper root em
vez do coordenador; e controlo de processo baseado no dono de /proc/PID/exec
imediato. O código foi corrigido com staging junto dos destinos, opções de conta
já ensaiadas e limpeza que admite USERGROUPS_ENAB, coordenador nas verificações
de idempotência/bloqueio, captura explícita de logs e credenciais reais do kernel
com espera limitada. Não se alteraram os gestores de produção ou a unidade.
A tentativa 66fe8a1837d7458987ac5991db189bd1 passou depois; o run final acima
acrescenta a condição explícita Enforcing, sem atribuir essa verificação ao anterior.

Passaram 15 testes direcionados, incluindo recusa do host/rede não privada,
limites de payload/ativação, colisões de identidade, falhas de cleanup, dois
filesystems reais temporários, UID/GID/executável e espera/rejeição do exec.
A mesma árvore passou 1530 testes nativos em 139,049 s, sem skips, e 1530 no
Fedora 44 em 106,492 s, com 30 skips explícitos; os 34 payloads foram construídos
sem aplicação system no contentor. Scanners completos e Ruff passaram. A CLI
global foi consultada desde /tmp, com --json e candidato inexistente, sem o abrir
ou executar testes. Nenhuma configuração nativa, workload ou componente Coucou
foi alterado; commits/publicação permanecem suspensos.

Relatórios privados local/ollama-service-final-vm-report.json,
local/ollama-service-final-full-native.log, local/ollama-service-final-fedora-report.json,
local/ollama-service-final-scanners.log e local/ollama-service-global-cli-preview.json.
Os erros anteriores permanecem nos diretórios dos respetivos runs.
[Contrato e limites](../automation/testing/VM.md#serviço-ollama-com-bundle-público-e-conta-descartável):
receita fechada de guest, sem instalador de produção, upgrade entre releases,
power loss do par binário/bibliotecas, GPU/inferência/modelos reais, conta/drop-ins
nativos, ativação automática ou prova da política AI Local. O grupo conserva um
único writer e os paths de journals/locks existentes.

## Lifecycle dos RPMs externos condicionado à evidência — 23-10-2026

A árvore 5d61dedc876a0ed86a7533c3a7072885446a80ed passou 1515 testes nativos
em 131,225 s, sem skips, e 1515 no Fedora 44 em 100,019 s, com 30 skips explícitos.
Conserva restauro HOME/idempotência/rollback e 34 payloads construídos, sem
aplicação system. Scanners completos, Ruff e preflight do índice passaram.

Passaram 11 testes de package_policy, 13 de captura e 22 de catálogo. Os quatro
novos testes verificam atribuição limitada e consulta offline, ausência/conflito
de razões entre versões, primeira regra e preservação da fila/fontes quando a
evidência deixa de servir. wireguard-tools conserva o provider externo existente;
39 observações recebem lifecycle rpm-dnf, somando 53 decisões com base/installer.
A regra não aceita apenas a classe histórica; exige o TSV público correspondente
e referencia o seu hash, sem inventar data ou presença/instalador atuais.

A comparação offline confirmou os mesmos 2466 recursos/2196 relações, classes,
estado desejado e seleção de gestão. Só 39 recursos ganharam o contrato limitado
e a ligação ao procedimento. As 159 revisões, incluindo 66 pacotes, permanecem.
Nenhum pacote, configuração nativa, baseline ou writer de ficheiros foi alterado;
origem, configuração, recuperação e consumidores desconhecidos continuam abertos.
[Contrato e operação](../domains/packages/OBSERVED.md#ciclo-de-vida-externo-condicionado-à-evidência--23-10-2026).

Relatórios privados local/external-lifecycle-offline-contract.json,
local/external-lifecycle-full-native.log, local/external-lifecycle-full-fedora-report.json
e local/external-lifecycle-full-scanners.log. A verificação de 1001 destinos locais
inline de Markdown não encontrou ficheiros em falta; não valida anchors, URLs
externos ou toda a gramática Markdown. Commits/publicação continuam suspensos.

## Daemon Ollama sem modelos no contentor — 23-10-2026

A árvore 0980bd589f25db6bfd19f9709daace0187d0a5e0 passou o bundle oficial
fixado existente, mantendo as conferências dos 19 regulares/nove links e duas
fronteiras de recuperação por cp/mv. A extensão iniciou o daemon dessa geração
duas vezes em UID1000, HOME/modelos privados vazios e namespace apenas com lo.
Passaram GET /api/version v0.24.0 e /api/tags e /api/ps com listas vazias,
recolha dos dois filhos, listener fechado após cada stop e inventário final igual.
Não houve inferência, download de modelos, cloud, GPU, API/modelos da estação,
serviços nativos ou aplicação do grupo ollama-service. O contentor foi removido.

Os 18 testes direcionados passaram em 0,095 s, incluindo os sete novos controlos
de recusa do host/rede não isolada, endpoints fixos, limites de resposta, ausência
de proxies/redirects, versão/modelos, restart e cleanup em falha. O controlador
recusa relatórios de artefacto válido sem os controlos do daemon. Ruff e preflight
do índice passaram. A mesma árvore passou 1511 testes nativos em 132,936 s,
sem skips, e 1511 no Fedora 44 em 101,160 s, com 30 skips explícitos; os 34 payloads
foram construídos, sem aplicação system. Scanners completos passaram. Relatórios
privados local/ollama-daemon-full-native.log, local/ollama-daemon-full-fedora-report.json
e local/ollama-daemon-full-scanners.log, além de
local/ollama-daemon-targeted-tests.log, local/ollama-daemon-official-report.json
e local/ollama-daemon-preflight-index-gate.log.

[Contrato do cenário](../automation/testing/README.md#bundle-ollama-num-fedora-descartável)
e [responsabilidades](../domains/services/OLLAMA.md). Não prova instalação root,
systemd/conta de produção, SELinux dos destinos finais, durabilidade, upgrade
entre releases, inferência/GPU ou recuperação de modelos reais.

## Fonte global perfil conciliada com revisão existente — 23-10-2026

A fonte veio de d47b66f7613bac305bfd22cda5ae95f65bd0a10d:home/.local/bin/perfil,
sem captura ou escrita do destino nativo. SHA256
7490ce6425449f91891869a46392c10a29e6087a4702f3603c03769c36a3dcbc coincide
com o helper instalado e conserva a sincronização de energia/serialização de
ações já versionadas noutra branch. Mapeamento, modo, capture e históricos
permanecem; a fixture mantém o before anterior e fixa o after revisto.

Passaram 26 testes de perfil com clientes simulados, cinco de layout e Ruff.
O drift da seleção binary:perfil reportou um ficheiro ok, zero drift/unknown e
um recurso binário excluído da comparação de ficheiros. Não se executou o helper,
instalou o ficheiro, mudou energia ou criou um journal para reclamar a instalação
anterior. Consumidores/plugins/preferências Coucou/DMS e outras worktrees foram
preservados. [Fonte, consumidores e recuperação](../domains/hardware/PROFILES.md#conciliação-da-fonte-global-já-versionada).

Relatórios privados local/perfil-source-reconciliation-tests.log,
local/perfil-source-layout-tests.log e local/perfil-reconciled-native-drift.json.
A árvore a352bcaac86ceaaab988a45220450b61c63ff11d passou depois 1504 testes
nativos em 135,939 s, sem skips, e 1504 no Fedora 44 em 101,595 s, com 30 skips
explícitos. Construíram-se os 34 payloads sem aplicar system; scanners completos
passaram. Relatórios privados local/perfil-final-full-native.log,
local/perfil-final-fedora-report.json e local/perfil-final-scanners.log. Os 1498
anteriores precedem esta conciliação funcional da fonte; as provas de boot/rede
anteriores mantêm o seu âmbito, sem serem atribuídas novamente a esta árvore.

## Controlo DNS IPv6 reforçado e decisões da conta — 23-10-2026

O run 45540ffaa2ab4b5abe855aefbe3f475d passou a árvore
8049bbbdb94bdcc2b22b3df306154238ebd614a9, um boot/zero reboots, com o endereço
IPv4 do peer retirado antes da resolução por IPv6. Continuaram a passar root/split,
A/AAAA, seleção do diagnóstico e recuperação DNS/links/inventário RPM. A base
ficou intacta, SELinux reportou Enforcing e as credenciais de controlo foram removidas.
Relatório privado local/dns-transport-control-final-vm-report.json.

Uma tentativa anterior foi recusada por index.lock durante exportações concorrentes,
antes do arranque da VM. A repetição foi preparada depois da exportação do contentor;
não se removeram locks ou mudaram os controlos. A primeira suite após a decisão
do utilizador falhou duas expectativas antigas que ainda exigiam Codex desconhecido.
Os testes passaram a usar uma observação privada sintética sem política: conservam
unknown, SENSITIVE, ausência de estado desejado e presença na fila. Codex conserva
SENSITIVE e a preservação escolhida, sem implantação ou captura. Passaram os 20
testes desse módulo e 27 application-state antes da suite completa seguinte.

A árvore b909ef0dfab469010a08a634c569bf3fdcdf9bdd acrescenta apenas essas correções
de testes à prova VM. Passaram 1498 testes nativos em 137,910 s, sem skips, e
1498 no Fedora 44 em 105,063 s, com 30 skips explícitos; construíram-se os 34
payloads sem aplicar system. Scanners completos e Ruff passaram. Relatórios privados
local/platform-final-review-full-native.log, local/platform-final-review-fedora-report.json
e local/platform-final-review-scanners.log. As alterações posteriores são documentais.
Não se alterou a rede/DNS da estação nem se fizeram commits/publicação.

## Autostarts globais vendor — 23-10-2026

Dez inputs regulares da baseline generated-units coincidiram em SHA256/modo/dono
com os cabeçalhos RPM locais. Só depois se extraíram campos fechados Name,
basename Exec e condições/booleanos; sem argumentos, conteúdos ou dados privados.
O décimo primeiro input, ABRT, é symlink: a revisão comparou o destino exato
esperado pelo RPM e verificou o alvo público regular com metadados estáveis.

Não se leram overrides HOME, cofres, identidades, AVCs ou corpos de workloads,
executaram apps/generators, alteraram serviços ou inferiu ativação por NoDisplay.
[Papéis, fontes e limites](../domains/services/PROVENANCE.md#inputs-autostart-globais-revistos--23-10-2026).
São consultas/documentação, sem alteração de manifestos ou da fila 159.

## Estado observado escolhido para sete nomes da conta — 23-10-2026

O utilizador escolheu preservar Antigravity, Codex, JOPDF, connections.db,
org.gnome.Ptyxis, phtland e session apenas como estado local observado. O novo
agrupamento administrativo não atribui produtores, formatos ou raízes efetivas.
O lstat anterior encontrou seis diretórios e um regular, sem ler conteúdo, filhos
ou destinos de links; Coucou não foi inspecionado. [Decisão e recuperação](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#sete-nomes-preservados-por-decisão-do-utilizador--23-10-2026).

O controlo offline confirmou só sete revisões fechadas e um app administrativo,
sem mudança das classes, fontes, recursos declarativos, seleção ou outras filas.
A seleção HOME recusa este agrupamento. São 2466 recursos/2196 relações, 113
políticas, 159 revisões e 245 referências/242 fontes. A configuração restante
na fila é Coucou, já excluída; pacotes/unidades/executáveis continuam separados.

Passaram os 27 testes application-state e 22 de catálogo, além de Ruff. Um teste
antigo dependia de Codex continuar desconhecido; passou a injetar uma observação
sintética sem política, mantendo a exigência de que um caso não revisto continue
visível e de que só as oito políticas selecionadas nesse teste reabram revisões.
A lógica de runtime não mudou; a suite completa de 1498 precede esta decisão.
Relatório privado local/observed-account-decision-offline-contract.json.

## Metadados das bibliotecas externas e input LLVM — 23-10-2026

RPM e DNF instalado/cache-only reportaram os 40 nomes external-native selecionados;
as razões DNF continuam External User. Só llvm21-libs tem uma entrada config nos
cabeçalhos desse conjunto. O input selecionado ld.so.conf.d coincidiu com o digest
SHA256/modo/owner RPM, com ficheiro regular e leituras estáveis. Não se leram os
restantes payloads, importou código ou executou ldconfig/scripts/transações.

A consulta não alterou fontes, manifestos, classes, requisitos ou a fila 166.
Os 39 nomes sem flag config não são prova de ausência de estado pessoal; histórico,
consumidores e recuperação continuam separados. [Gestão e limites](../domains/packages/OBSERVED.md#atualização-dirigida-das-bibliotecas-externas--23-10-2026).
Esta etapa é de diagnóstico/documentação após a suite de 1498, sem código novo.

## DNS nativo em isolamento — 23-10-2026

O run 010bf14d7f8b4f46a9cb70ae43ca7a22 passou o cenário network-dns na árvore
f612a0bde742690b054c398ea994fdbb4ef5f555, um boot/zero reboots. Apenas dnsmasq
assinado foi acrescentado no guest, com a base protegida, e removido no fim;
o inventário RPM original foi confirmado. O resolved usou root/split domains,
A/AAAA e DNS por IPv6; a seleção genérica do diagnóstico coincidiu com os âmbitos
nativos. Reposição de DNS/links, limpeza de filhos/namespaces, base intacta e
remoção de credenciais de controlo foram confirmadas. SELinux reportou Enforcing.

Nove testes de proteção/contrato e Ruff passaram. A fase inicial de teste corrigiu
uma expectativa do teste por um campo reboots que não existe no preview atual;
a interface existente manteve-se. O preflight passou antes do primeiro ensaio VM.
Não se fizeram queries/mudanças DNS ou instalações no anfitrião. Não há prova de
VPN/fugas, DNSSEC/TLS, persistência após reboot ou todos os efeitos de scriptlets.
[Contrato](../automation/testing/VM.md#cenário-network-dns) e relatório privado
local/dns-fixture-first-vm-report.json.

A árvore 2161cc05177e479424d7886d7ef496ba427a63e0 difere da prova VM só em
documentação. Passaram 1498 testes nativos em 134,747 s, sem skips, e 1498 no Fedora 44 em
103,003 s, com 30 skips explícitos; os 34 payloads foram construídos sem aplicar
system. Os scanners completos passaram. Relatórios privados
local/dns-fixture-final-full-native.log, local/dns-fixture-final-fedora-report.json
e local/dns-fixture-final-scanners.log. Não se alteraram políticas críticas,
instalaram pacotes no anfitrião ou fizeram commits/publicação.

Depois, só o metadado procedure do componente dns passou a apontar para o novo
guia do domínio. O controlo offline confirmou recursos/relações/fontes/classes e
pendências iguais; a CLI global em /tmp apresentou esse procedimento. Passaram
os 22 testes existentes de catálogo. Esta revisão documental/de metadados sucede
à árvore da suite completa, sem alteração dos executáveis ensaiados na VM.

## Routing: tráfego TCP marcado em VM — 23-10-2026

O cenário network-routing passou a árvore 35830110977ee98727a4283f8b3f79c2a0d33376,
run fce225f0168a4e99bd963e3722da0f52, um boot/zero reboots. Os testes anteriores
de regras/rotas/conflitos e concorrência continuaram a passar. A extensão confirmou
identidades TCP dos peers LAN/VPN, timeout com o dummy após perda da rota VPN,
controlo WAN quando esse dummy é retirado e preservação/política IPv6 independente.
Um erro de rede genérico não satisfaz a expectativa de timeout.

Foram removidos os servidores/namespaces próprios e verificados links/regras do
namespace principal do guest. A imagem base ficou intacta e as credenciais
temporárias de controlo foram removidas. Não houve tráfego, mudanças de regras,
VPN, DNS, firewall ou autenticação na estação. Relatório privado
local/routing-traffic-final-vm-report.json. [Contrato](../automation/testing/VM.md#extensão-de-tráfego-tcp-sintético).

Passaram doze testes de guarda, preview, política, cliente sem socket real e
limpeza sob falhas, além de Ruff e preflight do índice. A mesma árvore passou
1489 testes nativos em 132,858 s, sem skips, e a suite Fedora 44 de 1489 testes
com 30 skips explícitos. Construíram-se 34 payloads sem aplicar system e passaram
os scanners completos. Relatórios privados local/routing-traffic-full-native.log,
local/routing-traffic-final-fedora-report.json e local/routing-traffic-full-scanners.log.
As alterações posteriores desta etapa são documentais; a prova VM não foi repetida
por esse motivo. Não se fizeram commits, publicação ou testes na rede ativa.

## Executáveis HOME declarados e divergência entre branches — 23-10-2026

A consulta drift existente verificou separadamente 21 executáveis HOME regulares
com gestor declarado: 20 ok e uma diferença de conteúdo em perfil. Coucou,
coucou-spotify-background e dms-session-local foram excluídos. Não se executaram
helpers, aplicações, clientes de energia, reloads ou capturas de estado privado.
O relatório privado é local/declared-home-executables-native-drift.json.

A comparação limitada com fontes Git encontrou os bytes nativos de perfil no
commit local 1825ba7162f1f91b2a41872f4af5fb59b90501d3 de fix/dms-estabilidade,
sem mudança local desse ficheiro na outra worktree. Isso distingue uma divergência
entre branches de um conteúdo sem fonte conhecida; não prova instalador histórico.
Preservaram-se ambas as versões e os outros checkouts. Não se fechou uma revisão
de origem ou declarou toda a conta conforme. [Âmbito e conciliação futura](../domains/hardware/PROFILES.md#comparação-do-helper-entre-branches--23-10-2026).

## Hyprshell e Crossnote: preservação delimitada — 23-10-2026

As duas políticas usam referências upstream e preservam apenas os namespaces
observados, sem executar launcher, plugins, previews, exports, config.js ou
servidores. Notebooks e ambientes conservam a gestão dos projetos; os inputs
HOME existentes não mudam. A consulta RPM não encontrou os nomes exatos, sem
concluir ausência global ou necessidade de instalar/remover aplicações.

O controlo offline confirmou só duas revisões fechadas, com classes, recursos
declarativos, fontes, seleção e outras filas intactos. Passaram os 27 testes de
application-state e 22 de catálogo: 2465 recursos/2189 relações, 106 políticas,
166 revisões e as mesmas 245 referências/242 fontes. Relatório privado
local/launcher-notebook-offline-contract.json. A suite completa de 1482 continua
a baseline runtime; esta etapa altera só metadados/documentação.

## LinuxToys: decisão e remoção adiada — 23-10-2026

O utilizador confirmou instalação sem uso e pediu remoção. O plano DNF nativo,
sem plugins/repositórios/autoremove, propôs remover apenas linuxtoys 7.7.1-1
x86_64; recusou a transação e avisou que uma atualização offline Quickshell seria
invalidada. O utilizador escolheu adiar a remoção até a atualização terminar.
Não se invalidou a operação, alteraram pacotes, leram registos de ações ou
executaram aplicações. [Procedimento e limites](../domains/automation/LINUXTOYS.md).

O controlo offline, sem HOME ou subprocessos, confirmou apenas um novo app e a
revisão do seu namespace; classes, recursos declarativos, fontes e outras filas
ficaram iguais. O plano HOME recusa esse agrupamento. Passaram os 27 testes de
application-state e 22 de catálogo: 2465 recursos/2187 relações, 104 políticas,
168 revisões e as mesmas 245 referências/242 fontes. A suite completa de 1482
abaixo precede esta revisão de metadados; não foi repetida sem mudança runtime.

## Consumo nativo do fragmento Atuin — 23-10-2026

O teste real em test_toml_fragment.py aplica só o fragmento Atuin num HOME
sintético e executa /usr/bin/atuin init zsh em Bubblewrap, sem HOME/rede/sockets
da conta. O nativo aceitou a composição, preservou os campos sintéticos não
selecionados e não os exportou. O mesmo input com enter_accept de tipo errado
falhou com diagnóstico de boolean; a reaplicação e o rollback também passaram.
Não se executou o código gerado, abriu histórico/autenticação ou mudou a shell.

O RPM local reportou 18.12.1-4.fc44; não é prova de assinatura ou de TUI/comandos/
sync. O upstream main agora documenta layout mais recente; não se migraram dados
ou aplicaram esses defaults à versão instalada. O teste opcional distingue
executável público ausente de erro da aplicação; skip não é prova nativa.
[Contrato e limites](adr/0016-partial-toml-preferences.md#consumo-nativo-atuin-em-isolamento--23-10-2026).

A árvore 9b381b08628d749d7b20648d65b8a387920d0762 passou 1482 testes nativos
em 135,368 s, sem skips, e 1482 no Fedora 44 em 100,534 s, com 30 skips
explícitos. O skip adicional corresponde ao consumidor Atuin opcional ausente
no contentor; não invalida a prova nativa acima nem a substitui. Foram construídos
os mesmos 34 payloads, sem aplicar system; Ruff e scanners completos passaram.
Relatórios privados local/atuin-consumer-final-full-native.log,
local/atuin-consumer-final-fedora-report.json e local/atuin-consumer-final-scanners.log.

A CLI global foi também consultada a partir de /tmp: paths shell encontrou as
duas fontes HOME existentes, inspect chatgpt-desktop localizou o componente
externo e test --environment vm --scenario bootloader-recovery mostrou o plano
sem executar a VM. As três consultas usaram a worktree de desenvolvimento.

## Input Docker convencional e unidades do anfitrião — 23-10-2026

A leitura dirigida confirmou bytes iguais à fonte preparada, root:root 0644 em
/etc/docker/daemon.json. Só foram guardados hash/metadados, sem conteúdos JSON,
API, GPU ou workloads. O contexto observado unconfined_u:object_r:container_config_t:s0
difere do default matchpathcon no campo user; não se declarou equivalência nem
alterou labels. ACL/restantes atributos, flags/config-file, memória do daemon,
origem histórica e adoção continuam por rever.
[Contrato](../domains/containers/DOCKER-CONFIG.md#comparação-nativa-de-leitura--23-10-2026).

A consulta nativa existente live --origins --check passou para docker.service,
docker.socket e containerd.service: três unidades, metadata completa/fresca no
âmbito suportado. Não leu os conteúdos dos seus overrides, reiniciou unidades,
contactou o socket/API Docker ou pediu autenticação. A comparação não publica
novos requisitos ou decisões de gestão; relatórios privados
local/docker-daemon-native-fingerprint-current.json e
local/docker-host-native-unit-metadata-current.json. A suite completa anterior
continua 1481; esta etapa é só de diagnóstico/documentação, sem alteração runtime.

## Estado de diálogos Qt, Yelp e Xarchiver — 23-10-2026

Três políticas administrativas preservam esses namespaces sem gerir histórico,
atalhos, favoritos, comandos, arquivos ou dados. As fontes primárias QSettings,
QFileDialog 6.10 e Xarchiver foram revistas, sem assumir versões/valores efetivos.
Yelp 49.2-1.fc44 e o seu schema público foram consultados por metadados/código
instalado, sem ler dconf. A consulta RPM não encontrou o nome xarchiver; não se
inferiu ausência de outras instalações, limpeza ou intenção de reinstalar.

O controlo offline fechou só QtProject.conf/yelp/xarchiver com HOME inacessível
e subprocessos proibidos. Fontes/classes/recursos declarativos, seleção HOME dos
três agrupamentos e outras filas ficaram iguais. Passaram os 27 testes existentes
de application-state e 22 de catálogo. São 2464 recursos/2186 relações, 103 políticas
e 169 revisões — 11 configurações, 66 pacotes, 40 unidades e 52 nomes executáveis;
245 referências/242 fontes permanecem. Esta revisão de metadados sucede à suite
completa de 1481 abaixo. [Responsabilidades e recuperação](../domains/desktop/PREFERENCES.md#diálogos-qt-documentação-e-arquivos).

## Sessão SSH/PAM por password em isolamento — 23-10-2026

O cenário authentication passou três boots/dois reboots na árvore preparada
73c2aa0a4727529df0dc450418e129b501e27f7b, run
1a4f686642e549e580e179b3696d82b1. Um servidor nativo numa namespace só de
loopback comprovou password correta, comando com UID21002 e recusa específica
da password errada antes/depois do reboot. UsePAM/configuração efetiva, chave
fixada, backend crypto-policies DEFAULT e SELinux Enforcing ficaram verificados.
O requisito U2F de system-auth e as stacks existentes mantiveram-se; os controlos
pamtester e a recuperação de perfis, ficheiros e pacotes também passaram.

Identidade, namespace e credenciais temporárias próprias foram removidas;
tabelas ativas/PAM coincidiram com os anteriores. Não se tocaram autenticação,
rede, identidades ou chaves da estação. O teste inicial recusou o resultado
terminal da tentativa errada; o fixture passou a usar uma tentativa no cliente
abaixo do limiar de desconexão do servidor, mantendo a exigência da recusa
específica. Não se aceitou exit 255 genérico nem se mudou o perfil PAM.

Passaram nove testes de proteção, incluindo limpeza real de ficheiros temporários
sob mocks após sucesso/falha, além dos testes de autenticação anteriores. Não é
prova de consola/greeter, YubiKey física, política SSH nativa ou recuperação offline.
Relatório privado local/ssh-password-final-vm-report.json. [Contrato e limites](../domains/security/AUTHENTICATION.md#sessão-ssh-com-password-e-identidade-sintética).

A árvore 078ff10096be3e1852b46036d9646ce9a60312bc acrescenta só documentação
e os dois testes adicionais de limpeza/alias à prova VM acima. Passaram 1481
testes nativos em 133,617 s e 1481 no Fedora 44 em 100,664 s (29 skips explícitos),
com os mesmos 34 payloads construídos sem aplicar system. Ruff e scanners
completos passaram. Relatórios privados local/ssh-password-final-full-native.log,
local/ssh-password-final-fedora-report.json e local/ssh-password-final-scanners.log.
Sem commits, publicação/CI remota própria ou alterações à autenticação/rede do host.

## Canal RPM e integração global ChatGPT desktop — 23-10-2026

O novo componente EXTERNAL reúne quatro caminhos associados ao RPM chatgpt por
metadados e um procedimento de consulta/reconstrução privada. O cabeçalho reportou
26.1013.40934-1.x86_64 e o URL oficial; a documentação Linux oficial confirma
RPM/canal Fedora. A leitura limitada do repo filtrou só escalares/URLs públicos,
com enabled/gpgcheck/repo_gpgcheck iguais a 1. Não se leram perfis, chaves privadas
ou dados autenticados, executaram aplicações, importaram chaves ou alteraram pacotes.

A disponibilidade dos artefactos não foi estabelecida: HEAD/GET do download e
GET de repomd.xml para a arquitetura exata devolveram HTTP403. Uma primeira
consulta sem expandir basearch foi identificada como inválida e substituída,
sem inferir ausência. Não se inventou URL de versão, checksum ou receita fixada.
Os conteúdos/assinaturas dos restantes inputs vendor permanecem não verificados.

O controlo offline confirmou só um recurso novo e zero alterações das relações,
recursos anteriores, fontes, seleções ou revisões. Paths mostra quatro localizações
externas sem fonte desejada; o plano HOME recusa a vista. Passaram os 22 testes
existentes de catálogo. São 2464 recursos/2183 relações, 100 políticas, 172 revisões
e as mesmas 245 referências/242 fontes. Esta revisão de metadados sucede à suite
completa de 1472 abaixo. [Procedimento e limites](../domains/development/CHATGPT-DESKTOP.md).

## Consulta Zsh/Atuin pelo componente shell — 23-10-2026

O agrupamento shell omitia o pacote Zsh e o .zshrc, ambos já declarados. A correção
acrescenta apenas duas relações no manifesto de aplicações; não muda fontes,
recursos declarativos, pacotes desejados, targets, políticas locais ou a fila
172. A comparação offline entre índice anterior e manifestos atuais confirmou
somente os dois novos membros/arestas; paths agora mostra a fonte Zsh existente.
O plano HOME pré-visualizou os dois targets sem executar o gestor.

O drift nativo seletivo confirmou Zsh, .zshrc e a folha Atuin: três ok, zero
drift/unknown, sete pacotes excluded por estarem fora dos grupos escolhidos.
Não se executaram a shell, source/hooks, sincronização ou aplicações. Passaram
os 27 testes existentes de application-state e 22 de catálogo. Catálogo:
2463 recursos/2183 relações, 100 políticas, 245 referências/242 fontes. A suite
completa de 1472 abaixo precede estas revisões de metadados/documentação.
[Consulta e limites](../domains/desktop/README.md).

## ABRT e preferências sealert — 23-10-2026

Duas políticas administrativas preservam os namespaces locais, sem abrir dados
de problemas, credenciais de reporting, alertas ou configurações da conta. A
consulta RPM confirmou ABRT 2.17.9-1.fc44 e setroubleshoot 3.3.36-3.fc44;
a leitura dirigida do browser.py público identificou a resolução do path,
preferências e migração legada. Não se importaram módulos ou executaram aplicações,
eventos, sugestões SELinux, testes de crash ou uploads. A documentação upstream
ABRT tem uma versão anterior; não se usa como prova dos campos atuais da conta.
[Responsabilidades e recuperação](../domains/system/DIAGNOSTICS.md).

O controlo offline com HOME inacessível e subprocessos proibidos fechou apenas
abrt/sealert.conf: classes, fontes, recursos declarativos e restantes filas iguais.
A vista sem targets continua recusada pelo plano HOME. Passaram os 27 testes
existentes de application-state e 22 de catálogo. São agora 2463 recursos/2181
relações, 100 políticas e 172 revisões: 14 configurações, 66 pacotes, 40 unidades
e 52 nomes executáveis; 245 referências/242 fontes mantêm-se. Estes metadados são
posteriores à suite completa de 1472 abaixo, sem novos pacotes/targets ou aplicação.
O resumo security também foi corrigido: o cenário authentication já tem pam_u2f
e testes PAM sintéticos, sem alegar login completo ou sucesso com chave física.

## Recuperação de cinco inputs UEFI shim/GRUB — 23-10-2026

O cenário bootloader-recovery passou na árvore preparada
bb232713caa2fb194b2f3278da607000020a1886, run
c84fc7cb94224c1cb9b1ea57293812e9. Quatro boots/três reboots reconstruíram
cinco ficheiros ausentes com o gerador GRUB e três RPMs locais assinados da
mesma versão, sem mudar o inventário de pacotes, BLS ou kernel por omissão.
Os três binários publicados coincidiram com digests do payload assinado;
os dois configs passaram o parser nativo. SecureBoot=1, SetupMode=0,
lockdown integrity e SELinux Enforcing mantiveram-se em todas as fases.

Rollback recusou uma edição posterior antes de restaurar qualquer destino,
restaurou bytes/owner/modo/xattrs e repetiu uma reparação interrompida depois
da transação nativa, antes do recibo final. O boot seguinte recuperou os originais;
o quarto confirmou o arranque recuperado. Não testa corte de energia, interrupção
dentro de DNF, identidade FAT, ESP perdida, instalação de raiz ou rescue media.
Base, código e fontes públicas do firmware ficaram iguais; as credenciais efémeras
foram removidas. Relatório privado local/bootloader-vm-final-report.json.

O primeiro ensaio recusou a reescrita BLS pelo scriptlet vendor; a leitura dirigida
confirmou a alteração. O gerador explícito com --no-grubenv-update mantém a igualdade
antes e depois de DNF, sem relaxar a verificação. O ensaio seguinte revelou que FAT
expõe contexto SELinux sem aceitar setxattr. A correção evita escrever atributos já
iguais e mantém erro em diferenças não suportadas; os dois casos têm testes novos.
Passaram 12 testes direcionados. As tentativas falhadas e o contentor anterior à
correção dos xattrs foram preservados; não são provas aprovadas.
[Procedimento](../domains/system/BOOT.md#recuperação-uefi-de-ficheiros-shimgrub),
[execução](../automation/testing/VM.md#cenário-bootloader-recovery).

A árvore 439f86a2a8b77d293c82bd5e401fdfb49e8bbdfb acrescenta só documentação
à árvore VM acima. Passaram 1472 testes nativos em 134,252 s e 1472 no Fedora
44 em 100,433 s (29 skips explícitos); 34 payloads foram construídos sem aplicação
system. Os scanners completos e Ruff passaram. Relatórios privados
local/bootloader-final-full-native.log, local/bootloader-final-fedora-report.json
e local/bootloader-final-scanners.log. Não houve commit, validação remota própria
ou alterações ao boot/pacotes do anfitrião.

## Imsettings: input declarado e seleção local — 23-10-2026

A vista imsettings reúne o input autostart existente e uma política administrativa
para a seleção local. O controlo offline fechou só observed-config:imsettings,
com classes, fontes, recursos declarativos, seleção HOME e restantes filas iguais.
O plano CLI pré-visualizou só o target existente; o drift seletivo confirmou bytes
e modo sem diferenças. Nenhum comando de switch, método, D-Bus ou aplicação foi
executado. Passaram 27 testes existentes de application-state e 22 de catálogo.
[Contrato e limites](../domains/desktop/PREFERENCES.md#imsettings-e-métodos-de-introdução).

Catálogo: 2462 recursos/2179 relações, 98 políticas e 174 revisões — 16
configurações, 66 pacotes, 40 unidades e 52 nomes executáveis. Mantêm-se as
245 referências/242 fontes, sem novos pacotes/targets. A suite completa de 1460
refere-se à árvore UEFI anterior; esta revisão posterior é de metadados/documentação.

## Restante namespace autostart — 23-10-2026

A política administrativa preserva entradas não selecionadas na aplicação/utilizador.
O controlo offline fechou só observed-config:autostart, com classes, fontes,
recursos declarativos, sete subconjuntos HOME e restantes filas iguais. A vista
sem targets não permite nova seleção HOME. Seeds privados e unidades geradas
conservam contratos/revisões separados. Não se percorreu a pasta, interpretou
Exec/TryExec ou iniciou qualquer entrada. Passaram 27 testes existentes de
application-state e 22 de catálogo. Os exemplos documentais agora usam a entrada
Solaar, cuja consulta offline passou; não promovem reconciliação DMS/Coucou.
[Contrato](../domains/services/README.md#restante-namespace-autostart).

Catálogo: 2461 recursos/2177 relações, 97 políticas e 175 revisões — 17
configurações, 66 pacotes, 40 unidades e 52 nomes executáveis. Mantêm-se
245 referências/242 fontes, sem novos pacotes/targets ou instalação. Esta é
uma revisão de metadados posterior à suite completa UEFI de 1460.

## Listas XDG de terminais e menus — 23-10-2026

As três políticas preservam xdg-terminals.list, gnome-xdg-terminals.list e menus.
A documentação distingue proposta/implementação xdg-terminal-exec, precedência
por desktop/fallback e menus/entradas .desktop; não identifica os consumidores
ou a escolha efetiva nesta conta. O path /usr/bin/xdg-terminal-exec estava ausente,
sem provar ausência de outras instalações/implementações. Não se executaram
seletores, launchers, interfaces ou comandos de entradas.

O controlo offline fechou exatamente três revisões sem HOME ou subprocessos;
fontes, classes, recursos declarativos, seleção HOME existente e outras filas
mantiveram-se. Passaram 27 testes existentes de application-state e 22 de catálogo.
São 2460 recursos/2176 relações, 96 políticas e 176 revisões: 18 configurações,
66 pacotes, 40 unidades e 52 nomes executáveis. As 245 referências/242 fontes
permanecem. Esta revisão não instala programas, altera a sessão ou reconcilia
DMS/Coucou. [Contrato e recuperação](../domains/desktop/PREFERENCES.md#seleção-xdg-de-terminais-e-menus).

A primeira tentativa colocou menus no agrupamento de sessão existente e um teste
recusou a expansão do seu contrato de três namespaces. A política passou para
desktop-menu-state, sem alterar o teste ou o âmbito anterior. As duas suites
foram repetidas após essa correção; a tentativa falhada não é a prova aprovada.

## Procps/top e dicionários Enchant — 23-10-2026

As duas políticas preservam preferências locais e listas pessoais, sem targets
ou pacotes novos. Manuais públicos e os manuais instalados procps-ng 4.0.6 e
enchant2 2.8.21 distinguem inputs/overrides, comandos Inspect e dados pessoais.
Não se executaram monitores/corretores, leram processos/palavras ou fundiram listas.
O controlo offline com HOME inacessível e subprocessos proibidos fechou exatamente
essas duas revisões e preservou fontes, classes, recursos declarativos, seleção
HOME e restantes filas. Passaram 27 testes existentes de application-state e
22 de catálogo. [Procps](../domains/system/README.md#preferências-procps-da-conta),
[Enchant](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#dicionários-pessoais-enchant).

São agora 2459 recursos/2173 relações, 93 políticas e 179 revisões: 21 configurações,
66 pacotes, 40 unidades e 52 nomes executáveis. Mantêm-se 245 referências/242 fontes.
A classificação OBSERVED não prova conteúdo público; dados e recuperação privada
continuam separados. Esta revisão de metadados é posterior à suite completa UEFI
de 1460 e não tem commit/CI ou instalação próprios.

## KIO, reciclagem e widgets Baloo — 23-10-2026

Quatro políticas em ficheiros preservam kiorc, ktrashrc, trashrc e
baloofileinformationrc. As fontes primárias distinguem confirmações, limites,
estado do worker e visibilidade de propriedades; não se atribuem campos nativos
ou um writer histórico exclusivo. O controlo offline com HOME inacessível e
subprocessos proibidos fechou só essas quatro revisões, preservando fontes,
classes, recursos declarativos e restantes filas. A seleção de plano HOME e os
paths de fontes de ficheiros ficaram iguais; não se listou a reciclagem, moveu
ou eliminou dados, carregou metadados ou iniciou indexação.

Passaram 27 testes existentes de application-state, 22 de catálogo e check.py.
São 2459 recursos/2171 relações, 91 políticas e 181 revisões: 23 configurações,
66 pacotes, 40 unidades e 52 nomes executáveis. As 245 referências/242 fontes
permanecem. São controlos de metadados posteriores à suite completa UEFI de 1460,
sem instalação ou validação de recuperação dos conteúdos privados.
[Contrato e recuperação](../domains/desktop/PREFERENCES.md#kio-reciclagem-e-apresentação-baloo).

## Swaync, nwg-displays e PDF Arranger — 23-10-2026

Três decisões administrativas preservam estes namespaces sem requisitos ou
targets novos. A comparação offline com HOME indisponível e subprocessos proibidos
fechou só essas revisões: fontes, classes, recursos declarativos e outras filas
permaneceram iguais. As vistas sem targets continuam recusadas pelo plano HOME.
Passaram 27 testes existentes de application-state e 22 de catálogo; check.py
também passou. Não se iniciaram clientes, alteraram máscaras/displays, abriram
PDFs ou reconciliaram DMS/Coucou. [Interfaces](../domains/desktop/ALTERNATIVES.md#swaync-e-nwg-displays),
[documentos](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#pdf-arranger).

O catálogo tem agora 2459 recursos/2167 relações, 87 políticas e 185 revisões:
27 configurações, 66 pacotes, 40 unidades e 52 nomes executáveis. Mantêm-se
245 referências/242 fontes. Estes controlos são de metadados posteriores à suite
completa UEFI de 1460; não implicam instalação, CI remota ou recuperação dos dados.

## Estado ROG e fronteira de hardware — 23-10-2026

Uma política em app:hardware-asus preserva rog na aplicação/utilizador e torna
o domínio hardware explícito. Mantêm-se os dois pacotes opt-in, sem targets ou
serviços novos. O controlo offline fechou só observed-config:rog e preservou
fontes, classes, recursos declarativos, seleção existente e outras filas.
O plano HOME continua a recusar a vista sem targets. A consulta RPM identificou
asusctl/asusctl-rog-gui 6.5.0-1.fc44 e o URL OpenGamingCollective; a fonte upstream
da mesma release distingue preferências/comandos/autostart, sem prova de bytes
nativos ou execução. Não se leu a conta, iniciou GUI/daemon ou mudou hardware.
[Contrato e recuperação](../domains/hardware/README.md#preferências-rog-da-conta).

Catálogo atual: 2459 recursos/2164 relações, 84 políticas e 188 revisões — 30
configurações, 66 pacotes, 40 unidades e 52 nomes executáveis. Mantêm-se 245
referências/242 fontes. A alteração de domínio do agrupamento administrativo
não muda domínio/gestor dos seus pacotes ou intenção de os aplicar.

## Preservação de três clientes privados — 23-10-2026

As políticas mozilla/google-chrome-for-testing/warp-terminal têm contratos e
limites documentados em [estado da conta](../domains/desktop/PRIVATE-ACCOUNT-STATE.md#outros-clientes-privados).
A comparação offline com HOME indisponível e subprocessos proibidos fechou só
três revisões: fontes, classificações SENSITIVE, recursos declarativos e outras
filas ficaram iguais. paths mostra convenções sem presença/deployment e o plano
HOME recusa a vista sem targets. Não se abriram perfis, executaram clientes ou
adotaram browsers/ambientes dos projetos. O catálogo tem 2459 recursos/2163 relações,
83 políticas e 189 revisões: 31 configurações, 66 pacotes, 40 unidades e 52 nomes
executáveis. Mantêm-se 245 referências/242 fontes. As evidências são locais;
não há publicação/CI ou aplicação nativa desta revisão.
Passaram 27 testes existentes de application-state, 22 de catálogo e o gate
do índice. A suite completa de 1460 refere-se à árvore UEFI anterior; não foi
repetida para estes metadados e documentação sem alterações do runtime.

## Inputs firewalld, teclado, monitores e perfil de escritório — 23-10-2026

A leitura suplementar autorizada do layout confirmou firewalld.conf como symlink
relativo para firewalld-workstation.conf. As cinco entradas de zones são os dois
XML próprios, dois backups .old e docker.xml; policies contém docker-forwarding.xml.
Um script fixado por hash recolheu só metadados e hashes de XML regulares,
sem seguir links ou ler backups. Quatro fixtures Bubblewrap passaram guardas de
tipos, tamanho e pais, incluindo recusa de relatório parcial. O alvo exato
firewalld-workstation.conf foi depois lido separadamente: hash igual ao digest
RPM local firewalld 2.4.4-1.fc44, root:root 0644, 4697 bytes. Não houve reload,
escrita, exportação de regras ou consulta de workloads; SELinux/xattrs, artefacto
RPM assinado, histórico e ruleset efetivo continuam fora dessa prova.

Três paths externos no catálogo e uma relação may-create-firewalld-objects
documentam o contrato condicional Docker. O controlo offline confirmou
effective=false, fontes/recursos declarativos e seleção de membros inalterados;
não nasce um writer de ficheiros ou reconciliação. A documentação upstream não
prova que aquele daemon escreveu os bytes nativos. [Contrato](../domains/networking/FIREWALL.md#integração-docker-e-objetos-firewalld).

As políticas para o stamp .gsd-keyboard.settings-ported, IBus, monitors.xml e
perfil LibreOffice passaram uma comparação offline com HOME indisponível e
subprocessos proibidos: exatamente quatro revisões fechadas, sem mudar classes,
fontes, recursos declarativos ou restantes filas. Passaram 27 testes existentes
de application-state e 22 de catálogo; não se executaram aplicações ou se leram
perfis/monitores da conta. Catálogo atual: 2458 recursos/2160 relações, 80 políticas,
192 revisões — 34 configurações, 66 pacotes, 40 unidades e 52 nomes executáveis.
As 245 referências/242 fontes permanecem. A suite completa de 1460 abaixo é anterior
a esta revisão só de dados/documentação; os seus controlos são os direcionados.

## Metadados de oito unidades e seis nomes globais — 23-10-2026

inspect --live --origins consultou oito unidades exatas, sem conteúdos, ambiente,
ações ou reload. Seis estavam loaded, completas/fresh nas propriedades selecionadas;
hyprpolkitagent e swaync estavam masked, com dependências/origens incompletas
explicitamente assinaladas. O drift separado dos dois componentes confirmou quatro
targets HOME ok e excluiu os dois estados de serviço sem requisito runtime.
Máscara conforme não transforma uma leitura parcial de dependências em completa.
Passaram os oito testes existentes de application-services.

A consulta binary de seis nomes usou só os seis diretórios globais e os backends
de metadados existentes; passaram 40 testes de proveniência. O local npm system
de codex associa-se a @openai/codex 0.157.0 e chatgpt a RPM, mas outros locais
permanecem sem provider confirmado. Aliases bin/sbin não contam como instalações
independentes. Não se seguiram alvos externos, leram programas, executaram versões
ou atribuiu o instalador histórico; não se publicou nova baseline nem se fechou
essas revisões. Relatórios privados em local/, sem mudanças ou commits.

## UEFI e indicadores Secure Boot no guest — 23-10-2026

O cenário uefi-boot passou com a árvore preparada
15b4e20c512e638ed42831dd03ef3de240889f4a, run
5579c24d3cbe42478ab338bb07117d6c. Dois boots/um reboot confirmaram UEFI,
SecureBoot ativo, SetupMode desligado, lockdown integrity e SELinux Enforcing,
kernel 6.19.10-300.fc44.x86_64. A imagem base e os três inputs públicos ficaram
iguais; só cópias privadas chegam ao pflash QEMU, código read-only e proteção
SMM. As credenciais temporárias foram removidas. NVRAM e inscrições do anfitrião não foram consultadas;
boot e pacotes do anfitrião não foram alterados por esse cenário.

Os três inputs fixados coincidiram com digests dos cabeçalhos locais edk2-ovmf
20260812-8.fc44.noarch. A URL pública exata do RPM respondeu a HEAD; não se
descarregou/verificou a assinatura desse artefacto nesta etapa. Uma primeira
execução também passou, antes de reforçar a revalidação: o controlo final exige
agora os caminhos públicos efetivamente consumidos e a mesma especificação,
sem escolher outra cópia válida se a original mudar/desaparecer. Passaram os
12 testes específicos e Ruff dos cinco Python do cenário; incluem a recusa de
Secure Boot inativo, SetupMode ativo, kernel sem lockdown, variáveis EFI fora
da seleção, aliases e substituição da fonte de verificação.

A prova não instala/recupera shim/GRUB, valida UKIs, todos os elos de assinatura,
recusa cada loader adulterado ou certifica firmware físico/MOK/TPM/hardware.
[Contrato](../domains/system/BOOT.md#ensaio-uefi-e-indicadores-secure-boot),
[execução](../automation/testing/VM.md#cenário-uefi-boot). A suite completa e os
gates desta etapa: 1460 testes nativos em 139,701 s sem skips e os mesmos
1460 no Fedora 44 em 98,553 s, com 29 skips. O contentor reconstruiu HOME portable,
idempotência/rollback e 34 payloads sem os aplicar. A árvore exportada para Fedora
foi 88cd6af690fb511d62b0c595d906b5e9582ad039; as diferenças face à árvore da VM
eram documentação. Passaram scanners completos e gate do índice. A revisão
de quatro ferramentas abaixo é posterior e tem os seus controlos offline próprios.

## Estado local de quatro ferramentas — 23-10-2026

Go, Matplotlib, Jadx e Lazydocker ganham decisões administrativas de preservação
em applications.json e consulta por development-local-state. O controlo offline
com HOME inacessível e subprocessos proibidos fechou exatamente quatro revisões,
preservando fontes, classificações, recursos declarativos e filas de pacotes,
serviços e executáveis. paths expõe só convenções sem deployment/presença efetiva;
a seleção de plano HOME recusa a vista sem targets. Passaram os 27 testes existentes
de application-state; a revisão não executou aplicações ou leu configurações locais.

São 2457 recursos/2155 relações, 76 políticas e 196 revisões restantes: 38
configurações, 66 pacotes, 40 unidades e 52 nomes de executáveis. As 245 referências
e 242 fontes não mudam. A preservação não instala ferramentas ou adota módulos,
ambientes Python, arquivos analisados ou workloads. [Contrato e fontes](../domains/development/GLOBAL-TOOL-STATE.md#go-matplotlib-jadx-e-lazydocker--23-10-2026).

## Leitura protegida firewalld — 23-10-2026

Após autenticação local autorizada, a auditoria de nove caminhos fixos confirmou
os hashes/tamanhos, modo 0644 e ownership root:root dos dois XML declarados.
direct.xml e os cinco overrides /etc selecionados estavam ausentes. Contaram-se
zero entradas imediatas em services/ipsets, uma em policies e cinco em zones;
os nomes/conteúdos adicionais não foram recolhidos. firewalld.conf não é regular
e a leitura não o seguiu: destino e conteúdo continuam desconhecidos.

O script de leitura foi fixado por SHA-256 antes de sudo; verificou pais root
sem escrita de grupo/outros, tipos, tamanho limitado e estabilidade do fd/path.
Quatro fixtures isoladas anteriores tinham passado as suas guardas. O relatório
e a comparação de fontes permanecem privados em local/. Não houve reload,
alteração de firewall/rede ou exportação de regras/credenciais. A prova é só de
ficheiros/metadados selecionados e não de SELinux, ruleset, VPN ou DNS efetivos.
[Âmbito e limitações](../domains/networking/FIREWALL.md#verificação-autenticada-dos-caminhos-selecionados--23-10-2026).

## Estado observado de ambientes e contas — 23-10-2026

O utilizador confirmou a preservação local de XFCE/Thunar, COSMIC/Nemo,
Rofi/Waybar/Wofi e SwayOSD. Dez políticas em applications.json relacionam as
convenções públicas e os limites, sem adotar instalação/configuração. O controlo
offline, com HOME inacessível e subprocessos proibidos, fechou só essas dez
revisões; preservou classes, fontes, gestores e todos os recursos declarativos.
Passaram os 27 testes existentes de application-state e 22 de catálogo.

A revisão seguinte acrescenta quatro políticas GNOME: dconf, GOA, Evolution e
o marcador inicial. Outra comparação offline confirmou exatamente essas quatro
revisões fechadas, sem novos pacotes/targets ou alteração de outros âmbitos.
Só dconf muda de classificação para SENSITIVE: user-db gravável e bases de
sistema compiladas são responsabilidades distintas, e a base partilhada pode
conter valores privados. A captura continua datada de 20-10; só a classificação
foi corrigida em 23-10. O teste de captura agora exige metadados privados para
pulse e dconf sem conteúdos adicionais; passaram os 13 testes de capture-origins
e Ruff do Python alterado. Não foram exportadas bases, contas, keyrings ou dados.

São agora 2456 recursos/2151 relações, 72 políticas e 200 revisões: 42
configurações, 66 pacotes, 40 unidades e 52 nomes de executáveis. Mantêm-se
245 referências/242 fontes. A prova de initramfs e a suite completa abaixo
referem-se à árvore 772e00b, anterior a estas políticas/documentação; não lhes
atribuir validação remota ou adoção nativa. Os controlos offline e testes
direcionados desta etapa têm relatórios privados separados em local/.

## Reconstrução e recuperação de initramfs — 23-10-2026

A árvore preparada 772e00b67bc273a19bcce200feaf08a2e99cd942 passou 1448 testes
nativos em 128,601 s, sem skips, e os mesmos 1448 no Fedora 44 em 96,810 s,
com 29 skips do ambiente. Passaram os scanners completos, gate do índice,
Ruff dos quatro Python alterados e onze testes específicos de segurança,
seleção, identidade, preimages, conflitos e previews do cenário initramfs.

O ensaio VM cd6caad503334a5a9b83924bd4a97387 passou quatro boots/três reboots
com SELinux Enforcing. Dracut reconstruiu somente a imagem convencional do kernel
atual; lsinitrd confirmou os bytes do hook sintético antes da publicação. O segundo
arranque confirmou o marcador efetivo, rollback/idempotência e preservação de
uma edição posterior de metadados. Outra publicação foi interrompida antes do
checkpoint; o terceiro arranque consumiu-a e recover repôs o inode original,
incluindo atributos. O quarto confirmou o arranque com o original, sem marcador,
BLS/defaults/inputs intactos. A base qcow2 permaneceu idêntica e as credenciais
temporárias do ensaio bem-sucedido foram removidas. Não houve boot/drivers/rede
ou autenticação alterados na estação.

As três tentativas anteriores ficam privadas e não são resultados aprovados.
A primeira recusou publicar: o alias usr/lib do hook é materializado sob var/lib
no arquivo e lsinitrd devolve zero mesmo sem bytes do membro pedido. A segunda
também parou antes de publicar porque o contexto SELinux completo diferia; a
referência passou a ser a preimage exata, sem relaxar a igualdade. A terceira
arrancou o candidato, mas recusou a comparação depois do reboot: mudou só st_dev,
51 para 50, com inode/hash/atributos iguais. O cenário reutiliza agora a identidade
filesystem/inode do gestor HOME; testes preservam a recusa de um inode independente
com bytes idênticos. O percurso final completo foi repetido num overlay novo.

O cenário não instala um bootloader, cobre UKIs/Secure Boot, LUKS, hardware físico,
outros kernels ou recuperação por media/corte de energia. Não acrescenta um gestor
de produção, fontes desejadas, formatos de journal ou locks. As 214 revisões de
responsabilidade permanecem separadas. [Contrato](../domains/system/BOOT.md#reconstrução-de-initramfs-em-isolamento),
[execução](../automation/testing/VM.md#cenário-initramfs).

## Referência versionada do benchmark HOME — 22-10-2026

O utilizador aprovou a calibração explícita do novo protocolo em
[ADR 0024](adr/0024-versioned-restoration-benchmark.md). A referência fixa é
232a9e7e7a807227a6104e7952f0a8a22fd15ba9; os tetos absolutos e a regra 2×/100 ms
mantêm-se. O relatório schema=2 distingue base principal, alternativa e comparação
que governa a recusa. A identificação do journal é um controlo de formato; os
testes e VMs anteriores continuam a sustentar as garantias de recuperação.

Cinco amostras nativas Python 3.14.8 deram restore 3,1603 s / 25,3 MiB, referência
aprovada 3,0574 s e base antiga 0,1321 s: passou os limites, mostrando a diferença
de 23,91× para o legado e 1,034× para o novo contrato. Diff 0,0680 s / 34,4 MiB,
comparado com a base principal 0,0648 s, também passou. Não se atribui a diferença
legada apenas ao protocolo, porque as fontes/manifestos também evoluíram.

Outro ensaio de três amostras, com 232a9e7 como base principal e a referência
legada deliberadamente fornecida como alternativa, passou em 3,1335 s: selecionou
a principal e não exportou/mediu a alternativa. Os testes exercitam também a
recusa de uma regressão nessa situação; não basta verificar o caso que passa.
Não houve alterações ao motor HOME, fontes desejadas ou configuração nativa.
Passaram os 19 testes direcionados e Ruff dos dois Python alterados. O controlo
negativo integral sem referência alternativa terminou com código 1 e exigiu
explicitamente uma referência compatível; não omitiu a falha por cumprir o teto.
Cinco amostras adicionais em Python 3.12.13 nativo passaram: restore 3,0498 s /
25,4 MiB, razão 1,0001× para a referência aprovada e 21,83× para o legado; diff
0,0578 s / 34,4 MiB. Os tempos nativos diferem do ensaio Bubblewrap/tmpfs acima;
não se generaliza uma medição entre ambientes ou runners.

A árvore preparada b1fa8609daed2b640e026a6a22e0272b56b85c9a passou 1431 testes
nativos sem skips, scanners e gate do índice. O Fedora 44 isolado passou os
mesmos 1431 testes com 29 skips e construiu os 34 payloads sem os instalar no
anfitrião. Passaram Ruff dos Python alterados e 862 alvos locais de links Markdown
(sem validar âncoras ou URLs externos). O benchmark absoluto do gate passou em
3,0244 s / 25,7 MiB e diff 0,0675 s / 34,5 MiB. As únicas alterações posteriores
a estes ensaios são documentação dos resultados. Os dez checks remotos de push/PR
passaram para o commit assinado 9d9808c: Python 3.12/3.14, scanners, auditorias e
[benchmark comparativo](https://github.com/PedroMglo/sysworkspace/actions/runs/39852862403).
Na CI, restore 2,5383 s / 26,2 MiB, razão 1,012× para a referência aprovada e
9,62× para o legado; diff 0,0514 s / 35,9 MiB. O relatório conserva ambas as bases.
Não houve mudança de fontes/gestores desejados, políticas nativas ou workloads.
As 217 revisões de responsabilidade continuam abertas; esta calibração não as fecha.

## Diretórios XDG e ordem de inicialização — 22-10-2026

A [revisão do domínio storage](../domains/storage/USER-DIRECTORIES.md) acrescenta
o componente user-directories com o pacote/target já declarados e uma política
de preservação para user-dirs.locale. Não captura o marcador nem introduz novo
deployment. O controlo offline, com HOME inacessível e subprocessos proibidos,
confirmou que só essa revisão fecha: 216 pendências, 2453 recursos/2130 relações
e as mesmas 245 referências/242 fontes. Todos os recursos declarativos, gestores
e revisões de pacotes/unidades/executáveis permanecem iguais.

Bubblewrap sem rede/HOME real provou com xdg-user-dirs 0.18-11.fc43 que aplicar
o mapa antes de criar as pastas permite ao utilitário repor Downloads para HOME.
O rollback real recusou eliminar essa edição posterior. Inicializar primeiro a
conta sintética com os defaults revistos e LC_ALL=C criou oito pastas. O gestor
HOME de 9d9808c aplicou só o mapa, foi idempotente, preservou os bytes em dois
updates nativos e recuperou o mapa nativo original por rollback, mantendo as
pastas vazias. O marcador de locale foi criado pelo utilitário. Não houve acesso
ao HOME/sessão/dados reais; não se prova outra versão, idioma ou migração de dados.

Passaram 64 testes existentes de application-state, source-layout, restore e CLI,
check.py, gate do índice/scanners e 875 alvos de links locais (sem âncoras ou URLs
externos). Inspect/paths/dependencies localizam o componente; o preview JSON
seleciona somente .config/user-dirs.dirs e continua sem executar gestores. Esta
etapa local é posterior à CI verde de 9d9808c; não atribuir essa CI às alterações
ainda sem commit. A suspensão atual de commits é respeitada.

## Áudio e proteção de cookies privados — 22-10-2026

A revisão [audio-session](../domains/desktop/AUDIO.md) acrescenta duas políticas
de preservação, sem alvos HOME ou novos requisitos. O controlo offline, com
HOME inacessível e subprocessos proibidos, confirmou exatamente duas revisões
fechadas: pulse e pavucontrol.ini. São agora 214 pendências, 2454 recursos/2137
relações, 58 políticas e as mesmas 245 referências/242 fontes. Recursos
declarativos, gestores e filas de pacotes/unidades/executáveis mantêm-se iguais.
Paths distingue os dois locais convencionais de deployment; audio-session não
seleciona um plano HOME. As três unidades user têm metadados carregados e
proveniência vendor associada, sem prova de execução, bytes ou áudio funcional.

Um controlo negativo anterior mostrou que um cookie binário sintético de 256
bytes passava a política de conteúdo por não ter assinatura textual. A correção
recusa caminhos convencionais no Git e targets HOME/system, incluindo fontes
renomeadas. O gestor HOME recusa plan/apply/capture antes de abrir os targets;
os testes vigiam Path.open e os.open e confirmam bytes privados/fontes intactos.
Uma preferência segura não pode reclassificar o restante namespace privado.
Passaram 59 testes direcionados (seis novos) e Ruff dos sete Python alterados.
Não houve leitura de cookies ou valores de ambiente privados, testes de microfone,
mudanças de áudio, journals, locks ou backups. A baseline observada continua
datada de 20-10: só a classificação PulseAudio foi corrigida em 22-10.

A adenda documental da PR foi preservada em POST-DELIVERY-OPTIMIZATION, com o
contrato DELIVERY conciliado com as alterações locais. A revisão final P2 é
obrigatória depois de P1; funcionalidades P3 ficam opcionais. Os checks remotos
consultados em 3e62db3 passaram, mas não validam esta etapa local ainda sem commit.
Os dois commits da integração GitHub estão unsigned e exigem tratamento no fluxo
de entrega. A suspensão de novos commits permanece ativa.

A árvore preparada b39b179e05c1a4e792ec219acd1537c02bc66ff0 passou 1437 testes
nativos em 130,483 s, sem skips, e os mesmos 1437 no Fedora 44 em 97,959 s,
com 29 skips explicitados pelo ambiente. O contentor verificou aplicação HOME,
idempotência/rollback e construiu 34 payloads sem os instalar no anfitrião.
Gate do índice, scanners completos e 892 alvos de links locais passaram;
âncoras/URLs externas não estão incluídas nessa verificação de links.

O benchmark de três amostras contra o commit assinado 9d9808c, com o mesmo
contrato, passou: restore 1,7383 s / 28,1 MiB, razão 1,011×; diff 0,0654 s /
34,4 MiB, razão 1,014×. Mantêm-se tetos absolutos e a regra relativa; não se
alterou a referência aprovada ou o protocolo. São métricas do gestor em fixture,
sem conclusão sobre desempenho do Fedora real. Só documentação de evidência e
segurança mudou depois da árvore ensaiada.

O drift nativo selecionado de audio-session confirmou somente os cinco pacotes
declarados: cinco ok, zero drift/unknown. Não consultou preferências PulseAudio,
pavucontrol, devices ou estado de clientes; presença não prova funcionalidade.
A nova tentativa sudo -n para os fingerprints firewalld confirmou autenticação
indisponível, sem abrir diálogo, executar o diagnóstico protegido ou alterar políticas.

A revisão posterior da [fronteira do bootstrap RPM](../domains/packages/REPOSITORIES.md#providers-rpm-e-fronteira-do-bootstrap--22-10-2026)
consultou somente associações RPM dos 17 destinos públicos derivados do catálogo.
Nove associações foram estabelecidas; os restantes oito não têm provider confirmado
por essa consulta. Os requisitos não incluem release RPMs e a manutenção vendor
conserva DNF/RPM; create-or-verify não substitui diferenças. Não se inferiram
ausência, origem histórica, bytes, confiança ou novos requisitos. Esta revisão
de leitura/documentação não muda fontes, código, contagens ou a suite já ensaiada.

## Atualização nativa dos checks de rede — 22-10-2026

As consultas existentes drift --component firewall/routing/dns/cockpit, com o
grupo system network, foram executadas individualmente sem sudo ou alterações.
Os sete checks passaram: quatro das duas zonas permanent/runtime, regras próprias
de routing, LLMNR global carregado e configuração do socket Cockpit. No total dos
quatro relatórios há 15 recursos ok, zero drift, dois unknown e três excluídos.
Os dois unknown são os XML /etc/firewalld/zones/* declarados, inacessíveis à conta;
não se infere igualdade de bytes a partir da API. Os excluídos têm âmbito externo
ou enablement não declarado; não são ausências ou falhas do serviço.

Audit --probe routing_decisions também obteve os quatro resultados de metadados
suportados, sem pacotes de rede ou consultas DNS. São observações sequenciais e
DYNAMIC, sem adoção das rotas/interfaces. Estes checks não provam todo o ruleset,
definições dos serviços, conectividade, VPN/kill switch, seleção de DNS ou fugas.

Foi preparado um diagnóstico fixo de fingerprints/metadados para os caminhos
firewalld conhecidos, sem exportar conteúdos ou nomes desconhecidos. Quatro
fixtures Bubblewrap verificaram hashes regulares limitados, recusa de symlinks
no alvo/ancestrais e ancestrais graváveis, além da distinção de ausências reais.
A autenticação local sudo expirou antes de obter um relatório nativo: a leitura
protegida permanece pendente, sem publicar um resultado parcial ou inferir que
os ficheiros não existem. Os relatórios privados ficam em local/, modo 0600.

## Identidade da reposição HOME e journals compactos — 22-10-2026

Um controlo negativo em diretórios temporários reproduziu a remoção indevida de
um inode independente com bytes/atributos idênticos, criado depois de um unlink
interrompido. O teste mantém o inode antigo aberto para impedir reutilização
acidental do número pelo filesystem. Nenhuma configuração real foi usada.

A correção acrescenta restore_source validado ao progresso de reposição e revê
a fonte antes do unlink/publicação. Passaram 76 testes direcionados: processo/
recuperação, metadados, restauro/segurança e guardas das duas VMs. Incluem seis
regressões novas para identidade independente, dry-run/force, edição de bytes ou
atributos durante staging, fallback legado, ausência registada e marker inválido.
Os caminhos/locks/backups e checkpoints anteriores mantêm-se.

Um experimento anterior isolou a serialização em Python 3.12.13, sem rede/HOME
privado/SELinux e com tmpfs: cinco amostras deram 4,1972 s com JSON indentado e
1,1803 s com JSON compacto; a base main deu 0,1367 s. Só a serialização mudou
nesse experimento, antes das guardas adicionais. Não são medições da estação ou
prova de cumprimento do limite relativo. O código usa agora JSON compacto, com
o mesmo schema/chaves, frequência de checkpoints, fsync e limites.

A VM home-recovery inclui agora um link independente idêntico após o segundo
corte, recusa de recover/dry-run/force e preservação manual sem editar o journal.
A fonte 33f7eafd749268488b3189997b13c5000602fb2e passou 1412 testes nativos
sem skips e 1412 Fedora 44 isolados com 29 skips. Passaram gate/scanners, índice
e Ruff dos cinco Python alterados. O contentor construiu os 34 payloads sem os
instalar no anfitrião. Benchmark absoluto desta execução: restore 3,3553 s /
25,2 MiB; diff 0,0667 s / 33,9 MiB. Não se atribui a variação de tempo a uma
causa que esta execução com VMs concorrentes não isolou.

A VM home-recovery e20d0eecf75347ad81a226578bdfcefe passou os três arranques e
dois cortes abruptos em Btrfs. O novo link idêntico foi recusado por recover,
dry-run e force; a CLI recusou a operação. Após preservação manual do link num
nome separado, sem editar o journal, a transação terminou com ambos os recursos
independentes intactos. A VM home-metadata e4b19a5071f94c15853e1182952981a2 também
passou os três arranques/dois cortes em enforcing, reposição de SELinux/ACL/user.*
e links. Ambas preservaram a imagem base, terminaram o seu QEMU e removeram as
credenciais temporárias. Nenhuma configuração nativa foi alterada.

A serialização compacta não resolve por si o orçamento relativo legado. A CI da
correção anterior de runtime já passou testes/auditorias/scanners e alcançou o
benchmark, que falhou a comparação: restore 3,9246 s. A referência antiga não
tinha o protocolo durável/metadados/identidade; a decisão sobre esse contrato e
a otimização adicional continuam explícitas, sem alterar os limites nesta etapa.

## Runtime da CI e lock de segurança — 22-10-2026

A primeira execução da PR 18 passou os testes em Python 3.12/3.14 e os scanners,
mas o benchmark falhou antes de produzir métricas: o job não instalava TOML Kit.
Um venv de projeto vazio reproduziu a recusa explícita; após instalar somente
requirements/runtime.txt com hashes, o mesmo restauro/idempotência/rollback passou
em 3,1133 s / 25,2 MiB. O workflow passa a usar esse intérprete próprio. Não se
alteram cenários, baseline, fsync, limites ou garantias de recuperação. A regressão
comparativa registada abaixo continua pendente; este resultado não a encerra.

A auditoria remota encontrou CVE-2026-113722 em virtualenv 21.14.8. O lock foi
regenerado por uv com atualização dirigida para 21.14.11, mantendo todos os outros
pacotes e versões, e security.in conserva um mínimo explícito. A instalação no
ambiente de segurança do projeto usou hashes. Passaram as auditorias dos locks
security e Ansible sem vulnerabilidades conhecidas, os 31 testes de segurança,
check.py e o gate de scanners/workflows. Não houve instalação global ou alteração
da configuração nativa. Os testes/VMs anteriores conservam o seu âmbito.

## Kitty opcional e três políticas de preservação — 22-10-2026

A revisão de Kitty alterou só um comentário: as diretivas são idênticas, o pacote
não é requisito e não foi encontrado por RPM ou nos locais globais suportados.
Não se prova outro ambiente ou instalação fora desses locais. Não houve instalação,
ativação ou validação nativa do parser; o fallback dispensa o input manual de tema.

Passaram os 42 testes existentes de source-layout, application-state e restore,
check.py e diff-check. A comparação offline confirma que retirar apenas as três
políticas Terminal/GitHub/projetos.toml reabre exatamente essas três revisões;
todos os recursos declarativos, fontes, classificações e gestores dos subconjuntos
continuam iguais. github-cli seleciona só o input de ambiente existente e
project-launcher só o helper/exemplo; inspect gh conserva o pacote. A consulta não
lê conteúdos privados ou executa projetos. São 2452 recursos/2127 relações,
245 referências/242 fontes, 55 políticas e 217 revisões pendentes.

A fonte 4af855094101b476f58ea074bacb395d7a8e398f passou novamente 1406 testes
nativos sem skips e 1406 Fedora 44 isolados com 29 skips, gates/scanners e
849 links Markdown locais. Benchmark absoluto: restore 2,4611 s / 25,1 MiB;
diff 0,0637 s / 34,0 MiB. O contentor reconstruiu os 34 payloads sem instalação
no anfitrião. Os únicos ajustes posteriores são documentação de resultados.

A comparação adicional de cinco amostras com main 1941eed1aecc107a727a79e581124e6b0f73f6b9
**falhou o limite relativo de restauro**: 1,6832 s contra 0,1185 s, embora ambos
cumpram o teto absoluto. O perfil local identifica serialização repetida do
journal, validação de caminhos e abertura repetida de política SELinux entre os
custos; a recuperação durável acrescenta garantias que a base não tinha. A
publicação é trabalho em curso: não declarar o orçamento comparativo aprovado
nem enfraquecer fsync, checks ou recuperação para o fazer passar. Otimização e
revalidação comparativa continuam pendentes antes da revisão para merge.

O pedido posterior autoriza commits assinados e publicação da branch, sem merge.
A revisão não modifica a configuração ativa do anfitrião. Os ensaios de firewall
e autenticação abaixo conservam o seu âmbito; não foram alterados por metadados
de preservação ou pelo comentário Kitty. O objetivo integral permanece aberto.

## Firewall real na VM e bundles partilhados — 22-10-2026

A fonte 09c51e02f0c5a001933c8df7afb53b8abddf4c95 passou 1406 testes nativos
sem skips e 1406 Fedora 44 isolados com 29 skips, gate/scanners, índice e Ruff
dos 177 Python alterados. Benchmark: restore 2,7189 s / 25,1 MiB; diff 0,0653 s /
33,9 MiB. O contentor construiu os mesmos 34 payloads sem instalação no sistema.
Catálogo/fontes/revisões conservam-se: 2450 recursos/2120 relações, 245 referências/
242 fontes e 220 revisões. Os RPMs da fixture não são requisitos globais novos.

O cenário firewall-zones passou na VM 4263c099d26644cca342375a9a1617d7:
três arranques/dois reboots, imagem base intacta e SELinux enforcing. Os seis RPMs
Fedora 44 da release passaram tamanho/hash, assinatura e identidade antes do DNF
offline; nenhum pacote preexistente foi atualizado. Só os dois XML declarados e
o reload entraram no payload. Passaram parser nativo, labels, checks permanent/
runtime, nftables compilado e idempotência. Os veth/netns foram removidos.

Com listeners/clientes reais no guest, TCP/UDP 8767 ficaram bloqueados em IPv4 e
IPv6; SSH/Syncthing TCP foram aceites na LAN IPv4, com recusa fora desse âmbito e
a exceção SSH da zona tailscale. Controlos positivos antes/depois na zona public
confirmaram os mesmos listeners/caminhos. tailscale0 era veth sintético, sem VPN.
Os ports/assignments runtime de teste foram descartados no fim.

Após reboot, rollback repôs ficheiros/defaults carregados. A transação seguinte
foi interrompida após o primeiro XML, antes do segundo/reload. O novo arranque
consumiu o ficheiro parcial, nova aplicação ficou bloqueada e recover repôs
disco/runtime com reapplied_after_boot no reload pendente. O firewalld de teste
foi parado/desabilitado; o conjunto nftables inicial vazio e a baseline RPM foram
recuperados, removendo só os seis pacotes acrescentados e respetivos artefactos.

O fluxo de bundles foi extraído para vm_guest_packages.py; authentication conserva
interfaces, checkpoint/schema e caminhos antigos. A regressão real authentication
831c24b713d04ce89519e5e932c21c43 passou os três arranques, PAM sintético positivo/
negativo, seleção authselect, rollback/recover e reposição da baseline de pacotes.
Sete testes novos verificam guardas, seleção exclusiva, LAN derivada, preview/CLI,
manifesto fixo, verificação antes de escrita e recuperação parcial; onze testes
anteriores do bundle PAM continuam a passar.

Esta prova usa firewalld 2.4.0 no guest, não o 2.4.4 da estação. Não prova tráfego
VPN/kill switch, DNS/fugas, forwarding, Syncthing UDP, regras externas, toda a
política nativa ou falha física durante DNF. Nenhuma rede/configuração, conta,
token ou workload do anfitrião foi alterado. Commits/publicação continuam suspensos.
[Procedimento e recuperação](../domains/networking/FIREWALL.md#ensaio-descartável-das-duas-zonas).

## Ambiente persistente e restantes namespaces da sessão — 22-10-2026

A fonte ef91d8b7f0c6f150d23eb8b7d2a9d5fc5d24fe34 passou 1399 testes nativos
sem skips e 1399 Fedora 44 isolados com 29 skips. Passaram gate/scanners, índice
e Ruff dos 172 Python alterados. O contentor provou HOME/launcher/idempotência/
rollback e construiu 34 payloads sem instalar no sistema. Benchmark: restore
2,6727 s / 24,7 MiB; diff 0,0647 s / 33,6 MiB. As medições não isolam causas
da diferença face a execuções anteriores.

Dois testes novos confirmam exatamente cinco revisões administrativas e os mesmos
recursos desejados, fontes, classificações e gestores dos subconjuntos. Environment.d
seleciona só o input existente; diagnóstico conserva os seus dois targets; o
agrupamento Hyprland/Quickshell/Matugen não seleciona deployment ou pacotes. As
consultas não leem HOME privado nem executam geradores/aplicações. Os três outros
conjuntos de revisões mantêm-se: 66 pacotes, 40 unidades e 52 nomes de executáveis.
São agora 2450 recursos/2120 relações, 245 referências/242 fontes, 52 políticas
locais e 220 revisões, das quais 62 de configuração.

O ensaio separado com generator systemd real em Bubblewrap usou HOME temporário,
ambiente limpo, raízes globais/vendor mascaradas e rede isolada. Passaram instalação
do input 50-, os dois caminhos renderizados, precedência de override sintético 90-,
idempotência e rollback preservando o ficheiro não selecionado. Não houve contacto
com o gestor user, herança de processos ou consumers reais; é prova de candidato.
[Contrato e recuperação](../domains/system/README.md#inputs-de-ambiente-e-diagnóstico-da-conta).

Os metadados RPM de firewalld.conf mostraram config/noreplace/ghost, digest ausente
e flags incompletos. Não se executou uma comparação incapaz de provar conteúdo
nem se declarou conforme o ficheiro protegido. O código upstream pode escrevê-lo;
isso não identifica o writer histórico. [Limites](../domains/networking/FIREWALL.md#associação-rpm-e-conteúdo-gerado).
Sem alteração de configuração nativa, reconciliação Coucou/Mochi ou commit/publicação.
O contrato integral permanece aberto.

## Namespaces partilhados e verificação RPM libvirt — 22-10-2026

A fonte 119a25a68e69c90887c88850afd8150bf6fe8e15 passou 1397 testes nativos
sem skips e 1397 Fedora 44 isolados com 29 skips. Passaram gate/scanners, índice
e Ruff dos 172 Python alterados. O contentor provou HOME/launcher/idempotência/
rollback e construiu 34 payloads, sem os instalar no sistema. Benchmark separado:
restore 2,6971 s / 24,9 MiB; diff 0,0650 s / 34,0 MiB. São medições nesta execução,
sem atribuir a variação face às anteriores a uma causa não isolada.

Três testes novos verificam quatro revisões administrativas, mantendo todos os
recursos desejados, fontes, classificações, gestores e quarenta revisões de unidades;
GTK conserva dois seeds e um import, a CLI conserva dois targets capture=false e
o template de registo, e os agrupamentos de preservação não selecionam deployment.
Campos de aplicação desconhecidos são recusados sem ecoar valores privados.
Um teste anterior assumia que o namespace systemd permanecia sem política; foi
atualizado para verificar a nova decisão partilhada, mantendo os vários domínios
dos subconjuntos e Codex privado unknown. A primeira suite falhada foi conservada
separadamente; ambas as suites completas passaram após a correção.

O catálogo tem 2448 recursos/2114 relações, 245 referências/242 fontes,
47 políticas locais e 225 revisões pendentes: 67 configurações, 66 pacotes,
40 unidades e 52 nomes de executáveis. As decisões não inspecionam o restante
conteúdo ou provam a configuração efetiva. [Contrato e compatibilidade](adr/0013-application-local-state.md#namespaces-partilhados-e-registo-da-plataforma--22-10-2026).

A comparação autenticada com RPM 6.0.2 passou nos nove inputs libvirt selecionados:
todos reportaram ........., flags completas e cabeçalhos estáveis antes/depois.
O comando nativo usou --noscripts/--noplugins/--nodeps, configuração pública fixa
e ambiente limpo; não executou código do repositório como root. Não houve conteúdos
ou digests publicados, API/socket, guests, alterações de serviços/pacotes ou adoção.
É comparação com a base RPM instalada; assinatura, origem histórica, SELinux,
política carregada e reconstrução completa continuam separados.
[Procedimento e recuperação](../domains/containers/HOST.md#comparação-rpm-posterior-dos-nove-inputs).
Não houve commit ou publicação; o objetivo integral permanece aberto.

## Fonte e parâmetro S0ix NVIDIA — 22-10-2026

A fonte 4c94e2721791615d941b636133a5f523307d53cf passou 1394 testes nativos
sem skips e 1394 Fedora 44 isolados com 29 skips. Passaram gate/scanners, índice
e Ruff dos 172 Python alterados. Benchmark: restore 1,2225 s / 25,2 MiB; diff
0,0257 s / 33,9 MiB. Catálogo: 2445 recursos/2105 relações, os mesmos
245 mapeamentos/242 fontes e 229 revisões.

Dez testes novos verificam valor/evidência derivados, ausência de declaração,
sintaxe/duplicações/conflitos de fontes sem resolver configuração externa,
resposta parcial/privada/não ASCII, limites, symlinks/FIFO/falta de acesso/módulo
descarregado, contrato antes de IO, dispatch, grupos e classificação runtime.
O leitor não executa comandos, carrega módulos ou consulta o dispositivo.

O ensaio nativo do check devolveu um ok; fonte+check, dois ok, com código zero
e sem drift/unknown. Driver instalado/carregado 615.78.08, parâmetro 1 e
mem_sleep=[s2idle] foram observados por interfaces existentes. O diagnóstico GPU
sem cache encontrou a NVIDIA suspensa/control=auto e active_ms estável entre as
duas leituras que delimitaram o primeiro ensaio. Não se executou NVML/nvidia-smi,
modprobe, rescan, suspend/resume, cliente de energia ou mudança de boot/driver.
Não é prova de capacidade S0ix, consumo, VRAM, initramfs, causalidade ou reboot.
O rollback de ficheiros conserva o seu âmbito e não desfaz um parâmetro já
carregado. [Fonte, consulta, recuperação e limites](../domains/hardware/README.md#flag-s0ix-nvidia-fonte-e-parâmetro-carregado).

## Sonda nativa de opções globais firewalld — 22-10-2026

A fonte 3805419da5f8a3b676a4ebc829b4244683a50e8a passou 1384 testes nativos
sem skips e 1384 Fedora 44 isolados com 29 skips. Passaram gate/scanners, índice
e Ruff dos 170 Python alterados. Benchmark: restore 1,2187 s / 25,0 MiB e diff
0,0258 s / 34,0 MiB. O catálogo conserva 2444 recursos/2104 relações,
245 mapeamentos/242 fontes e 229 revisões, sem novos requisitos ou writers.

Oito testes novos verificam dez chamadas fixas GetNameOwner/Properties.Get sem
auto-start/interação, owner único consistente, limites JSON/nome/enum, indisponibilidade
antes das propriedades, falha parcial sem erros brutos, invalidação por restart/
revalidação falhada, classificação DYNAMIC/completude, seleção CLI e integração
no domínio existente sem transformar valores observados em recursos desejados.

audit --probe firewalld_configuration --json passou nativamente: oito campos
observados, owner estável e complete_in_supported_scope=true. A versão de texto
do framework continua a distinguir available/PARTIAL/UNAVAILABLE. Os valores
filtrados e a data pertencem à observação; não se leu /etc/firewalld, pediu sudo,
ativou daemon, recolheu getSettings ou alterou qualquer configuração. Nenhuma
classificação foi promovida a MANAGED e não há polling ou reconciliação.
Completude limitada às oito propriedades não prova persistência, backend ativo,
ruleset, tráfego, VPN, DNS ou IPv6. [Consulta e limites](../domains/networking/FIREWALL.md#oito-opções-globais-pela-cli).

## Inputs globais externos do firewalld — 22-10-2026

A fonte a9825df39b2b98261088cb1a4e5ce01e7981fb1f passou 1376 testes nativos
sem skips e 1376 no Fedora 44 isolado com 29 skips, gate/scanners, índice e Ruff
dos Python alterados. Benchmark: restore 1,2217 s / 25,0 MiB; diff 0,0267 s /
33,9 MiB. O teste adicional confirma que nove localizações externas aparecem
em paths firewall sem IO nativo, fonte desejada, transferência de gestor ou
expansão para apply/capture HOME. Os dois XML/payloads geridos conservam o âmbito.

O catálogo passa a 2444 recursos/2104 relações, com os mesmos 245 mapeamentos/
242 fontes e 229 revisões. Os cinco serviços referenciados pelos XML foram
derivados das fontes; as definições vendor coincidem com os digests RPM locais,
mas configuração global/overrides protegidos continuam unknown. Não houve captura
de conteúdos, escrita, reload ou autenticação adicional. Uma consulta D-Bus
posterior confirmou path/filename vendor e builtin/default=true nos cinco objetos
permanentes, com owner único estável, sem auto-start/interação ou getSettings.
Isso não compara os bytes em memória ou prova runtime/kernel/tráfego; os inputs
protegidos continuam sem leitura. [Fontes e limites](../domains/networking/FIREWALL.md#inputs-globais-fora-das-zonas-geridas).

## Preflight firewalld oficial e perfis instalados — 22-10-2026

A fonte 6969817998e0b84db960c2e9b7f235cf2726b8f1 passou 1375 testes nativos
sem skips e 1375 testes Fedora 44 isolados com 29 skips. Passaram o gate completo,
scanners, validador do índice e Ruff dos 169 ficheiros Python alterados. Benchmark:
restore 1,3410 s / 24,9 MiB; diff 0,0263 s / 34,0 MiB. O teste nativo novo do
parser real passou no anfitrião Fedora 44; o contentor mínimo não tem esse
parser/sandbox e assinala mais um skip, sem o contar como prova real.

Nove testes novos verificam o lote privado/read-only, isolamento, rejeição antes
de qualquer destino/backup, ferramenta ausente/timeout, XML/DTD/entidades/nomes e
limites, reutilização no plano, preview sem preflight, requisitos declarados e
backup/rollback/recover temporários. O cliente oficial aceitou as duas fontes e
recusou serviço inexistente, porta inválida e interface partilhada entre zonas.
O plano central nativo network terminou com código zero e as duas zonas validadas;
ROOT? dos destinos protegidos continua independente dessa validação de candidatos.
Não houve escrita /etc, instalação RPM, reload ou operação de firewall/VPN.
[Contrato e limites](../domains/networking/FIREWALL.md).

Bubblewrap passa a requisito explícito do grupo gestao; a observação RPM dirigida
regista 0:0.12.0-1.fc44.x86_64 com data própria. Não se renovou a baseline inteira
ou se inferiu disponibilidade futura. O catálogo passa a 2443 recursos/2103
relações, com os mesmos 245 mapeamentos/242 fontes e 229 revisões pendentes.
O guia do componente firewall é agora localizado também por inspect/paths.

A revisão de leitura dos dois targets perfil/perfil-sessao instalados anteriormente
encontrou plano zero. A unidade está loaded/active/exited/enabled, sem job,
NeedDaemonReload=no, TimeoutStartUSec=90 s, Requisite=graphical-session.target
e sem a referência After incorreta ao daemon system num gestor user.
Metadados de execução e o perfil ACPI performance mantiveram-se durante a consulta.
Não se executou reload, helper, cliente de energia ou IPC DMS; o momento/autor da
recarga anterior é desconhecido. Isto atualiza a pendência observada, sem provar
todos os settings carregados ou os efeitos reais do perfil.
[Fontes, observação e recuperação](../domains/hardware/PROFILES.md#revisão-posterior-da-unidade-carregada).

## Responsabilidades, seletores CLI e restauro selecionado — 22-10-2026

A fonte e0647646ec2a0f553507bb04ef6bbc4ceceeb787 passou 1366 testes nativos
sem skips, 1366 testes Fedora 44 isolados com 28 skips, o gate completo/scanners,
o validador do índice e Ruff nos 168 ficheiros Python alterados. Benchmark:
restore 1,3160 s / 25,1 MiB e diff 0,0261 s / 33,7 MiB. A fonte intermédia
47ed2fd461f695a262cf40adb9c226e13640eb0a passou os mesmos ambientes com 1361
testes, antes da correção de seletores. Os resultados são de árvores do índice;
HEAD e a suspensão de commits permaneceram inalterados.

O catálogo projeta pedidos diretos confirmados de ativação e guias associados
sem outro writer, requisito de enablement ou expansão de apply. Quatro testes
novos cobrem condições/derivação, exclusão de ordenação/[Install]/hipóteses/live,
limites de seleção e guias múltiplos. A leitura nativa de netmap encontrou dois
serviços static/inactive e o timer user enabled/active; os dois drop-ins comuns
systemd coincidem com os digests RPM selecionados. Drift: seis ok, um Polkit
unknown por leitura atual indisponível e três unidades excluded, sem alterações.
Não se provou configuração efetiva completa, autorização ou execução histórica.
[Contrato e observação](../domains/networking/DIAGNOSTICS.md#pedidos-de-ativação-e-observação-de-22-10-2026).

Cinco políticas pelo contrato existente preservam nvim, uwsm, xdg-desktop-portal,
cava e solaar, mantendo gestores dos subconjuntos e classificações. Dois testes
novos confirmam a redução exata dessas revisões, os mesmos recursos declarativos,
as seleções HOME estreitas e a ausência de requisitos CAVA. Não se leram esses
namespaces ou executaram aplicações/plugins/dispositivos. O catálogo tem 2442
recursos/2103 relações, 245 referências/242 fontes desejadas e 43 políticas locais;
restam 229 revisões (71 configurações, 66 pacotes, 40 unidades, 52 nomes).
[Decisão e limites](adr/0013-application-local-state.md#sessão-editor-e-periféricos--22-10-2026).

A CLI recusou em testes e previews reais seletores de outras camadas, captura
sem seleção implementada e HOME temporário com operações fora de HOME. A falha
anterior foi reproduzida só por JSON: --grupo rede não chegava a system.py e a
aplicação usaria defaults. Não se executou esse comando. --todos com um --grupo
manual agora preserva ambos no encaminhamento; defaults/manual continuam no
motor packages. Cinco testes novos cobrem rejeições antes da delegação e
combinações válidas. [Migração e contrato](adr/0023-layer-selector-contract.md).

O percurso MIME documentado passou num HOME temporário nativo: plano portable,
aplicação dos dois fragmentos, segunda aplicação sem novo backup e rollback
pelo coordenador. Os ficheiros criados foram removidos e o HOME temporário
eliminado; não se executaram scripts capturados, aplicações, pacotes ou system.
Isso não prova o desktop completo, outros filesystems ou políticas críticas.
[Percurso de restauro por seleção](RESTORE.md).

Uma autenticação local separada passou o lote de cinco diagnósticos de leitura:
oito tabelas nft, campos SSH selecionados, três nomes Polkit, sintaxe sudo válida
e 444 módulos SELinux, com os quatro módulos locais já conhecidos. Os campos
sanitizados coincidiram com a baseline; só a data de observação foi renovada.
Não se publicou conteúdo de regras, credenciais ou configuração desejada nova.
Metadados/sintaxe não provam todas as políticas efetivas ou acesso de login.

A tentativa separada de comparar os nove inputs libvirt terminou por timeout
na autenticação local, sem resultado nativo válido. A verificação posterior não
encontrou o processo/diálogo. Não é um resultado negativo de política ou prova
de defaults; os ficheiros continuam por comparar. Nenhuma configuração libvirt,
permissão, daemon ou workload foi alterado.

## Chamadas PAM sintéticas na VM — 22-10-2026

A fonte 28c103e4704a7b8ab9840f6b6e5d3761ec42c57c passou 1355 testes nativos
sem skips e 1355 testes Fedora 44 isolados com 28 skips. O gate completo,
scanners, validador do índice e Ruff dos 168 ficheiros Python alterados passaram.
Oito testes novos verificam guarda antes de NSS/IO/segredos/processos, serviços
permitidos, stdin privado, controlos positivos/negativos, timeout/resultado
inesperado, falha parcial de useradd, colisões e preservação de edições independentes.

A VM cbcbb1f82735480581ff8aa6e8f06602 passou três arranques e dois reboots com
SELinux enforcing. pamtester 0.1.2-30.fc44.x86_64, verificado por assinatura Fedora,
SHA-256 e identidade RPM, fez seis chamadas authenticate antes e depois de reboot.
Os caminhos sudo-password e password-auth aceitaram a password sintética correta
e recusaram a incorreta; os casos positivos também passaram acct_mgmt.
sudo-yubikey/system-auth recusaram sem inscrição, mesmo com a password correta.
A conta sintética foi removida em ambas as fases e os hashes das seis tabelas
ativas de contas voltaram aos valores iniciais; os ficheiros PAM gerados não mudaram.
Após recuperar authselect e os quatro inputs, só pam-u2f/pamtester foram retirados;
a lista RPM inicial foi reposta, com bibliotecas da base preservadas. A imagem
base manteve o hash, QEMU terminou e as chaves/seed temporários foram removidos.

A primeira VM 3bcf1f75e29a465b93dcdb2849ef736d falhou porque useradd recusou
CREATE_MAIL_SPOOL como -K. O fixture usa agora --system para dispensar mail;
o ensaio foi repetido num overlay novo. O processo anterior está parado e as
credenciais temporárias foram removidas após diagnóstico. Essa falha não foi
contada como prova PAM. O relatório final privado é local/pam-behavior-final-vm-report.json.

Não se usou uma identidade ou fator real, não se abriu uma sessão nem se ensaiou
um login completo, greeter, Cockpit, PIN, biometria ou recuperação offline.
A password em claro só existiu em memória/stdin; o hash sintético fica em tabelas
e backups da VM privada, sem captura para o Git. Não houve mudança PAM, contas
ou instalação de pacotes no anfitrião. O código de saída do pamtester não detalha
o erro PAM interno. A limpeza por finally não prova recuperação de power loss.

Benchmark: restore 2,6991 s / 24,9 MiB e diff 0,0651 s / 33,7 MiB, dentro dos
limites do gate. [Contrato do ensaio](../domains/security/AUTHENTICATION.md#comportamento-pam-com-identidade-sintética).

## Pré-requisitos PAM na VM — 22-10-2026

A fonte c6f7cb83e4b11cc2f1aa40f720e2c3062d015961 passou 1347 testes nativos
sem skips, 1347 testes Fedora 44 isolados com 28 skips, scanners e Ruff nos 166
ficheiros Python alterados. Onze testes novos cobrem host guard, bundle completo
antes do DNF, hash/assinatura/identidade inválidos, ausência de artefactos antes
de chaves/VM, versões incompatíveis, idempotência, checkpoint inseguro,
recuperação parcial e preservação de mudanças posteriores. O runtime comum
continua limitado aos RPMs Python noarch; authentication tem três pins próprios.

A VM authentication final b434a8a51a88494cab46c47932286d1d passou três arranques
e dois reboots com SELinux enforcing. Os RPMs do módulo e bibliotecas passaram
assinatura Fedora, identidade exata e SHA-256. Só pam-u2f precisou de instalação:
libcbor/libfido2 já pertenciam à base e foram preservados. O módulo passou digest,
loader/símbolos e contexto SELinux, inclusive após reboot. A recuperação anterior
dos quatro ficheiros e da seleção authselect continua a passar. Após recover,
o cenário retirou só pam-u2f e repôs a lista RPM inicial; a repetição foi idempotente.
A base qcow2 manteve o hash, QEMU terminou e as credenciais temporárias foram removidas.

O primeiro ensaio 818dc380884c4e6f858e29c2e8cadabc passou com a fonte 8c01d015194ed29daa09077ea1ba3ec4c3daf944;
a repetição final acrescentou verificação de identidade RPM antes do DNF. Não
houve instalação de pacotes, importação de confiança ou alteração PAM no anfitrião.
Carregar símbolos não invoca funções PAM nem prova login, inscrição, password ou
YubiKey. A transação parcial de pacotes é simulada nos testes; não foi cortada a
energia durante DNF. O preview não descarrega/verifica assinaturas nem conhece
o estado futuro do guest; mostra o âmbito e os artefactos fixados.

Benchmark do gate: restore 2,6445 s / 25,1 MiB e diff 0,0672 s / 33,7 MiB,
dentro dos limites configurados. [Contrato e recuperação](../domains/security/AUTHENTICATION.md#dependência-pam-no-cenário-descartável).

## Inputs externos libvirt — 22-10-2026

A fonte bb26f07f512ed964c2a6a96f4d8e226236555fb7 passou 1336 testes nativos
sem skips e 1336 testes Fedora 44 com 28 skips, gate/scanners e Ruff nos 164
ficheiros Python alterados. O contrato de paths passou a nove localizações
libvirt externas, mantendo a fronteira exata dos ficheiros públicos geridos e
sem acrescentar fontes desejadas. Foram verificadas 747 ligações Markdown para
ficheiros; não é uma validação de anchors ou URLs externos.

Benchmark desta execução: restore 2,4220 s / 25,0 MiB e diff 0,0632 s / 33,8 MiB,
dentro dos limites do gate. Metadados RPM dos nove caminhos e estados dos 31
membros system foram consultados sem API libvirt. A leitura autenticada dos
conteúdos não produziu uma comparação válida, pelo que não existe prova de
igualdade dos ficheiros nativos, política efetiva ou reconstrução libvirt completa.
[Evidência e procedimentos](../domains/containers/HOST.md#inputs-libvirt-e-ativação-observada-em-22-10-2026).

## Regra USB libvirt opt-in — 22-10-2026

Cinco testes do componente verificam seleção e writer únicos, paths sem receita
Ansible concorrente, captura proibida antes da leitura, parser rejeitado antes
de backup/destino, instalação/idempotência/rollback por journal exato e
interrupção/recover com preservação de uma edição posterior. As transações usam
raízes temporárias e comandos interceptados; o parser nativo só verifica a regra.
No anfitrião, plano e parser passaram sem alterações e o drift do grupo explícito
devolveu um recurso ok, zero drift/unknown. Sem grupo explícito o recurso fica
excluded, preservando a seleção opt-in. Grupo NSS existente não prova acesso USB,
ACL, SELinux, atribuição de VM ou ativação. Não houve reload/trigger, leitura de
dispositivos/guests ou aplicação nativa. [Âmbito e recuperação](../domains/containers/LIBVIRT-USB.md).

A fonte 03c988f093911ee49d71167750561cbd91726d91 passou o gate completo:
1336 testes nativos sem skips e 1336 testes Fedora 44 isolados, com 28 skips,
scanners e validações. O parser desta regra foi provado no anfitrião; o contentor
não o substitui por uma prova de dispositivos. Ruff completo passou nos 164
ficheiros Python alterados. Benchmark: restore 1,2369 s / 25,0 MiB e diff
0,0254 s / 33,7 MiB. A primeira suite identificou dois contratos que só admitiam
daemon.json; foram atualizados para permitir exatamente a nova regra revista,
mantendo a fronteira dos ficheiros privados e workloads. Não se alteraram fixtures
históricas para esconder uma mudança. Estes resultados não provam ACL, SELinux,
passthrough ou recuperação dos dispositivos/guests.

## Contratos de fontes e alterações funcionais revistas

As fixtures de migração conservam os hashes anteriores. Uma alteração funcional
posterior do sistema fica explicitada em
tests/fixtures/reviewed-system-source-changes.json, com hashes antes/depois e
justificação; o teste exige ambos e preserva o contrato de destinos/metadados.
Não atualizar a baseline histórica para fazer passar uma mudança de configuração.
A primeira alteração registada retira a atribuição duplicada de swappiness, com
testes de autoridade única e ensaio em VM; não aplica a mudança ao anfitrião.

As mudanças funcionais HOME posteriores têm contrato separado em
tests/fixtures/reviewed-home-policy-changes.json. Preservam as declarações/hashes
anteriores e identificam os novos, antes de comparar com a conciliação e a baseline
originais. A política create-only move dois outputs DMS para seeds sem mudar bytes
e atualiza desktop-doctor para usar a comparação partilhada. A variante instalada
foi depois conciliada, preservando referências externas e separando-as do audit
de fontes declaradas; só esse executável foi atualizado, com backup/idempotência.
A fixture regista também o novo input persistente de atalhos DMS e o include
correspondente, sem reescrever as baselines anteriores.

O preflight de regras udev partilha o parser nativo com o plano. Os testes usam
raízes temporárias e verificadores simulados, incluindo comando ausente, rejeição,
timeout e ausência de escritas antes de validar. Quando udevadm está disponível,
um canary confirma que verify rejeita sintaxe inválida sem executar PROGRAM,
IMPORT{program} ou RUN. O cenário [peripheral-rules em VM](../automation/testing/VM.md#cenário-peripheral-rules)
complementa esses testes com escrita privilegiada, SELinux e recuperação após reboot.

Os testes de caminhos do sistema recusam pais simbólicos e FIFO, preservam links
no próprio alvo sem ler o destino e limitam a leitura privilegiada aos ficheiros
declarados, com validação independente em Python isolado. Simulam falhas de restauro
e de reposição de serviços: recover deve tentar novamente, preservando backups e
edições posteriores. Uma topologia insegura bloqueia a reposição antes dos serviços.

Os fragmentos DMS-RULE têm testes de ordem, múltiplas chamadas por bloco,
preservação da regra automática, captura/reconstrução, tipos inseguros, formato
desconhecido, IDs duplicados e edição entre preview/escrita. A fixture de
transição conserva o snapshot anterior; o ensaio nativo rules verifica a CLI
DMS em HOME descartável. Backups continuam completos e bloqueiam qualquer edição
posterior. [Decisão e limites](adr/0007-dms-rule-fragments.md).

O layout DMS tem testes para as quatro combinações xray, geometria sem gaps,
alvos dinâmicos de frame/island, captura sem adoção desses outputs, fallback
inicial com os mesmos bytes, formato desconhecido, tipos inseguros e rollback
com estados legados. O cenário layout complementa-os com cinco funções do módulo
instalado em Qt isolado, com comandos/reloads interceptados e inputs sintéticos.
Não inicia o serviço completo nem uma sessão gráfica.
[Contrato e limites](adr/0008-dms-layout-inputs.md).

O [protocolo HOME durável](adr/0009-durable-home-recovery.md) tem testes com processos
filhos terminados abruptamente depois da publicação e durante rollback, antes dos
checkpoints. Testam propriedade por identidade, pending independente com bytes
idênticos, locks entre processos, retry, corrupção, dry-run sem escritas e migração
dos journals sem schema/schema=1. O cenário VM home-recovery acrescenta dois cortes
abruptos do QEMU; os resultados datados ficam na auditoria. Não altera a conta ativa.

Schema=3 tem 18 testes adicionais de inode/ACL/user.*, privacidade, checksums,
conflitos, falhas, legacy e política lexical, mais cinco guardas/CLI do cenário VM.
O default usa libselinux ou o CLI moderno em Python isolado; mocks de geradores
não interceptam essa consulta de leitura. O restauro volta a verificar cada alvo
depois do preflight global, protegendo edições de uma aplicação durante a reposição
dos anteriores. [Prova enforcing e cortes](adr/0010-home-inode-metadata.md).

O verificador de routing tem regressões para regras entre 5190/5200 e prioridade
zero não padrão. A fixture de fonte revista regista hashes antes/depois e conserva
a baseline física anterior. O [cenário network-routing](../automation/testing/VM.md#cenário-network-routing)
testa o helper real com iproute2/kernel em namespace dummy do guest: concorrência,
rotas, conflitos e remove, incluindo controlo negativo sem VPN/kill switch. As
guardas recusam o anfitrião antes de comandos ou filhos privilegiados. A CLI deriva
as escolhas e a validação de ambientes de um único mapa de cenários; o novo ensaio
tem um arranque e os cenários anteriores conservam os três. Resultados datados na
[auditoria](AUDIT-2026-10-21.md).

## Revisão independente de 17 de outubro de 2026

Resultados, medições antes/depois, commits, aplicação e pendências em
[revisão do desktop](reviews/2026-10-17-desktop.md). As amostras agregadas e o
benchmark reproduzível acompanham o relatório; capturas e inventários privados
permanecem locais.

## Verificação local de 17/10/2026: workspaces vazios

- 13 testes Lua exercitam a política dinâmica, incluindo fecho, movimento e
  minimização da última janela, reutilização da reserva, atalhos diretos,
  vários monitores, hotplug, eventos em rajada e remoção explícita.
- `check.py`, sintaxe Lua, Ruff e os 361 testes do repositório passaram.
- Na sessão, 12 chamadas consecutivas a `spatial.add()` devolveram o mesmo ID.
  Uma janela temporária no vazio originou exatamente uma reserva nova. Depois
  de fechar essa janela, o seu workspace foi recolhido automaticamente.
- As duas janelas anteriores permaneceram no workspace original. A configuração
  ficou sem erros e apenas um workspace vazio ficou persistente.
- Fontes aplicadas pelo gestor HOME com backup/rollback; a lista antiga de
  workspaces fixos foi preservada localmente e deixou de ser lida.

## Verificação local de 17/10/2026: área de minimizadas

- Super isolado removido a pedido; Super+Tab mantém a vista de workspaces.
- Dez testes de lógica Lua simulam envio, recuperação, destino no monitor
  atual, recuperação de todas, janelas inexistentes/fixadas e clique fora.
  Os oito testes da cábula passaram; 134 binds, sem problemas de documentação.
- Na sessão, teclas virtuais verificaram Super+H fora/dentro da área,
  Super+Shift+H, Esc, recuperação da última janela e de todas as janelas.
  Super isolado não abriu a vista geral.
- Clique fora das janelas saiu sem recuperar nenhuma. O plugin consome a
  pressão e a libertação desse clique para não ativar uma janela por baixo.
  A lógica preserva cliques nas janelas e respetivas barras de título.
- Alt+Tab dentro da área manteve as janelas minimizadas e limitou a lista a
  essa área. Esc da vista geral continuou a fechar essa vista, mesmo quando
  a área de minimizadas estava aberta por baixo.
- O utilizador confirmou no teclado/rato físico que entrar, sair e recuperar
  pelos novos controlos funcionam bem. Confirmou também que clicar numa janela
  minimizada no dock a recupera para o workspace atual. As janelas usadas para a verificação
  foram temporárias; as janelas anteriores e o workspace com foco foram repostos.
- A área não tem botões nem painel acrescentados; o rato usa o dock existente
  e o clique fora das janelas. O comportamento está em `conf/minimized.lua`
  e no plugin local `hypr-desktop` 1.2, compilado e carregado na sessão.

## Verificação local de 17/10/2026: cábula e barra

- `check.py`, `ruff check domains/desktop/home/.local/bin/atalhos` e os oito testes de
  `test_atalhos.py` passaram. O verificador de atalhos identificou 134 binds,
  sem problemas. O plano limitado aos ficheiros desta alteração terminou sem drift.
- Inspeção visual da cábula confirmou duas colunas e descrições completas,
  com altura adaptável e sem reticências. O mesmo conteúdo gera o Markdown.
- O bind inicial de Super isolado com `hl.dsp.global` não abria a vista:
  o dispatcher propagava só a libertação e o `GlobalShortcut` do spatial
  escutava `onPressed`. Corrigido para chamar `overview.toggle` por IPC.
  Teclado virtual temporário confirmou Super esquerdo/direito a abrir e fechar
  apenas na libertação, Super+F1 a abrir a cábula sem abrir a vista, e Super+Tab
  a abrir a vista. O utilizador confirmou também no teclado físico: abre e fecha.
  O dispositivo virtual foi removido no fim da verificação.
  Referência: [dispatcher global do Hyprland 0.56.2](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/config/shared/actions/ConfigActions.cpp#L1620).
- Uma notificação de teste aumentou o indicador de pendentes e manteve a
  atividade `home` com o relógio. O aviso de teste foi removido; as notificações
  anteriores foram preservadas.
- Abriram e fecharam corretamente os painéis `home` (calendário e informação),
  `notificationcenter`, `weather`, `controlcenter`, `launcher` e `wallpaper`.
  Não havia fonte MPRIS ativa: o painel `media` devolveu corretamente
  `DANK_ISLAND_ACTIVITY_UNAVAILABLE`, e os comandos de reprodução não foram
  exercitados. A abertura dos painéis não valida serviços externos ou todas
  as ações de aplicações ligadas.

## Verificações automáticas

Automático (`check.py` + `unittest`, também no CI):

- JSON/TOML/Python válidos; nenhum `/home/pmglo` em `home/`, `profiles/`, `system/`.
- Todos os ficheiros dos manifestos existem; hashes dos assets em `manifests/assets.json`.
- `dms-session-local` e auditoria de definições: patches exatos/idempotentes,
  cópia de cache que acompanha todo o pacote, classificação de todas as entradas,
  erros de loaders/limites e exclusão de conteúdos privados. Quando há Quickshell,
  teste Qt offscreen reproduz a falha de reativação e verifica a correção.
- Instalação completa num HOME temporário, idempotente, com rollback de conteúdo,
  permissões e links; recusa de symlinks em ancestrais e de backups corrompidos.
- Perfil portable sem o AOC, sem modo fixo do painel, sem toque/caneta e sem números de série.
- `atalhos` (`tests/test_atalhos.py`): categorias e subgrupos, binds em várias
  linhas, atalhos sem descrição, repetidos ou fora de categoria; a config real
  passa `--verificar` sem problemas.
- `ecras` (`tests/test_ecras.py`, Hyprland simulado): estado, modos com
  confirmação, reversão sem resposta ou com timeout, refresh e aviso de HDMI.
- `perfil` (`tests/test_perfil.py`, energia/DMS/Hyprland simulados): energia de
  cada perfil, reload só quando o aspeto muda, DND e inibição na Apresentação,
  `arrancar` termina a Apresentação e desiste se o DMS não responder.
- `system.py`: fontes presentes, modos válidos, `@USER@` substituído, grupo
  `yubikey` nunca aplicado por defeito, transação com sha256 e sem conteúdos no
  `--dry-run`, ações previstas (`RUN`/`ok`/`MAYBE`) e restarts só com `watch`.
- `system_root.py` (`tests/test_system_root.py`, raiz e `systemctl`/`semodule`
  simulados): aplicar, repetir sem alterações e desfazer (conteúdo, modo,
  dono, symlinks, pastas criadas); falha a meio dos ficheiros e das ações;
  preflight que não toca em nada; SIGTERM; `kill -9` simulado seguido de
  `recover`; lock; ficheiros editados depois (`mantido` / `--force`); módulo
  SELinux novo, anterior (reposto do `semodule -E`) e inalterado; unidades
  `masked` e paradas repostas; recusa sem root.
- `protonvpn-app-session` (`tests/test_protonvpn_session.py`, app simulada):
  cada correção aplica-se e falha sozinha quando o alvo muda; `--check` e
  códigos de saída; notificação só para reconexão; `status.json` atómico.
- `solaar-safe` (`tests/test_solaar_safe.py`): agente reposto ao sair, com
  erro e com SIGTERM; não repõe no logout; Solaar já aberto; agente que não
  para ou não volta.
- `rede` (`tests/test_rede.py`, sistema simulado): comandos ausentes, sem
  permissão, com timeout ou com JSON inválido dão ❔ e nunca ✅; o netmap com
  falha root, sem `status.json` ou com mais de 15 min não é usado; regras
  5190/5200 com tabela, marca ou seletores errados, duplicadas ou com uma regra
  anterior que apanha a marca não passam; as constantes coincidem com o
  `proton-tailscale-routing`; fugas IPv4/IPv6/DNS e do controlo da Tailscale
  testadas por `ip route get`; o veredicto das portas segue a ordem do
  firewalld e só diz "bloqueado" com regra; o fingerprint deteta allowlists
  e mudanças de zona das interfaces da VPN, ignora contadores, handles e
  conjuntos dinâmicos e não trata VPN desligada nem fontes em falta como
  alteração; `netmap-dump` sem root regista a falha em vez de a gravar como dados.
- `desktop-doctor` (`tests/test_desktop_doctor.py`, `/proc`, `/sys` e HOME
  simulados): fontes ausentes, com timeout ou JSON inválido dão ❔; sessão
  desatualizada e binários substituídos; plugins por compilar/carregar;
  componentes não instalados, sem programa, falhados ou a reiniciar; ambiente
  dos portais; GPU do Hyprland por `AQ_DRM_DEVICES` ou pelo card aberto; NVIDIA
  acordada por um monitor de GPU vs. handle do Hyprland; expectativas de
  hardware por modelo DMI (GPU ausente, suspensa ou sem driver; PCI/configuração
  ilegíveis dão desconhecido); recolha `desktop-doctor gpu` sem processos/cache;
  dependências de atalhos (incluindo `sh -c`, pipes e `wezterm start --`); drift de conteúdo,
  permissões e ausência; crashes antes/durante a sessão; JSON sem títulos de
  janelas e cache 0600; baseline e comparação com relógio simulado;
  transação de sistema interrompida/desfeita; estado da Proton (degradada,
  atualizada desde o arranque, versão não testada); unidade opcional saltada
  por condição; plugins desligados em `plugins.off`.
- `screenrec` (`tests/test_screenrec.py`, systemd, slurp, vainfo e sysfs
  simulados): escolha do codificador (iGPU, nunca NVIDIA, AV1, software,
  forçado), clique num ecrã com escala vs. área arrastada, Esc, unidade
  transitória e estado, segunda gravação recusada, lock, falha ao arrancar,
  som com o monitor do sink, estado perdido ou de outra invocação, notificação
  final e ficheiro vazio removido.
- `packages.py` (`tests/test_packages.py`): manifesto coerente, todos os
  comandos dos atalhos, lançadores e wrappers com pacote declarado, grupos (o
  `desktop-base` sem repos opcionais), `--locked`, `compat` e plano Flatpak.
- `projeto` (`tests/test_projeto.py`, systemd, WezTerm e Hyprland simulados):
  config de exemplo válida, erros de config com motivo (também no JSON do
  lançador), `.envrc` por `direnv exec`, log e resultado de uma ação real,
  ação duplicada recusada, sessão existente focada ou nova aberta, entradas do
  fzf e `init` com as pastas de `~/_projects`.
- `manage.py`: entradas `json_keys` com os mesmos valores mas outra formatação
  (o DMS grava sem newline final) não contam como alteração; `ini_keys` junta
  só as chaves geridas, mantém o resto do rc e captura só essas chaves.
- `ficheiros` (`tests/test_ficheiros.py`, ferramentas reais quando existem):
  nomes livres e ordem natural, conversões de imagem/JSON reais, menus ↔
  ações (executáveis, registados no manifesto), template matugen que o DMS
  aceita, `preparar` idempotente sem estragar a vista escolhida, pesquisa com
  ripgrep, terminal pelo shebang, ações por tipo MIME e fzf do Yazi, config do
  Yazi válida.

Verificado no sistema real (11-10-2026): `manage.py capture` e `system.py plan`
sem diferenças face ao repositório; `packages.py --locked --optional` resolve
todas as versões; gitleaks sem fugas.

Auditoria live do DMS em 17-10-2026: 612 entradas, 42 páginas, duas correções e
677 valores sintéticos de persistência. Evidência e limites por opção em
[DMS-SETTINGS](DMS-SETTINGS.md).

Não validado: reinstalação completa num Fedora limpo.

Após restaurar:

```sh
desktop-doctor          # sessão, plugins, componentes, portais, GPU/NVIDIA, drift, crashes
rede
journalctl -b -p warning --no-pager | tail -50
```

Medir antes/depois de uma alteração de desempenho (mesma sessão, mesmo perfil
de energia e monitores, sem atualizar componentes entre medições):

```sh
desktop-doctor baseline 60   # antes
desktop-doctor baseline 60   # depois
desktop-doctor comparar
```

Vista geral e Alt+Tab com muitas janelas (abre janelas GTK de teste em
workspaces que não estão à vista e fecha-as no fim):

```sh
scripts/bench-spatial.py 10 30 60                  # vista fechada; não mexe no ecrã
scripts/bench-spatial.py --abrir --ecra /tmp/b 30  # abre a vista e o Alt+Tab (~30 s)
```

Esperado: `falhas_captura` = 0 e `previews_recriados` = 0 com a vista fechada;
`selecao_visivel` = true. Medido a 12-10-2026 (2 ecrãs; antes → depois):

| | 30 janelas | 60 janelas |
|---|---|---|
| Vista fechada: previews | 66 → 3 | 126 → 3 |
| Vista fechada: CPU com 20 mudanças | 8 % → 1 % | 16 % → 1 % |
| Vista aberta: CPU | 166 % → 19 % | 164 % → 25 % |
| Alt+Tab: células / CPU | 66 / 160 % → 12 / 6 % | – → 11 / 7 % |

Os 160 % vinham de capturas de janelas sem área, repetidas sem pausa.

Teclado, pesquisa e preferências da vista, sem teclado virtual (abre a vista):

```sh
q() { qs -c spatial ipc call overview "$@"; }
q preferencias                       # valores efetivos (movimentoReduzidoEfetivo segue o DMS)
q pref cantoAtraso 200; q pref cantoAtraso 0
q procurar "wez"; q tecla Down; q tecla Escape   # query/results/resIndex
q tecla Tab; q tecla Shift+F10; q tecla Down; q tecla Escape   # kb e menu
q tecla Escape                       # fecha a vista
```

Esperado: `results` com as janelas que correspondem; `kb` com a janela escolhida e
`menu` com a entrada atual. Para testar Shift+←/→ e Del usar uma janela descartável
(`zenity --info --title spatial-teste &`); remover depois o workspace vazio criado
(`hyprctl repl 'return spatial.remove(N)'`).

Perfis de energia (APU, `power1_input` do hwmon `amdgpu`, 12-10-2026, em
repouso / 4 núcleos em carga): Equilibrado 12,6 / 56,4 W; Autonomia
13,5 / 23,4 W. Em repouso a diferença está no ruído; o limite em carga é o
que muda.

## Verificação local de 17/10/2026: IA na barra

- `check.py`, Ruff completo dos dois ficheiros Python afetados e Bandit passaram.
  A suite completa terminou com 393 testes; 32 cobrem o helper IA e a árvore.
- Inventário nativo encontrou mais de 1500 registos locais; o teste isolado
  confirma 250 entradas Codex, incluindo 125 arquivadas, sem o limite anterior.
  A árvore preserva antepassados nas pesquisas e termina perante ciclos.
- As quotas Codex e Copilot foram consultadas pelas ferramentas autenticadas,
  sem extrair tokens. Testes distinguem créditos IA de pedidos premium,
  respeitam as janelas publicadas e preservam valores antigos como desatualizados.
  A integração Claude foi testada com payload oficial simulado e ficheiros `0600`;
  não havia uma sessão Claude ativa para confirmar quotas reais nesta máquina.
- Pelo controlador do próprio widget, o sinal do botão de detalhes abriu o
  painel do modelo; preparar `qwen3:0.6b` alterou a contagem de memória de 0 para
  1 e mostrou memória/GPU. Libertar pediu confirmação. `qwen3-embedding:0.6b`
  também entrou/saiu da memória; a confirmação espera a libertação assíncrona.
- Conversar abriu uma sessão Ollama vazia, sem enviar prompts. O inventário
  passou de 4 para 5 sessões/agentes e associou um cliente ao modelo correto.
  A verificação repôs o estado de memória anterior e fechou o terminal de teste.
- A cache de componentes DMS manteve uma versão antiga após reload isolado do
  plugin. Reiniciar só `dms.service` carregou a versão IPC 6, com as novas ações,
  quotas e árvore. A apresentação foi inspecionada na sessão gráfica.
- Arquivo/interrupção e proteção contra PID reutilizado têm testes isolados;
  não se interromperam agentes nem se alterou o arquivo de conversas reais para
  exercitar os controlos. O teste de modelos não valida todos os tamanhos ou
  aplicações locais que possam usar Ollama sem publicar uma associação.

## Verificação local de 17/10/2026: libertar modelo e fechar a conversa

- A ação manual Libertar memória fecha primeiro os painéis das conversas Ollama
  desse modelo, incluindo aliases do mesmo digest. A confirmação informa sobre
  o fecho. A expiração automática da memória continua a preservar as conversas.
- Teste nativo com `qwen3:0.6b`, sem enviar prompts: abriu um terminal temporário
  com a conversa e um segundo painel separado. Libertar memória fechou apenas
  o painel da conversa, confirmou a saída do modelo de `/api/ps` e preservou o
  segundo painel e todos os terminais anteriores. O painel de teste foi removido.
- Nove testes novos verificam a ordem fecho/libertação, aliases, painéis na mesma
  janela, TTY/ascendência, segundo plano, PID reutilizado, GUI reiniciada e falhas
  de fecho/descarga. A suite completa passou com 402 testes (41 do painel IA),
  juntamente com `check.py`, Ruff e Bandit.
- Fontes e helper aplicados com backup; a interface passa a versão IPC 7.

## Verificação local de 17/10/2026: apresentação compacta do painel IA

- Interface IPC 8 aplicada com backup e reinício apenas de `dms.service`.
  Inspeção gráfica dos três separadores, detalhes de sessão/provider/modelo,
  pesquisa vazia e confirmação de libertação. A altura da vista de sessões
  acompanhou a lista e encolheu na pesquisa sem resultados.
- Os sinais dos próprios botões verificaram separadores, filtros de arquivo,
  expansão/recolha da árvore, detalhes, Voltar, Outros providers e filtros
  locais. Parar motor pediu confirmação e Cancelar preservou o serviço.
- Preparar na memória foi acionado nos detalhes de `qwen3:0.6b`, instalado e
  sem clientes. A linha passou a Na RAM/GPU, com memória e contagens atualizadas.
  Libertar pediu confirmação, o cancelamento preservou a residência e a
  confirmação seguinte repôs o estado inicial. Não se abriram conversas.
- Sem erros QML do painel nos logs nativos após a navegação. `check.py` e os
  402 testes existentes passaram; não houve mudanças no helper nem nos dados
  dos providers. Capturas temporárias ficaram fora do repositório.

## Conciliação dos helpers globais — 21-10-2026

A fonte revista de ia-barra e o helper pet-desktop foram conciliados por alvo,
sem merge dos históricos nem instalação nativa. Passaram os testes específicos
e 909 testes locais; o contentor Fedora passou a mesma suite com 23 skips da
imagem mínima, restauro/idempotência/rollback e construção dos 31 payloads.
O cenário VM HOME/journald passou três arranques/dois reboots e recuperação.
Os testes de interação usam mocks, sem enviar teclas, cliques ou ações AT-SPI
à sessão ativa; o plan selecionado dos executáveis nativos deu zero alterações.
Árvores de fontes, relatórios e limites em
[AUDIT-2026-10-21](AUDIT-2026-10-21.md#conciliação-seletiva-das-interfaces-globais).
O [contrato integral](DELIVERY.md) continua aberto e os commits suspensos.

## LLMNR carregado, seleção DNS e preview JSON — 21-10-2026

Passaram 923 testes locais, scanners/gates e Ruff nos 62 Python alterados. A mesma
árvore passou no contentor Fedora 44 (23 skips) e na VM HOME/journald com três
arranques/dois reboots. A prova real distingue ficheiro de configuração de valor
LLMNR carregado e confirma unknown sem ativação quando o resolved está parado;
remove a fixture e repõe o global inicial. apply --json conserva um alvo
deliberadamente divergente e não cria backups no guest. A conta ativa também
passou essa verificação de preview após a correção.

Só o executável de diagnóstico rede foi atualizado nativamente, com backup HOME
schema=3 e verificação de bytes/ownership/atributos; nenhuma política de rede ou
serviço foi alterada. O [registo de auditoria](AUDIT-2026-10-21.md#resolver-carregado-seleção-dns-e-preview-da-orquestração)
contém árvores, relatórios, âmbito e limitações. A entrega integral e os commits
continuam pendentes; não é uma prova de fugas DNS ou do kill switch real.

## Auditoria seletiva e routing IPv4/IPv6 — 21-10-2026

Passaram 934 testes locais sem skips, os scanners/gates e Ruff nos 64 Python
alterados. O contentor Fedora 44 passou 934 testes (23 skips) e o restauro/
idempotência/rollback portable, com 31 payloads apenas construídos. A VM
network-routing passou num arranque, com política IPv6 sintética independente,
fallback, falta de resultado IPv6 mantendo IPv4 e preservação das regras/rotas
IPv6 pelo helper IPv4. Confirma o tipo dummy do fixture sem inferir proprietário.

Na estação, os filtros --domain/--probe executaram as leituras selecionadas; o
exportador privilegiado existente atualizou só o snapshot de diagnóstico. O
[registo](AUDIT-2026-10-21.md#decisões-de-routing-e-backends-vpn) distingue essa
evidência de uma leitura direta nftables e da proteção efetiva ainda por provar.
Nenhuma configuração persistente mudou; commits continuam suspensos.

## Prefixo manual e ativação HOME — 21-10-2026

Passaram 959 testes locais sem skips, gates/scanners e Ruff nos 71 Python alterados.
O contentor Fedora 44 passou os mesmos 959 testes (23 skips), restauro portable,
idempotência/rollback e construção dos 31 payloads. A VM HOME/journald passou
três arranques/dois reboots e a nova fixture de prefixo imutável/launcher HOME:
plano sem escrita, publicação/idempotência, rollback por alvo e metadados conservados.
Os ficheiros de aplicação/hook são literais e nunca foram executados. A preparação
nativa só verificou o artefacto/recibo/bytes/modos existentes; o plano HOME não
propôs alterações e não houve aplicação ou reinício nativo nesta etapa.

O [registo](AUDIT-2026-10-21.md#preparação-manual-coucou-e-ativação-home) conserva as
árvores e a correção da permissão de staging detetada pelo scanner, sem exceção
de segurança. A fonte exata mochi.25, preferências e provider DMS externo continuam
pendentes. Nenhum destes ensaios prova a entrega integral do Fedora.

## Triggers e comparação independente de ficheiros — 21-10-2026

Passaram 970 testes locais sem skips, gates/scanners e Ruff nos 74 Python alterados.
O contentor Fedora 44 passou 970 testes, com 23 skips, HOME portable e 31 payloads
sem aplicação. A VM passou três arranques/dois reboots: comparou default de timer,
Unit= explícito e override com o systemd real, sem iniciar unidades sintéticas,
além das provas de recuperação anteriores. A estação confirmou a relação carregada
de rede-vigiar por leitura. As cinco chamadas documentadas no catálogo são provas
das fontes revistas, não de execução histórica ou autorização concedida.

O novo fallback de drift reutiliza a comparação estrita por ficheiro e conserva
erros/unknown apenas nos alvos afetados. A recusa de /usr/local/sbin e a falta
de acesso Polkit mantêm-se; plan/apply e recuperação não foram relaxados. O
[registo de auditoria](AUDIT-2026-10-21.md#diagnóstico-de-rede-origem-dos-triggers-e-erros-de-leitura-independentes)
contém árvore, resultados e relatórios privados. Nenhuma política nativa mudou e
os commits continuam suspensos.

## Alias local Fedora e pins de resolução — 21-10-2026

Passaram 984 testes locais sem skips, gates/scanners e Ruff nos 75 Python alterados.
Fedora 44 passou 984 testes (23 skips), HOME portable e os 31 payloads sem aplicação.
A VM passou três arranques/dois reboots, incluindo a nova prova com root real:
resolução exata do alias, backup pelo path lógico, rollback, journal legado com
aviso, bloqueio de resolução diferente mesmo com --force e recover repetido após
repor a topologia. O leitor root isolado foi também provado no alias real do guest.
As provas de fixtures não executam os helpers de rede/greeter e não alteram o host.
Os pais existentes abaixo de bin também exigem confiança root. A VM recusou UID
externo/escrita de grupo e comprovou criação e rollback de um pai ausente. A suite
verifica ainda a resolução à entrada da escrita após preparar os diretórios.

Na estação, o plano de rede já compara os helpers pelo alias validado; netmap tem
seis ok e um unknown por acesso Polkit. Guardas para os restantes symlinks e
proteção de conflitos permanecem. [Contrato de compatibilidade](adr/0012-fedora-local-sbin-alias.md)
e [registo](AUDIT-2026-10-21.md#alias-local-fedora-e-continuidade-dos-snapshots-privilegiados).
Os testes não provam a entrega integral nem autorizam aplicar os grupos críticos.

## Responsabilidade declarada e origem pendente — 21-10-2026

Passaram 988 testes locais sem skips e os gates/scanners. Fedora 44 passou os
mesmos 988 testes, com 23 skips, restauro/idempotência/rollback HOME portable e
31 payloads sem aplicação. Os testes acrescentados mantêm separadas gestão de
ficheiro por localização/âmbito, links/seeds, expectativa RPM e origem desconhecida.
Na comparação seletiva nativa, 27 dos 28 ficheiros declarados coincidem; a diferença
revista do desktop-doctor fica preparada e não foi aplicada. As 275 pendências
não foram reduzidas artificialmente. O [registo](AUDIT-2026-10-21.md#responsabilidades-de-ficheiros-executáveis)
identifica árvore, evidência e limites; os escritores/recuperação não mudaram e
a prova VM anterior conserva o seu âmbito. Commits continuam suspensos.

## Política do restante estado de aplicação — 21-10-2026

Passaram 996 testes locais sem skips, gates/scanners e Fedora 44 com 996 testes,
23 skips, HOME portable/idempotência/rollback e 31 payloads apenas construídos.
O contrato de namespaces rejeita propriedade duplicada, paths e metadados
inválidos; não promove observação a conteúdo desejado nem expande a seleção
para a aplicação/pacotes. O restante estado de três namespaces tem decisão local
explícita; ficheiros/chaves HOME conservam os gestores. Code foi apenas observado
como symlink, sem seguir o destino ou ler conteúdos. Não houve aplicação nativa.
O [registo](AUDIT-2026-10-21.md#políticas-locais-de-aplicação-e-responsabilidade-restante)
identifica árvore e provas. A fila restante tem 272 revisões; a prova VM anterior
não foi repetida para esta alteração de metadados/consulta.

## Referência externa AI Local e âmbito Ollama — 21-10-2026

Passaram 997 testes locais sem skips e Fedora 44 com 997 testes/23 skips, gates,
scanners, HOME portable/idempotência/rollback e 31 payloads sem aplicação. O novo
teste confirma a referência offline sem transferir a gestão de workloads ou retirar
o override global do gestor system. A descrição do grupo foi corrigida porque a
fonte de afinação não define o bind. O plano nativo não propôs alterações; drift
comparou apenas o ficheiro declarado, com um ok e quatro excluídos. Três unidades
têm metadados selecionados complete/fresh; isso não prova origem/conteúdo/saúde.
O [registo](AUDIT-2026-10-21.md#integração-ai-local-externa-e-afinação-global-ollama)
identifica referência documental externa, árvore, limites e relatórios. Nenhuma
configuração ou serviço nativo mudou, a fila continua em 272 e os commits suspensos.

## Temas de terminal e compatibilidade Dux — 21-10-2026

Passaram 1001 testes locais sem skips, gates/scanners e Fedora 44 com os mesmos
1001 testes/23 skips, HOME portable/idempotência/rollback e 31 payloads sem aplicação.
A VM passou três arranques/dois reboots, recuperação após interrupção e os fixtures
anteriores, preservando a imagem base e removendo credenciais temporárias.
Quatro cenários DMS isolados passaram com hashes das fontes atuais: cores/temas,
atalhos, regras e inputs de layout. Usam CLI/templates/funções nativos com consumidores
e contexto selecionados sintéticos; não provam sessão gráfica, terminal real,
cursor ou reload. Falhas de compatibilidade com Dux 2.0 foram corrigidas no harness
e no parser estrito de cabeçalhos conhecidos, sem alterar aplicações nativas.

Três fontes movidas para seeds preservam bytes/destinos. O plano nativo propôs
zero alterações nesses alvos. Sete políticas locais preservam subconjuntos HOME;
a fila tem agora 268 revisões. Atuin conserva revisão aberta e captura integral
desativada, comprovada sem ler configuração nativa. Journals antigos não foram
convertidos em prova de origem Git. O [registo](AUDIT-2026-10-21.md#temas-gerados-políticas-locais-e-compatibilidade-dux-shell)
identifica árvore, relatórios e limites. A entrega integral e os commits continuam
pendentes; estas provas não autorizam reconciliação da máquina ativa.

## Helper Dux e migração XDG — 21-10-2026

Passaram 1008 testes locais sem skips e Fedora 44 com 1008 testes/23 skips,
gates/scanners, restauro/idempotência/rollback HOME portable e 31 payloads sem
instalação. O helper preparado valida a estrutura Dux conhecida e delega no CLI
empacotado sem cache ou patches; os testes mantêm o suporte legado e recusam
estruturas ambíguas. --check passou com fontes públicas nativas, sem launch/IPC.
O alias de consulta dux conserva identidade/membros e não infla fontes ou revisões.
Os dois problemas encontrados na primeira suite foram corrigidos: scope dos aliases
em coverage e registo revisto do conteúdo do helper, sem mudar a baseline original.

A observação revelou 24 mapeamentos HOME legados perante os namespaces dms atuais;
o plano nativo selecionado foi recusado e a migração continua pendente. O teste
sintético preserva destinos canónicos e aliases config/state. O inventário de 896
entradas públicas não testa UI/ações. O [registo](AUDIT-2026-10-21.md#dux-origem-empacotada-helper-e-migração-xdg-pendente)
identifica árvore/provas/limites. Não se repetiu VM para consulta/helper sem mudança
de journals/escritores. Nenhuma configuração nativa mudou e os commits continuam
suspensos.

## Namespaces canónicos Dux e drift HOME parcial — 21-10-2026

Passaram 1019 testes locais sem skips, gates/scanners e Fedora 44 com 1019 testes,
23 skips, restauro/idempotência/rollback HOME portable e 31 payloads sem instalação.
A VM passou três arranques/dois reboots com o HOME canónico e os escritores atuais;
a mudança posterior foi apenas o leitor de drift/seus testes e documentação.
Os quatro cenários DMS passaram novamente com hashes de inputs atuais. O probe
adicionado à CLI passou 453/107 campos sintéticos e 35/nove seleções, com bibliotecas
nativas em sandbox, sem executar plugins, ações ou scripts capturados.

As provas específicas cobrem 24 mapeamentos movidos, aliases/dados locais preservados,
metadados JSON iniciais não reconciliados/capturados, idempotência/captura/rollback e
targets antigos que nem force redireciona. A baseline original ficou intacta.
Os dois RPMs escolhidos passaram checksum/assinaturas em downloads temporários,
sem instalação ou alteração da confiança da estação.

Drift nativo tem 28 ok/nove diferenças/um unknown/um excluído; o Lua atual recusado
não esconde as outras comparações HOME. Plan/apply mantêm a recusa. A comparação
guarda hashes e nomes de chaves selecionadas, sem conteúdos/valores privados;
as preferências PAM selecionadas coincidem. O [registo](AUDIT-2026-10-21.md#mapeamentos-canónicos-dux-schemas-iniciais-e-isolamento-de-drift-home)
identifica árvores, relatórios e limites. A sessão não foi reconfigurada, nove
diferenças e o formato Lua precisam de revisão; commits e entrega integral pendentes.

## Gramática Dux e plano do componente — 21-10-2026

Passaram 1024 testes locais sem skips, gates/scanners e Fedora 44 com os mesmos
1024 testes/23 skips, restauro/idempotência/rollback HOME e 31 payloads sem aplicação.
A VM passou três arranques/dois reboots e executou adicionalmente a suite de
layout no guest SELinux enforcing. Nenhum compositor/configuração Lua foi iniciado.
O probe Qt usa as funções públicas e BlurStrength.js real; quatro estados xray e
onze conjuntos de geometria passaram. Theme/capacidades continuam sintéticos e
os comandos de escrita/reload são interceptados.

As novas provas verificam tabelas tipadas, preservação de outputs, captura só dos
inputs, backup/rollback e recusa de código/dados desconhecidos ou inconsistentes.
Drift nativo tem 29 ok/nove diferenças/zero unknown/um excluído. O plano dos 35
targets concluiu; o layout nativo não mudou e as nove diferenças não foram aplicadas.
O [registo](AUDIT-2026-10-21.md#geometria-dux-tipada-e-plano-nativo-completo-do-componente)
identifica árvore/relatórios e os limites de UI/compositor. Commits e o objetivo
integral continuam pendentes.


## Responsabilidades de estado local e campos INI/JSON — 21-10-2026

Passaram 1028 testes locais sem skips, gates/scanners e Fedora 44 com 1028 testes,
23 skips, HOME portable, idempotência/rollback e 31 payloads sem aplicação. As novas
regressões distinguem namespace e campos não selecionados, recusam exceções de
aplicações para ficheiros integrais, conservam gestores/classificação e seleção,
e não inventam presença para políticas sem observação. Uma expectativa antiga de
Baloo foi atualizada para exigir preservação explícita sem adotar o restante estado.
Nove inspeções CLI offline, Ruff nos 89 ficheiros alterados e 411 links locais passaram.

O catálogo deriva os alvos parciais de files.json, sem nova fonte de deployment.
As 18 políticas resolvem nove revisões, deixando 259 pendentes; MIME partilhado,
Atuin, diferenças Dux e efetividade das aplicações conservam revisão própria.
O [registo](AUDIT-2026-10-21.md#responsabilidade-por-campos-inijson-restantes-e-estado-local-dux)
identifica árvore, relatórios e limites. Não se repetiram provas VM dos escritores
inalterados nem se aplicou configuração nativa. Só documentos mudaram depois da
árvore testada. Commits, publicação e conclusão integral continuam pendentes.


## Candidatos RPM manuais e CLI de verificação — 21-10-2026

Passaram 1039 testes locais sem skips, gates/scanners e Fedora 44 com 1039 testes,
23 skips, HOME portable, idempotência/rollback e 31 payloads sem instalação.
Onze testes novos verificam isolamento dos bytes consultados, limpeza, recusa de
links/FIFO, divergências e receitas sem registo/proprietário consistente, preview
sem ler artefactos e impossibilidade de instalar/adotar através desta capacidade.
Coucou conserva os seis testes do seu contrato de preparação e ativação separada.

Os dois RPMs oficiais selecionados passaram download/checksum e a CLI final real,
com cabeçalhos correspondentes às receitas, sem extração, hooks ou transação.
Os downloads/temporários foram removidos. O launcher global passou os previews
fora do checkout. Ruff nos 91 ficheiros alterados e 426 links locais passaram.
O [registo](AUDIT-2026-10-21.md#candidatos-rpm-manuais-por-domínio-e-verificação-sem-instalação)
identifica árvore, relatórios e limites. A verificação é de candidatos: instalação
histórica, intenção, assinatura, dados e reconstrução integral continuam por provar.
As 259 revisões mantêm-se. Só documentação mudou depois da árvore testada; não se
repetiu VM dos escritores inalterados. Nenhuma configuração nativa, commit ou
publicação foi realizada nesta etapa.


## Política declarada de autostarts e navegação de inputs — 21-10-2026

Passaram 1048 testes locais sem skips, gates/scanners e Fedora 44 com 1048 testes,
24 skips, HOME portable, idempotência/rollback e 31 payloads sem instalação. O
helper systemd passou quatro seleções de desktop sintéticas em bwrap nativo; o
novo teste fica skipped na imagem sem helper/sandbox. As nove regressões novas
conservam fonte/gestor, distinguem intenção literal de execução, recusam fontes
parciais/variantes/sintaxe ambígua, mantêm revisão com metadata stale/incompleto ou
generator não confirmado e provam que paths não alarga deployment. Um contrato
parcial reabre a revisão que o ficheiro integral tinha fechado.

Cinco paths e previews de plano exato passaram, incluindo o launcher global fora
do checkout. A comparação nativa dos inputs encontrou três iguais e duas diferenças
de conteúdo, sem valores exportados ou aplicação. As cinco responsabilidades
administrativas ficam revistas; a fila tem 254 pendências. O desktop-file-validate
aceitou três fontes e rejeitou duas pelo nome Hyprland não registado; esse diagnóstico
continua explícito, sem renomear fontes, relaxar gates ou alegar validação integral.
Ruff nos 94 ficheiros alterados e 433 links locais passaram.

O [registo](AUDIT-2026-10-21.md#política-dos-inputs-autostart-e-responsabilidade-administrativa-das-saídas-geradas)
identifica árvore, relatórios e limites. Só documentação mudou após a árvore testada;
não se repetiram provas VM dos escritores inalterados. Não houve alterações aos
inputs/serviços ativos, autenticação, locks, commits ou publicação. O objetivo
integral continua por concluir.

## Preferências TOML parciais e corrida de preimagem — 21-10-2026

Passaram 1069 testes locais sem skips, gates/scanners, auditoria das dependências,
Ruff nos 99 ficheiros Python alterados e 445 links locais. O contentor Fedora 44
foi reconstruído com python3-tomlkit e passou 1069 testes/24 skips, restauro HOME
portable, idempotência/rollback e 31 payloads sem aplicação. As 21 regressões novas
cobrem o formato/missing-library, estado privado sintético, fontes reais de ambos
os perfis, metadados iniciais, captura tipada, exclusividade, symlinks/FIFO,
conflitos após merge, catálogo e bootstrap guardado do runtime.

A VM journald executou também a suite TOML: preferências reais com valores privados
sintéticos, plano/apply seletivo em temporários, captura, idempotência e rollback.
Passaram três arranques/dois reboots, SELinux Enforcing e recuperação após
interrupção. O runtime oficial fixado foi instalado por DNF só no guest, com
assinatura verificada e todos os repos desativados. Não houve instalação ou
importação de chaves no host; a base ficou intacta, QEMU terminou e as credenciais
temporárias foram removidas.

O plano nativo de Atuin/OpenLogi deu zero alterações, mantendo hashes/modos; não
capturou preferências nem executou os clientes. O launcher global localizou as
fontes novas fora do checkout. [Árvore e relatórios](AUDIT-2026-10-21.md#preferências-toml-e-preimagem-dos-fragmentos-home).
O [ADR 0016](adr/0016-partial-toml-preferences.md) distingue preferências geridas,
estado local e rollback completo. A unidade OpenLogi, efeitos GUI/dispositivos e
os restantes blocos de DELIVERY continuam pendentes. Só AUDIT/VALIDATION mudaram
após a árvore testada. Sem aplicação nativa, commit ou publicação.

## Responsabilidade da unidade OpenLogi — 21-10-2026

Passaram 1077 testes locais sem skips e gates/scanners. O contentor Fedora 44
passou os mesmos testes/24 skips, HOME portable, idempotência/rollback e 31 payloads
sem aplicação. Ruff nos 101 ficheiros Python alterados e 458 links locais passaram.
As oito regressões novas verificam preferência booleana do Git, metadados/keys
inválidos, exclusividade de escritor, navegação portable sem expandir deployment,
preservação da unidade/link existentes e ausência de nova escrita HOME nesses
outputs. Journals históricos recuperam após a retirada e recusam uma edição
posterior da aplicação. A baseline original de contratos/hashes permanece intacta.

A VM journald executou também essa suite com SELinux Enforcing, em três arranques
e dois reboots; recuperação após interrupção continua a passar. A imagem base
ficou intacta, QEMU terminou e as credenciais temporárias foram removidas. Os
planos nativos das preferências/drop-in deram zero mudanças e preservaram a
unidade/link. O launcher global resolveu componente e paths portable fora do
checkout. Não se iniciou OpenLogi nem se comprovou a ativação real ou efeitos HID.

[Árvore e relatórios](AUDIT-2026-10-21.md#unidade-openlogi-entregue-à-aplicação-e-recuperação-histórica).
O [ADR 0017](adr/0017-application-service-ownership.md) distingue a decisão de
escritor das origens/drop-ins ainda desconhecidos. Continuam 252 revisões pendentes.
Só AUDIT/VALIDATION mudaram após a árvore testada; sem commit ou publicação.

## Perfis da sessão e fronteira do backend de energia — 21-10-2026

Passaram 1085 testes locais sem skips, gates/scanners, Ruff nos 103 ficheiros
Python alterados e 467 links locais. Fedora 44 passou os mesmos testes/24 skips,
HOME portable, idempotência/rollback e 31 payloads sem aplicação. A suite de
perfis de sessão tem 20 casos: os oito novos verificam falha/fallback de energia,
limpeza independente, estados conservados para retentativa, processo com clientes
sintéticos, timeout da unidade, duas folhas DMS explícitas e relações entre gestores.
O mock antigo comparava tuplos com listas e foi corrigido para simular os clientes
nas condições de erro, sem trocar a implementação por uma resposta sempre positiva.

A VM journald executou também essa suite com SELinux Enforcing, em três arranques
e dois reboots. As provas anteriores de recuperação após interrupção passaram;
QEMU terminou, a base ficou intacta e as credenciais temporárias foram removidas.
Não se executaram os clientes reais de energia, DMS ou compositor. A ausência das
duas preferências nativas e os três planos propostos não autorizam aplicá-los;
hashes/modos permaneceram intactos. O launcher global resolveu perfil e paths
portable fora do checkout.

[Árvore e relatórios](AUDIT-2026-10-21.md#perfis-gestores-systemd-falhas-de-runtime-e-inputs-dms).
O [contrato do domínio](../domains/hardware/PROFILES.md) explicita efeitos parciais,
retentativa e limites do rollback runtime. Só AUDIT/VALIDATION mudaram após a
árvore testada; sem alterações nativas, commit ou publicação. A fila tem 251
revisões após retirar a referência user incorreta, mantendo o backend de sistema.

## Autoridade declarada e proveniência vendor — 21-10-2026

Passaram 1097 testes locais sem skips, gates/scanners, Ruff nos 110 ficheiros
Python alterados e 475 links locais. Fedora 44 passou os mesmos testes/24 skips,
HOME portable, idempotência/rollback e 31 payloads sem instalação. As 12 regressões
novas validam fonte declarada separada de origem histórica, máscara/fragmento,
exclusão de fontes parciais/dinâmicas, opt-in e --check, cache/limite de consultas,
falhas e metadata parcial sem perda dos campos conhecidos, privacidade e ambiguidades.

A VM passou três arranques/dois reboots com SELinux Enforcing. A unidade Journald
já ativa teve a associação RPM real consultada, preservando o serviço e mantendo
conteúdo não verificado. Não se instalaram pacotes no host nem se leram corpos
privados. A base ficou intacta, QEMU terminou e as credenciais temporárias foram
removidas; as provas anteriores de recuperação continuam a passar.

O lote nativo selecionou 20 unidades não geradas: 17 com metadata completa/atual,
16 referências vendor associadas, uma ambígua e quatro paths públicos distintos.
Máscaras/template e restantes políticas mantêm os desconhecidos. O launcher global
funcionou fora do checkout. [Árvore e relatórios](AUDIT-2026-10-21.md#origem-de-deployment-e-associação-rpm-dos-caminhos-vendor).
O [contrato](../domains/services/PROVENANCE.md) conserva 251 revisões: estas provas
não são verificação de bytes, históricos, overrides ou configuração integral.
Só AUDIT/VALIDATION/COVERAGE/DELIVERY mudaram após a árvore testada. Sem alterações
nativas, commit ou publicação.

## Autoridades externas e escritores por âmbito — 21-10-2026

Passaram 1105 testes locais sem skips, gates/scanners e Ruff dos 112 ficheiros
Python alterados. Fedora 44 passou os mesmos testes/24 skips, HOME portable,
idempotência/rollback, launcher e 31 payloads sem aplicação. Os oito testes novos
validam referências fixadas e públicas, ausência de leituras externas, autoridades
distintas, rejeição de escritores concorrentes, hipóteses e identidade/scope,
integração no catálogo e seleção de deployment preservada.

As cinco relações AI Local foram verificadas contra quatro objetos Git de fontes
externas fixadas; o launcher global expôs os contratos em inspect/dependencies
fora do checkout. Esses contratos não verificam bytes instalados, overrides,
enablement desejado ou workloads. A fila mantém 251 revisões.

Os writers e protocolos privilegiados não mudaram: conserva-se a prova VM anterior
com a sua árvore/âmbito, sem nova execução nesta etapa de metadados offline.
[Árvore, resultados e relatórios](AUDIT-2026-10-21.md#autoridades-externas-dos-serviços-ai-local).
Só AUDIT/VALIDATION/COVERAGE/DELIVERY mudaram após a árvore testada.
Sem alterações nativas, commit ou publicação.

## Storage loop persistente e preflight fstab — 21-10-2026

Passaram 1116 testes locais sem skips, gates/scanners e Ruff dos 115 ficheiros
Python alterados. Fedora 44 passou a mesma suite/24 skips, HOME portable,
idempotência/rollback, launcher e 31 payloads sem aplicação. Os onze testes novos
validam o candidato privado libmount, rejeição/timeout/ausência antes dos alvos,
limites, ausência de montagens no plan/preflight e isolamento/seleção da CLI VM.

A VM storage-mounts passou três arranques/dois reboots com SELinux Enforcing:
Btrfs loop criado só no guest, fstab com backup, idempotência, montagem e dados
após reboot, rollback, edição posterior kept e recuperação depois de interrupção.
Confirmou o reload pendente reaplicado após reboot, remoção da unidade gerada e
retenção dos dados depois de recuperar a configuração. Base intacta, QEMU parado
e credenciais temporárias removidas. [Árvore e relatórios](AUDIT-2026-10-21.md#montagens-persistentes-e-recuperação-de-configuração-versus-dados).

O [procedimento](../domains/storage/RECOVERY.md) distingue recuperação de configuração
e de dados. Não declara fstab nativo, não prova os discos/filesystems restantes e
não altera o tratamento compatível de kept. Só documentação mudou após a árvore
testada; configuração nativa, commits e publicação permanecem sem alterações.

## Preservação partilhada e plan por componente HOME — 21-10-2026

Passaram 1122 testes locais sem skips, gates/scanners e Ruff dos 115 ficheiros
Python alterados. Fedora 44 passou a mesma suite/24 skips, HOME portable,
idempotência/rollback, launcher e 31 payloads sem aplicação.

Os seis testes novos verificam a seleção MIME sem handlers, privacidade rclone,
gestores Qt/Proton anteriores, comandos-only JSON, recusa de recursos vazios e
alvos exteriores e delegação de plan ao gestor HOME. Uma execução real em HOME
sintético preservou todos os bytes e ignorou JSON privado inválido não selecionado,
sem criar backups. O launcher global confirmou planos MIME/Qt fora do checkout;
o drift nativo teve dois MIME ok. Isso não prova handlers ou plugins efetivos.

As seis políticas fecham revisões administrativas, mantendo classificação,
estado privado e os contratos dos ficheiros desejados. Restam 245 revisões.
[Árvore e relatórios](AUDIT-2026-10-21.md#preferências-partilhadas-e-planeamento-home-por-componente).
A VM anterior conserva a sua árvore/âmbito: os gestores de escrita e protocolos
não mudaram. Só AUDIT/VALIDATION/COVERAGE/DELIVERY mudaram depois da árvore testada.
Sem alterações nativas, commit ou publicação.

## Grubby e argumento BLS descartável — 21-10-2026

Passaram 1129 testes locais sem skips, gates/scanners e Ruff dos 117 ficheiros
Python alterados. Fedora 44 passou a mesma suite/24 skips, HOME portable,
idempotência/rollback, launcher e 31 payloads sem aplicação. Os sete testes novos
validam guardas de todas as fases, índice único limitado, apresentação de paths,
parsers sem expressões, rejeição de symlink/FIFO, quatro fases e CLI VM opt-in.

A VM boot-arguments passou quatro arranques/três reboots, BIOS e SELinux Enforcing.
Um marcador na entrada BLS atual foi aplicado/removido com grubby, preservando
outro argumento e os inputs anteriores. A interrupção antes do checkpoint final
foi recuperada e o quarto boot confirmou ausência efetiva do marcador. O runtime
não se alterou ao escrever/remover apenas a configuração persistente. O kernel
por omissão e as opções de segurança selecionadas permaneceram iguais.

Base intacta, QEMU parado e chaves/seed locais removidos. Não há prova de Secure
Boot/UEFI/UKIs, novos kernels, initramfs, drivers, media ou falhas sem SSH.
[Árvore, diagnóstico e relatórios](AUDIT-2026-10-21.md#argumento-bls-por-ferramenta-fedora-e-recuperação-após-interrupção).
Os gestores/journals de produção não mudaram; o checkpoint pertence à fixture.
Depois da árvore testada só documentação mudou. Sem alteração nativa, commit ou
publicação; o contrato integral e as 245 revisões restantes continuam abertos.

## Responsabilidade pelo ciclo de vida dos pacotes observados

Árvore nativa 8021f0c6b7650de2697323f98b0eb6e50fc4904e: 1136 testes sem skips,
gates de índice/completo, scanners e Ruff nos 120 Python alterados passaram.
Fedora 44: 1136 testes/24 skips, HOME portable, launcher, idempotência/rollback
e 31 payloads sem instalar. A árvore c57fe0af372508c18321e75ac37c6d22927f12b9
difere apenas numa linha vazia final de review_metadata.py, removida para passar
a verificação whitespace do índice. Restore 1,1617 s/25,4 MiB e diff
0,0259 s/33,7 MiB. Não há novas dependências.

Os sete testes novos validam a atribuição administrativa limitada, sem instalação,
consulta do host ou eliminação das revisões históricas/configuração/recuperação;
classes antigas e regras condicionais não confirmadas não recebem a política.
A extração mantém capture_inventory.classify_package e os metadados das
observações compatíveis. O validador partilhado mantém a interface de aplicações.
As 14 decisões base/installer e o seu procedimento são consultáveis pelo launcher
global fora do checkout. A consulta RPM nativa foi apenas metadados e não
substitui verificação de integridade, assinatura, intenção ou reconstrução.

Catálogo: 2407 recursos/1974 relações, 239 referências/237 origens distintas,
três variantes portáteis e 245 revisões. Zero relações pendentes/fontes legadas
ou órfãs. Os gestores/desejado/protocolos de recuperação selecionados são
byte-idênticos à árvore anterior; a prova VM boot-arguments mantém-se na árvore
original, sem extrapolar para esta política nem repetir arranques sem necessidade.
Relatórios 0600 em local/package-lifecycle-final-. Depois desta árvore só
resultados documentais foram acrescentados. Sem commits/publicação ou mudanças
persistentes nos pacotes/configuração da estação; o objetivo integral continua aberto.

## Consulta dos runtimes globais e capturas incompletas

Árvore b27e1749a0ec68b7ad0429afa4f50c9f01d25d5a: 1143 testes nativos sem skips,
Fedora 44 com 1143/24 skips, gates/scanners e Ruff nos 121 Python alterados passaram.
HOME portable, launcher, idempotência/rollback e 31 payloads sem instalar também
passaram. Restore 1,1980 s/24,9 MiB e diff 0,0258 s/33,7 MiB. Os 525 links Markdown
locais resolvem. Sem novas dependências ou alterações aos gestores de aplicação.

Os sete testes novos cobrem agrupamento Docker/Podman/libvirt, 47 unidades sem
expansão de endpoints, 23 paths externos, referências de consulta sem presumir
presença, providers/capturas ausentes, validação de metadados/limite de leitura e
CLI live com sintaxe anterior preservada. A primeira tentativa revelou dois erros
de dependência de um pacote apenas observado; a correção deixou a associação à
proveniência quando disponível e conserva símbolos de serviço unknown quando
falta a captura. Não se relaxou a validação de endpoints que não são serviços.

As consultas nativas dos três componentes com --live --origins --check passaram
fora do checkout. Verificam metadados systemd/RPM selecionados, sem chamar runtimes,
sockets de API, reload/restart ou ler workloads. Drift explícito Docker: seis ok,
zero drift/unknown e quatro exclusões; daemon.json/configuração efetiva não foram
comparados. Plano JSON: um comando, execute=false, sem resolução/transação DNF.
A configuração Docker/NVIDIA e o conteúdo libvirt ilegível continuam por rever.

Catálogo: 2410 recursos/2030 relações; cobertura mantém 245 revisões e 239
referências/237 origens distintas/três variantes portáteis. Desejado/observações,
escritores e adaptadores live selecionados são byte-idênticos à árvore anterior.
As provas VM existentes conservam as suas árvores e âmbitos; não houve nova VM.
Relatórios privados 0600 em local/container-host-final-. Após os testes só
resultados documentais mudaram; sem commits/push ou configuração persistente
do anfitrião. A entrega integral continua aberta.

## Parser Docker e compositor NVIDIA nativos sem deployment

Árvore cb32de2305e7c7382f6e3720db699d1a74f10601: 1151 testes nativos sem skips,
Fedora 44 com 1151/24 skips, gates/scanners, Ruff nos 123 Python alterados e
535 links Markdown locais passaram. HOME portable, launcher,
idempotência/rollback e 31 payloads sem instalar mantêm a prova delimitada.
Restore mediano 1,1779 s/25,2 MiB; diff 0,0259 s/33,4 MiB.

Três ensaios nativos separados da suite, pelo launcher fora do checkout:
candidato inválido rejeitado com relatório failed; fixture aceite/preservada;
candidato equivalente ao JSON global revisto aceite. Os dois positivos passaram
composição NVIDIA, preservação de settings/runtimes alheios e idempotência,
com os mesmos hashes de ferramentas. A matriz nativa rejeitou opção desconhecida,
tipo inválido e conflito JSON/flag. O input e o hash do daemon.json ativo mantiveram-se.
Não se iniciaram daemons, acederam APIs/workloads ou expuseram GPUs à sandbox.

Os oito testes novos usam mocks/temporários para fronteiras e fluxo de execução;
a prova das ferramentas reais é o relatório Bubblewrap distinto. Falhas e
interrupções invalidam o sucesso anterior, sem exportar valores de candidatos ou
stderr nativo. Os outputs locais 0600 não são uma transação conjunta: relatório
complete e hash correspondente são necessários antes de usar a cópia composta.

O desejado/manifestos/observações, gestores de aplicação e sandbox existente
selecionados são byte-idênticos à árvore anterior. Catálogo 2410/2030 e 245
revisões mantidos. Não houve nova VM ou instalação de ferramentas; as provas
anteriores preservam os seus âmbitos. Relatórios em local/docker-config-final-.
Depois da árvore testada só documentação mudou; sem commits/push ou alterações
persistentes na configuração da estação. O JSON continua externo e a gestão,
efeitos runtime/GPU e recuperação de workloads permanecem por rever.

## Fonte Docker e proteção de captura — 21-10-2026

O [ADR 0018](adr/0018-docker-daemon-source.md) prepara daemon.json completo no
mesmo gestor system, opt-in e sem ações de serviço. Onze testes novos cobrem
JSON/tamanho/namespace, falhas antes de backups, captura excluída antes de ler,
plan/preview, idempotência, backup 0600, rollback, interrupção e conflito kept.
Passaram 1162 testes nativos sem skips, Fedora 44 com 1162/24 skips, gates/scanners
e Ruff nos 124 Python alterados. O contentor construiu 32 payloads sem os aplicar,
além do restauro portable/launcher/idempotência/rollback.

Quatro desses testes foram também executados com o parser/Bubblewrap nativos,
cinco chamadas, conservando apenas systemctl/restorecon simulados e UID/GID da
conta numa raiz temporária. Rejeições nativas de opção/tipo e aceitação da fonte
foram confirmadas separadamente. Não é prova de aplicação privilegiada, SELinux,
boot, daemon, GPU ou workloads. Bytes, modo e dono nativos coincidem com a fonte;
o plano mostra OK sem ações. A formatação do candidato composto revisto foi
conservada para evitar drift artificial; não se reescreveu o alvo ativo.

O launcher global fora do checkout passou inspect/paths/plan e drift selecionado:
sete ok, zero drift/unknown e quatro exclusões de âmbito. Sem --system-group
explícito, o alvo opt-in aparece excluded. O hash ativo manteve-se igual.
Restore mediano 1,4087 s/25,2 MiB; diff 0,0264 s/33,5 MiB. Relatórios privados
local/docker-daemon-final-. As suites usam a árvore com código/fontes
13b5e2995b3722720822ff2f00f8f458eb2de1bf; depois só documentação de resultados/uso mudou.
Nenhum pacote, configuração nativa ou workload foi alterado; commits/publicação suspensos.

## Integração HOME seletiva e autostart privado — 21-10-2026

A transação HOME nativa atualizou apenas desktop-doctor, atalhos e o contexto
sysworkspace. O diff revisto limita-se à classificação dos wrappers declarados,
ao destino canónico de cheatsheets DMS e aos paths por domínio no contexto.
Os três alvos coincidem depois com as fontes/modos; o plano é idempotente e o
preflight rollback schema=3 valida os três registos e backups. Não se executou
rollback, reload, IPC ou ação de sessão. Fora do checkout, desktop-doctor --help
e atalhos --verificar passaram: 147 atalhos, zero problemas. Isto não prova UI.

Atuin/OpenLogi deram zero alterações no plano das folhas TOML; os hashes nativos
mantiveram-se. A consulta Docker confirmou o caminho default e ausência de flags
sobrepostas aos quatro campos, sem publicar argv/ambiente. Cinco configs de
containers coincidem com os metadados SHA-256/modo/dono RPM. O config NVIDIA,
sem proprietário RPM direto, coincide byte a byte com o default gerado em sandbox;
o script RPM documenta a criação inicial. Não se provaram origem histórica,
configuração carregada, hardware/GPU ou workloads. Os defaults ficam nos gestores nativos.

O [ADR 0019](adr/0019-private-autostart-seed.md) move o autostart genérico
KeePassXC para seed sem mudar bytes, preservando seleção privada existente.
Cinco testes novos cobrem criação/rollback, idempotência, preservação/captura,
conflito, links/FIFO e catálogo sem falsa intenção. Passaram 1167 testes nativos
sem skips, Fedora 44 com 1167/24 skips, gates/scanners e Ruff nos 125 Python
alterados. O contentor passou HOME portable/launcher/idempotência/rollback e
32 payloads sem aplicação. O plano nativo preservou o autostart com hash igual;
CLI inspect/drift confirma bootstrap apenas, sem prova de login ou autenticação.

Restore mediano 1,3433 s/24,8 MiB; diff 0,0347 s/33,4 MiB. Árvore de código/fontes
ensaiada: 2c9b0cf8980062e3a1948ad20f69bd59d6d096af; depois só documentação de
resultados mudou. Relatórios privados local/host-responsibility-final-,
local/host-query-adoption.json e local/private-autostart-native-plan.json.
O plano HOME completo mantém 19 alterações não aplicadas. Nenhuma configuração
crítica foi alterada; commits/publicação continuam suspensos.

## Outputs Neovim e fronteira Coucou — 21-10-2026

A árvore 940d1f595bd3765d0a43ad4f3749a594f48facbd passou 1169 testes nativos
sem skips, Fedora 44 com 1169/24 skips, gates/scanners e Ruff nos 125 Python
alterados. O contentor passou HOME portable, launcher, idempotência/rollback e
32 payloads sem aplicação. Restore mediano 1,4167 s/25,4 MiB; diff
0,0288 s/33,4 MiB. Depois só documentação de resultados mudou.

O generator DMS/Matugen real escreveu seis outputs no Bubblewrap, incluindo os
dois temas Neovim. Canários distinguem escrita real de um template constante igual
ao seed. Reaplicação preservou a geração, rollback normal recusou-a e force foi
usado apenas no fixture descartável. Os dois testes novos cobrem geração ausente,
preservação/captura dos outputs e as relações de catálogo; o teste positivo também
aceita um bridge constante igual ao seed. Não se executou Neovim nem IPC/watchers.

O plano nativo dos dois temas deu zero alterações, com hashes inalterados.
paths/dependencies pelo launcher fora do checkout localizam seeds e escritor;
catálogo 2412/2036, 240 referências/238 origens, três variantes e 246 revisões
permanecem separados de prova integral. A incompatibilidade do caminho de settings
no template instalado continua explícita no ADR 0014. Coucou/Mochi foram excluídos
desta reconciliação por instrução do utilizador, sem alterações no projeto ou
ficheiros ativos. Relatórios privados local/neovim-seed-final-, sem commits ou
publicação e sem aplicação de configurações na estação.

## Perfil authselect e recuperação dos inputs — 21-10-2026

O cenário authentication passou três arranques/dois reboots na árvore
86909684a7c644089272954baae084b4dbf8460c, com authselect 1.7.1-1.fc44 e SELinux
enforcing. Preview não alterou outputs; o gestor aplicou quatro inputs, validou
sudoers/labels e foi idempotente. O backup authselect repôs seleção/outputs antes
do rollback dos inputs. Uma segunda escrita interrompida antes da ativação
bloqueou novo trabalho e foi recuperada após reboot, com labels default válidas.
Templates vendor permaneceram iguais; não houve inscrição, token ou login real.
A imagem não tem pam_u2f.so: SSH efémero/NOPASSWD não provam passwords ou YubiKey.

O controlador terminou, QEMU foi confirmado parado, credenciais temporárias foram
removidas e a imagem base conservou o hash. Relatório
local/authentication-final-vm-report.json; o ensaio inicial também passou, com
fonte/âmbito próprios. O host teve apenas consultas authselect de leitura e três
inputs públicos coincidentes, sem ler sudoers protegido ou inscrições privadas.

Árvore 44caa919f1760af35419254cbd7cb7c0c213a333: 1173 testes locais sem skips,
Fedora 44 com 1173/24 skips, gates/scanners e Ruff nos 127 Python alterados passaram.
Só COVERAGE/DELIVERY diferem da árvore VM, e depois apenas documentação de
resultados mudou. O contentor confirmou HOME/launcher/idempotência/rollback e
32 payloads sem aplicação. Restore mediano 1,3217 s/24,8 MiB; diff
0,0259 s/33,8 MiB. Quatro testes novos cobrem guardas, payload restrito, controlos
renderizados/negativos e preview exclusivo da VM. Catálogo 2412/2040; as 246
revisões continuam abertas. Provas privadas local/authentication-final-.
Sem instalações ou mudanças de autenticação no anfitrião; commits/publicação suspensos.

## Observação SSH sem falso sucesso — 21-10-2026

Árvore 4fedcbf72ab586cd45a4f30e16bf981fb86c6eef: 1178 testes locais sem skips,
Fedora 44 com 1178/25 skips, gates/scanners e Ruff nos 129 Python alterados passaram.
O skip adicional é o ensaio OpenSSH/Bubblewrap ausente na imagem mínima.
HOME portable/launcher/idempotência/rollback e 32 payloads sem aplicar passaram.
Restore mediano 1,6548 s/24,8 MiB; diff 0,0424 s/33,1 MiB. Depois só documentação
de resultados mudou. Relatórios privados local/ssh-policy-final-.

Cinco testes novos cobrem campos privados, seleção vazia/ambígua/excessiva,
indisponibilidade nos dois auditores, preservação de publicação e caminhos externos.
O caso nativo usa passwd sintético e chave efémera dentro do sandbox; -G e -T/-C
mostram o efeito de Match User sem abrir servidor ou ler chaves reais. Multi-Port
válido é recusado pelo schema escalar, sem o classificar como configuração inválida.
O launcher fora do checkout passou inspect --live --origins e paths com quatro
localizações sem source. Catálogo 2412/2041 e 246 revisões mantêm os seus âmbitos.

A leitura SSH protegida continuou indisponível e não substituiu a baseline de
20-10. As quatro consultas pkcheck devolveram erro de chamador não confiável para
detalhes, não uma decisão de autorização dos casos. Não houve agente, ação de
unidade ou revogação de cache. Fontes desejadas/observações publicadas, políticas
críticas e dependências permaneceram inalteradas; commits/publicação suspensos.

## Estado local e frontend de diagnóstico — 21-10-2026

O lote nativo autorizado passou nas cinco sondas com o frontend Seahorse explícito.
O programa root fixo manteve exatamente o mesmo texto e comandos. Os campos
publicáveis coincidiram com os de 20-10; só captured_at mudou na observação Git.
Seahorse 47.0.1-6.fc44 fornece o frontend instalado. O fallback opcional sem
SUDO_ASKPASS foi testado com mocks: respeita valor explícito, frontend ausente e
ambiente global; a captura não interativa nunca escolhe frontend. Não se provocou
um segundo diálogo só para repetir a autenticação.

Quatro políticas revistas para arkrc/okularrc/okularpartrc/Yubico fecham apenas
responsabilidade administrativa. Não houve leitura de preferências, recentes ou
inscrições, novo alvo de deployment ou alteração de pacote. O domínio deriva da
aplicação só no fallback não revisto; o domínio de um subconjunto HOME e a classe
SENSITIVE são preservados. Testes confirmam seleção sem app/pacotes, recuperação
da revisão ao retirar a política e ausência de leitura HOME.

Árvore 3428df33476803f95f903f58393bb939f57d7665: 1182 testes locais sem skips,
Fedora 44 com 1182/25 skips, gates/scanners e Ruff nos 131 Python alterados passaram.
HOME portable/launcher/idempotência/rollback e 32 payloads sem aplicação passaram.
Restore mediano 1,4635 s/25,0 MiB; diff 0,0262 s/33,8 MiB. Depois só documentação
de resultados mudou. Catálogo 2412/2045; fila 242, incluindo 83 configurações,
66 pacotes, 41 unidades e 52 executáveis. Há 30 políticas/28 nomes observados,
sem fonte órfã/legada ou relação não resolvida. Provas privadas
local/local-state-review-final- e local/security-authenticated-seahorse-refresh.json.
Sem aplicação de configurações da estação, mudanças em fatores ou commits/publicação.

## Paletas GTK com um único escritor — 21-10-2026

Árvore 993e70a8ca7672eec53c29b65acf45b134c0e0b3: 1186 testes locais sem skips,
Fedora 44 com 1186/25 skips, gates/scanners e Ruff nos 133 Python alterados passaram.
HOME portable/launcher/idempotência/rollback e 32 payloads sem aplicação passaram.
Restore mediano 1,4138 s/24,8 MiB; diff 0,0263 s/33,8 MiB. A primeira execução
detetou duas contagens de fontes partilhadas desatualizadas; os testes passaram
a verificar os grupos intencionais e a referência única de proveniência.
Depois desta árvore só documentação de resultados mudou.

O seed GTK3 mudou sem alteração de bytes para domains/desktop/seeds/gtk e serve
também o novo destino GTK4, antes do seu import persistente. Ambos são create-only,
sem captura; DMS/Matugen conserva a geração. O ensaio nativo isolado criou nove
seeds e o import, gerou oito outputs nos modos dark/light, passou seis cargas CSS
GTK3/GTK4 e recusou o import GTK4 sem paleta. Reaplicação preservou a geração,
rollback normal recusou-a e force só restaurou a ausência no fixture.
As fontes do ensaio executado na árvore 55232204509d47aa175376c8c2ab5fe589ecdc2c
coincidem por SHA256 com a árvore final: a diferença é apenas um teste de coverage.
Não se provaram renderização, sessão gráfica, execução Neovim ou geração do cursor.

O plano dos três alvos GTK nativos deu zero alterações e hashes inalterados.
Nos mapeamentos literais CONFIG_DIR dos configs Matugen instalados não restam
outputs declarados com política replace; isso não cobre todos os escritores ou
configurações da sessão. Catálogo 2413/2052, 241 referências/238 origens e fila 242
mantêm os seus âmbitos. Provas privadas local/gtk-seed-final- e
local/gtk-seed-native-plan.json. Sem aplicação na estação, alterações Coucou,
novas dependências, commits ou publicação.

## Preservação da conta nos runtimes — 21-10-2026

Árvore c3ebdd8126871d1902fc719cfa98507e7316a5fd: 1186 testes locais sem skips,
Fedora 44 com 1186/25 skips, gates/scanners e Ruff nos 133 Python alterados passaram.
HOME portable/launcher/idempotência/rollback e 32 payloads sem aplicação passaram.
Restore mediano 1,4045 s/25,5 MiB; diff 0,0264 s/33,3 MiB. Depois só documentação
de resultados mudou. Os testes existentes foram alargados às quatro políticas:
ausência de leituras HOME/processos, seleção sem aplicação/pacotes, classes e
gestores anteriores preservados e remoção da política a reabrir só essas revisões.

O launcher global, a partir de /tmp, passou inspect dos quatro namespaces,
paths e dependencies. Nenhum novo alvo, requisito ou writer foi criado. lstat
de oito caminhos fixos e quatro consultas RPM sustentam apenas os metadados
descritos em HOST; não houve listagem/conteúdo privado ou API. repoquery cacheonly
encontrou candidatos para os dez pacotes dos grupos, sem download, refresh ou
resolução de transação. Não prova disponibilidade remota ou reconstrução.

Catálogo 2413/2056, 241 referências/238 origens; 34 políticas/32 nomes observados,
fila 238, incluindo 79 configurações. Provas privadas local/container-account-final-,
local/container-account-native-metadata.json e local/container-groups-cached-availability.json.
Dados dos workloads e recuperação privada permanecem externos. Sem aplicação
de configurações, novas dependências, alterações Coucou ou commits/publicação.

## Leitura limitada da regra Polkit — 21-10-2026

A autenticação local permitiu ler só hash/owner/mode/contexto da regra própria,
com tamanho limitado, pais root sem escrita de terceiros e sem symlink final.
Os bytes coincidem com system.wanted, não com o template @USER@ literal;
root:root 0644 também coincide. A consulta default SELinux com modo file confirma
etc_t/role/range, mas user é unconfined_u em vez de system_u. Não se alterou label
ou ficheiro, nem se concluiu conformidade completa ou comportamento do daemon.

O wrapper sudo -n das quatro consultas de decisão não devolveu relatório; nenhum
caso foi classificado como autorização/recusa. Não se executou serviço ou regra
como teste de acesso. Provas privadas local/netmap-polkit-authenticated-hash-comparison.json
e local/netmap-polkit-trusted-decisions.json. São diagnósticos, não nova funcionalidade:
a árvore de código/manifestos continua c3ebdd8126871d1902fc719cfa98507e7316a5fd e os
ensaios anteriores conservam os seus âmbitos. Depois só documentação mudou.

## Contas locais e decisões Polkit — 22-10-2026

Árvore 5706d2d0d4487b53153cb8efdd67b6a4d05d75d0: 1192 testes locais sem skips,
Fedora 44 com 1192/25 skips, gates/scanners e Ruff nos 135 Python alterados passaram.
HOME portable/launcher/idempotência/rollback e 32 payloads sem aplicação passaram.
Restore mediano 1,3876 s/25,3 MiB; diff 0,0279 s/33,8 MiB. Depois só documentação
de resultados mudou. Não houve alterações de dependências, journals ou gestores
de deployment. Provas privadas local/accounts-final-.

Seis testes novos cobrem omissão de campos privados, pertenças persistentes versus
grupos do processo, seleção de ranges por nome/UID, UID ambíguo, ausência/vazio/
indisponibilidade, ficheiro não regular/symlink/oversize e catálogo externo sem
deployment. A sonda nativa passou e quatro hashes de implementação coincidem
com a árvore ensaiada. inspect/paths/audit accounts passaram pelo launcher a partir
de /tmp. Backend NSS/subid, overlaps globais, login, criação de contas e recuperação
de identidades/dados não são provados pelo parser ou por esse resultado.

O lote Polkit corrigido produziu 0/0/2/2 para quatro pedidos fixos, com chamador
root e sujeito UID 1000 numa sessão Wayland local ativa. logind ligou PID ao
objeto/ID da sessão; start-time/UID e metadados da sessão conservaram-se. Os dois
primeiros foram autorizados, os outros exigem autenticação/agente/interação;
não houve ações de unidade, interação pkcheck, novo agente ou revogação de caches.
O lote --details anterior devolveu 126 e ficou separado, sem decisões inferidas.
Provas local/netmap-polkit-authenticated-decisions.json e
local/netmap-polkit-authenticated-decisions-invalid-options.json. Não se atribui
cada decisão exclusivamente à regra própria nem se cobrem outros sujeitos.

Catálogo 2414/2056; 241 referências/238 origens, três variantes e 238 revisões
continuam separados da entrega integral. Sem aplicação na estação, mudança de
privilégios ou identidades, reconciliação Coucou ou commits/publicação.

## Recuperação de identidade sintética — 22-10-2026

A árvore 2e502a1f4d99649c5d10ac9c9481277efdc68118 passou o cenário VM accounts,
três arranques/dois reboots e zero cortes forçados, com SELinux enforcing. O plano
não escreveu; ferramentas nativas criaram conta bloqueada/nologin, grupos e subids.
setpriv, sem capabilities, confirmou leitura efetiva conforme a pertença/ACL.
Remover a identidade preservou dados/IDs/ACL/xattr/contexto; uma colisão GID foi
recusada antes das escritas. A recuperação interrompida após recriar grupos/UID
completou memberships/subids após reboot e foi idempotente. As identidades de
controlo conservaram-se; a limpeza removeu só as fixtures ativas/dados próprios.
Não houve export de shadow, autenticação/login real ou migração de workloads.

Run 8afb1b3dea934bdeb67b158f5a4fc550: QEMU confirmado parado, imagem base inalterada
e chaves/seed locais efémeros removidos. Prova privada
local/account-recovery-final-vm-report.json. Backups e logs das ferramentas
nativas permanecem no overlay privado; isto não é rollback de todos os efeitos
de uma conta nem ensaio de power loss, outros IDs, NSS remoto ou fatores reais.

O ensaio inicial c21300dff2861d00a630c7826fb8d5774d405a33 falhou ao tentar usar o
leitor HOME, que corretamente recusa ficheiros de outro UID. A proteção de produção
ficou intacta; o fixture passou a ler apenas os seus dois ficheiros regulares,
com limite/nofollow e três xattrs opacos. A primeira execução também arrancou
antes de se confirmar a falha do gate por um argumento --key classificado como
generic-api-key. A forma nativa -K passou sem exceções do scanner; o gate passou
antes da execução corrigida. O QEMU inicial foi confirmado parado e as suas
chaves/seed eliminados, mantendo overlay e evidência de falha.

Passaram 1198 testes nativos sem skips, Fedora 44 com 1198/25 skips e os scanners.
Restore mediano 1,4940 s/25,0 MiB; diff 0,0291 s/33,8 MiB. Seis testes novos cobrem
recusa do host, preview/CLI sem execução, receita idempotente/conflitos, queda de
capabilities e leitura limitada sem symlinks. O contentor passou HOME/launcher/
idempotência/rollback e 32 payloads sem aplicação. Depois da árvore ensaiada só
documentação de resultados mudou. Sem alterações de configuração na estação,
dependências novas, reconciliação Coucou, commits ou publicação.

## Candidato do runtime global Ollama — 22-10-2026

A árvore 6c328168a3c0c5a1718156f71af933c2121dcdd6 passou os gates do índice e
completo, scanners, 1208 testes nativos sem skips e Fedora 44 com 1208/25 skips.
Ruff passou nos 140 ficheiros Python alterados e 622 links Markdown locais
existiam; âncoras/URLs externas não estão incluídas nessa contagem. Restore
mediano 1,5078 s/25,3 MiB; diff 0,0277 s/33,7 MiB. O contentor passou HOME,
idempotência, rollback, launcher e 32 payloads sem os aplicar ao sistema.

Dez testes novos cobrem snapshots privados fixados por hash/tamanho, symlinks/FIFO,
membro regular único, digest do membro, isolamento/limites/falha, contrato fechado,
CLI/alias e registo obrigatório. Confirmam também ausência de novos recursos de
deployment ou revisões fechadas. Os testes RPM anteriores passaram com o leitor
de snapshots partilhado; o contrato user-prefix conserva o comportamento anterior.

O comando prepare pelo launcher verificou o arquivo oficial e um membro regular
com tar/zstd em Bubblewrap. Cinco arquivos sintéticos reais aceitaram o regular e
recusaram duplicado, symlink, hardlink e ausente, sem extração no filesystem. O
hash nativo coincidiu e permaneceu inalterado. A consulta --version anterior foi
isolada; não se executou o alvo extraído ou instalador, contactou daemon/API, leu
modelos, validou bibliotecas/GPU ou provou reconstrução integral. Provas privadas
local/ollama-release-review/, local/ollama-final-fedora-report.json e logs homónimos.
Depois desta árvore só documentação de resultados mudou. Sem novos requisitos,
aplicação na estação, reconciliação Coucou, commits ou publicação.

## Serviço base Ollama — 22-10-2026

A árvore a5e7940ecd79964c54b798fdd9fb49251661abd4 passou gates do índice/completo,
scanners e 1219 testes nativos sem skips; Fedora 44 passou 1219/25 skips, HOME,
idempotência, rollback, launcher e 33 payloads construídos sem instalação. Ruff
passou nos 141 ficheiros Python alterados. Restore mediano 1,4096 s/24,7 MiB;
diff 0,0296 s/33,5 MiB. Provas privadas local/ollama-service-final-.
Depois desta árvore só documentação de resultados mudou.

Onze testes novos cobrem contrato opt-in, validação privada antes de destinos,
rejeição/indisponibilidade/timeout, limites e caminhos, metadata desconhecida,
plan versus dry-run, captura proibida, backup/idempotência/rollback, recover após
interrupção, edições posteriores, catálogo sem adoção de ativação e payload legado.
Os journals e locks mantêm os contratos/caminhos anteriores. O grupo pode fazer
daemon-reload ao mudar o ficheiro; não inicia/reinicia/ativa o Ollama.
[Decisão e fronteiras](adr/0020-ollama-base-service.md).

O parser nativo em Bubblewrap aceitou a fonte e um candidato genérico válido, e
recusou ausência de ExecStart/binário e diretiva desconhecida. O plano nativo
passou com um UPDATE; o hash instalado ficou inalterado. inspect/paths Ollama e
paths AI Local passaram pelo launcher a partir de /tmp. O resultado localiza o
serviço preparado e mantém 90-ai-local.conf externo, sem executar projetos.

O primeiro ensaio da árvore 1f5c90fa49c1db02f487b21f05050407c1771421 falhou em
uma expectativa antiga: paths AI Local mostrava apenas o override. O teste foi
atualizado para também exigir a fonte base opt-in/capture=false; os restantes
limites externos foram mantidos. Os relatórios iniciais estão preservados em
local/ollama-service-initial-. Os testes focados e o gate passaram antes da
repetição corrigida. Não se alterou o motor de seleção para esconder a nova fonte.

A listagem tar do prefixo público lib/ollama, após snapshot/hash do arquivo fixado,
identificou 18 ficheiros regulares (3721086088 bytes), nove symlinks e três diretórios.
Os 30 caminhos nativos esperados eram root:root e coincidiam em tipo, tamanho dos
regulares e destinos dos symlinks. Só lstat/readlink desses nomes foram usados;
não houve leitura dos bytes nativos, enumeração recursiva, extração ou leitura
de modelos. Presença/metadados não provam integridade, origem ou segurança do
bundle. Prova privada local/ollama-release-review/library-metadata-review.json.

Sem configuração aplicada na estação, chamada sudo, ações nativas de serviço,
instalação de dependências, alterações Coucou/workloads, commits ou publicação.
O runtime completo, conta, bibliotecas/GPU e ambiente efetivo continuam fora da prova.

## Bundle completo Ollama — 22-10-2026

A árvore d21b375fdf4c6edde0a49bfdef4d6c4843b7e887 passou gates/scanners, 1230
testes nativos sem skips e Fedora 44 com 1230/25 skips; o default manteve HOME,
launcher, idempotência/rollback e 33 payloads sem aplicação. Restore mediano
1,4434 s/25,4 MiB; diff 0,0276 s/33,6 MiB. A execução adicional ollama-bundle usou
a mesma árvore/imagem e o arquivo público fixado, com snapshot/hash no host e guest.
Depois desta árvore só documentação de resultados mudou.

O cenário copiou o artefacto separadamente do índice, sem mounts da estação, e
conservou UID1000/capabilities removidas/rede desligada. Usou overlay privado
gravável para o payload de 3766030056 bytes, sem mudar o default read-only.
A listagem validou footprint, nomes, modos/tipos, pais e cadeias acíclicas de links
irmãos; tar extraiu só no prefixo vazio. Todos os 19 regulares e nove links foram
conferidos após staging/publicação/recuperação. O cliente declarou a versão fixada,
sem daemon no guest ou contacto com API do host. A preparação idêntica coincidiu,
e as duas fronteiras de recuperação manual repuseram hashes e inode da geração
original. O contentor exato foi confirmado ausente. Prova privada
local/ollama-bundle-final-official-report.json; não é um instalador do anfitrião.

Onze testes novos cobrem recusa de ROOT/UID/HOME indevidos, footprint/escapes/
duplicados/privilégios, ancestrais e ciclos de links, fixtures reais tar/cp/mv,
entrada inválida antes do parser, inventory sem extras/symlinks seguidos, isolamento
OCI, preview/CLI e relatório inválido que anula sucesso e limpa só o ID próprio.
A sonda de versão segue versionHandler upstream: exige o aviso do cliente fixado
e recusa versão diferente, erro, duplicado e resposta apenas do servidor.

As primeiras execuções foram preservadas: a suite Fedora expôs uma fixture que
assumia estar sempre fora de /workspace; o teste passou a simular contextos
ROOT/UID/HOME inválidos independentemente do ambiente. O primeiro arquivo oficial
foi recusado antes de extrair porque contém cadeias de symlinks; o contrato agora
permite apenas irmãos acíclicos terminados em regular. A segunda execução passou
extração/hashes mas recusou a saída --version por uma suposição errada do teste.
O formato foi confirmado no código upstream fixado e testado antes da repetição
final. Relatórios local/ollama-bundle-initial- e local/ollama-bundle-chain-official-report.json.
As recusas não tiveram efeitos no host; cada contentor foi removido.

A comparação nativa posterior dos nomes do inventário público encontrou os mesmos
19 hashes e nove destinos de symlink; todos root:root, modos regulares iguais.
Quatro diretórios de bibliotecas declarados/implícitos foram listados um nível
por descritores nofollow, sem extras. Não se fez walk de /usr/local, HOME ou
projetos, nem se leram modelos/credenciais. Prova privada
local/ollama-bundle-native-hash-comparison.json. As leituras por ficheiro não são
um snapshot atómico global ou atribuição de instalador histórico.

Ficam fora da prova: nova release, recuperação após power loss/reboot, ownership
root/SELinux/ACL privilegiados, conta, serviço/listeners efetivos, GPU/inferência
e modelos/dados. Sem adoção nativa, novos requisitos globais, alterações Coucou,
commits ou publicação; o objetivo integral continua aberto.

## Estado local e consulta de ferramentas globais — 22-10-2026

A árvore a6c87792e470e8940a16f9a542d4f846564b41ed passou gates/scanners, 1233
testes nativos sem skips e Fedora 44 com 1233/25 skips. O contentor manteve HOME,
launcher, idempotência/rollback e 33 payloads sem os aplicar. Ruff passou nos 144
ficheiros Python alterados e 646 links locais Markdown existiam; âncoras/URLs não
são verificadas nessa contagem. Restore mediano 1,5849 s/24,7 MiB; diff
0,0267 s/33,6 MiB. Depois só documentação de resultados mudou. Provas privadas
local/private-tool-state-final-. Os ensaios Ollama/VM anteriores mantêm as suas
árvores e âmbitos; não foram repetidos por esta alteração de consultas/políticas.

Três testes novos verificam que só as revisões dos namespaces Semgrep/Poetry/Bruno
fecham, sem alterar classificações publicadas ou o conjunto declarativo; tooling
conserva Semgrep. Verificam paths relativos sem resolução de HOME/deployment,
filtragem por domínio, subconjuntos INI e membros inalterados. A ausência da
observação não cria recursos nem afirma presença; os campos publicados ficam null.
Queries reais pelo launcher a partir de /tmp passaram para os três componentes.

A fonte única das 37 políticas continua em applications.json; o catálogo deriva
a lista validada e paths acrescenta application_local_locations. Os campos
resources/external_locations, seleção, plan/apply/capture conservam os contratos.
As três aplicações têm packages/targets vazios; o componente Semgrep referencia
apenas a declaração uv existente. Preservação do namespace não prova instalação,
conteúdo, path efetivo ou histórico do escritor. A fila é agora 235: 76 configurações,
66 pacotes, 41 unidades e 52 nomes, mais uma ambiguidade RPM separada.

A revisão nativa foi só lstat dos três nomes .config, sem enumeração, resolução de
symlinks, leitura de settings/auth/stores ou execução das aplicações. As fontes
primárias documentam os contratos; não foram usados tokens, sessões, coleções ou
ambientes dos projetos como fixture. Não houve alterações na máquina, dependências
novas, reconciliação Coucou, commits ou publicação.

## Consulta RPM e instalação seletiva de perfis — 22-10-2026

A árvore 1d28c1c758c9724e2da514afd1d85a34119185ce passou gates/scanners e 1241
testes nativos sem skips. O Fedora 44 isolado passou 1241 testes/25 skips, HOME,
launcher fora do checkout, idempotência/rollback e construção dos 33 payloads,
sem aplicação desses payloads. Ruff passou nos 146 ficheiros Python alterados.
Restore mediano 1,7385 s/25,1 MiB; diff 0,0323 s/33,3 MiB. Depois desta árvore
mudou documentação de resultados/estado e foi retirada uma linha vazia final de
package_metadata.py, com AST idêntica. Provas privadas
local/package-metadata-final-. As provas VM/Ollama anteriores conservam as suas
árvores e âmbitos, sem repetição por uma alteração de consulta de metadados.

Oito testes novos cobrem aliases Python anteriores, todas as versões/arquiteturas,
razões desconhecidas, sanitização de repositórios, pseudo-registos gpg-pubkey,
conflitos e malformação, ausências sem inferir instalação, hashes da fonte,
symlinks/FIFO/limites e consultas sem comandos nativos ou adoção de requisitos.
Quatro consultas reais pelo launcher a partir de /tmp passaram. O catálogo
mantém 2425 recursos/2072 relações e 235 revisões; o campo published_rpm deriva
apenas do TSV existente, com data desconhecida explicitada.

A consulta DNF cacheonly dos 66 nomes pendentes deu 78 registos, com 39 User/39
External User. As razões coincidem, mas um pacote tem versão/repositório atualizados:
protonvpn-stable-release 1.0.5-1/noarch contra 1.0.4-1/noarch publicado. Não se
reescreveu a captura nem se transformou a atualização em drift desejado.
[Contrato e distinções](../domains/packages/OBSERVED.md#metadados-publicados-na-consulta).

A autorização de continuação permitiu instalar separadamente as duas fontes
perfil/perfil-sessao já incluídas na mesma árvore testada. O parser systemd user
nativo passou antes da cópia. A transação HOME schema=3 ficou applied com dois
registos done; hashes/modos coincidem com as fontes, plano posterior zero e
preflight rollback de ambos os alvos/metadados passou. Unidade runtime, invocação,
timestamps e perfil ACPI ficaram iguais nas leituras antes/depois. NeedDaemonReload
passou a yes, sem recarga do gestor, execução do helper ou IPC. Prova privada
local/session-profile-adoption-final.json; [âmbito e recuperação](../domains/hardware/PROFILES.md#instalação-seletiva-de-22-10-2026).
Não é prova dos efeitos completos de energia, DND/inibição ou início de sessão.
Sem outras configurações nativas, dependências, mudanças Coucou/projetos, commits
ou publicação; o objetivo integral e os restantes critérios continuam abertos.

## Bootstrap transacional de repositórios — 22-10-2026

A árvore 2df042b921e4299265c7c9fbd41041f4ddf5d3ba passou gates/scanners, 1260
testes nativos sem skips e Fedora 44 com 1260/25 skips. O contentor manteve HOME,
launcher, idempotência/rollback e construção dos 33 payloads sem aplicação.
Ruff passou nos 148 ficheiros Python alterados. Restore mediano 2,0157 s/24,6 MiB;
diff 0,0480 s/33,8 MiB. Depois só documentação de resultados mudou. Provas privadas
local/repository-bootstrap-final-. Não se repetiram as VMs históricas por esta
etapa; o novo protocolo ainda precisa da prova privilegiada/reboot própria.

Dezanove testes novos exercitam o adaptador e o motor root em raízes temporárias:
limites/tipos/paths, conflitos globais antes de backups, revalidação, publicação
exclusiva, falha de contexto, idempotência, rollback e compatibilidade version=2.
Uma criação concorrente com bytes iguais ou uma substituição posterior não são
reclamadas nem removidas, mesmo com force. Dois processos reais terminados com
os._exit antes/depois do hardlink deixam staging/journal, recuperados pelo mesmo
motor sem cleanup do processo original. São falhas de processo, sem simular
durabilidade sob power loss ou provar atributos root/SELinux reais.

Os testes mantêm flags/APIs de packages e cobrem a interrupção do fluxo antes de
downloads/DNF, ficheiro temporário privado e limpeza em falha. Plan/Catálogo
mostram create-or-verify e motor system; duas consultas pelo launcher a partir de
/tmp passaram. Os casos iniciais expuseram nomes COPR com dois-pontos e referências
partilhadas por grupos: o contrato aceita esses nomes Linux e deduplica a mesma
fonte, mantendo recusas de destinos inseguros ou contraditórios.

No Fedora ativo, só se consultaram metadados RPM e o hash do ficheiro Proton já
declarado. O hash nativo, registo RPM e Git coincidiram. O preflight do novo motor
passou em leitura para esse único alvo, sem lock, journal, publicação ou DNF; não
prova permissões futuras de escrita. Provas privadas
local/proton-repository-provider-review.json e local/repository-bootstrap-native-preflight.json.
Não houve aplicação de repositórios/chaves na estação, alterações Coucou/projetos,
novas dependências, commits ou publicação. O catálogo mantém 2425 recursos/2072
relações, 243 referências/240 fontes e três variantes; as 235 revisões continuam
abertas. [Operação e limites](../domains/packages/REPOSITORIES.md).

## Repos/chaves em VM e aliases públicos — 22-10-2026

A fonte 3e4ad5056260252a5d444e453dcfcbd28e61ca0e passou 1275 testes nativos
sem skips, Fedora 44 com 1275/25 skips e scanners. A VM package-repositories
passou três boots/dois reboots, com root/SELinux, os 12 ficheiros reais e
recuperação version=3. O preflight nativo compara dez regulares e dois aliases
RPM Fusion, sem alterações. [Resultados, recuperação e limites](../domains/packages/VALIDATION.md).
Os restantes critérios do sistema integral, DNF/scriptlets e power loss deste
protocolo continuam separados; commits/publicação permanecem suspensos.

## FAB global e seleção portátil uv — 22-10-2026

A fonte 295e4933a0ed839ce23e5e6cf6b78ff7114b6da1 passou 1290 testes nativos
sem skips e Fedora 44 com 1290/25 skips, restauro HOME/idempotência/rollback,
checkout arbitrário e os mesmos 33 payloads construídos sem aplicação system.
O gate de segurança passou; Ruff completo passou nos 154 Python alterados.
Benchmark: restauro 1,2298 s/25,0 MiB; diff 0,0256 s/33,4 MiB.

Quinze testes novos cobrem o contrato FAB parcial e a seleção uv/Python; os testes
de migração conservam os hashes históricos e registam a adição revista. O primeiro
ensaio completo detetou a ausência desse registo; a correção foi validada nas duas
suites. No anfitrião, plano HOME zero, drift dos dois recursos ok e consulta fab
por metadados, sem executar a app, instalar ferramentas ou ler autenticação/cache.
[Operação e limites](../domains/development/FABRIC-CLI.md).

O catálogo tem agora 2429 recursos/2075 relações, 244 referências/241 fontes e
três variantes. As 38 políticas locais não criam uma observação FAB retroativa;
as 235 revisões de responsabilidade permanecem. O outro checkout conservou os
seis staged e a preferência pública foi transportada sem alterar bytes. Não houve
mudanças nativas FAB/uv, Coucou/projetos, commits ou publicação. Relatórios privados
local/fabric-cli-native-validation.json, local/fabric-cli-full-native.log e
local/fabric-cli-final-fedora-report.json. Não prova reinstalação uv, autenticação,
backend MSAL, cloud Fabric ou reconstrução integral do Fedora.

## Opções DNF por libdnf5 e migração da fonte — 22-10-2026

A fonte 9737f83241c11f8ecc7a6aa637c10a7ae1a774da passou 1302 testes nativos
sem skips, Fedora 44 com 1302/26 skips e scanners. A consulta real libdnf5 passou
no anfitrião em sandbox com inputs temporários, não no contentor sem o suporte
necessário. Ruff completo: 157 Python alterados; restauro 1,2294 s/25,3 MiB e
diff 0,0256 s/33,8 MiB. Os 12 testes novos cobrem as leituras e o contrato de
políticas; as provas VM anteriores mantêm o âmbito e fontes então verificados.

A única fonte do override passou fisicamente de networking para packages,
preservando bytes/path/modo/grupo e payload de recuperação. A consulta central
e audit resolvem opções pela biblioteca oficial, sem implementar precedência.
Drift verifica os padrões próprios e bypass; padrões adicionais são informativos,
ausência de repo não cria instalação desejada e falhas são unknown. No nativo,
60 repos consultados e três recursos ok, sem escrita DNF ou ações de rede.
[Resultados, limites e recuperação](../domains/packages/VALIDATION.md#consulta-de-políticas-dnf--22-10-2026).

## Copropriedade RPM de fragmentos — 22-10-2026

A fonte 55786c667c1bcec341fcc75f7b3e4d42c62a904f passou 1314 testes nativos
sem skips e Fedora 44 com 1314/26 skips, os mesmos 33 payloads construídos sem
aplicação system, restauro HOME/idempotência/rollback e scanners. Ruff completo:
159 Python alterados. Restauro 1,2205 s/25,2 MiB; diff 0,0256 s/33,9 MiB.

Doze testes novos cobrem a evidência pública fechada, candidatos/instâncias/digests,
recusa de redirecionamentos/FIFO/tamanho e mudanças durante o hash, publicação só
da anotação selecionada, falhas sem escrita e projeção sem instalador/enablement
inventados. O primeiro ensaio completo encontrou um acoplamento de LoadState à
validação de unidades geradas. A propriedade passou a ser exclusiva da nova
revisão opt-in; os 19 testes de geração, consulta normal e as suites completas
passaram depois dessa correção. As falhas iniciais foram preservadas localmente.

No anfitrião, a revisão de systemd-network-generator.service confirmou o caminho
vendor regular e SHA256 igual aos registos não ghost de systemd-networkd e
systemd-udev 259.10-1.fc44/x86_64. Nova consulta confirmou a mesma evidência. Só
shared_fragment foi acrescentado à entrada publicada: data global/scopes e todos
os restantes registos conservaram valores. O catálogo tem 2433 recursos/2081
relações, uma origem compartilhada, zero associações RPM ainda ambíguas e 234
recursos pendentes na fila delimitada. [Contrato e recuperação](../domains/services/PROVENANCE.md#copropriedade-de-um-fragmento-vendor).

Não houve escrita nativa de configuração, ações de serviços, scripts RPM, alterações
Coucou/projetos, commits ou publicação remota. A anotação não prova assinatura,
instalador histórico, configuração em memória, política de overrides ou ativação;
leituras não atómicas conservam as datas e limites. Relatórios privados
local/shared-rpm-full-native.log, local/shared-rpm-final-native-review.json e
local/shared-rpm-final-fedora-report.json. Não altera journals/locks nem constitui
prova da reconstrução integral.

## SSH local gerado e aliases runtime — 22-10-2026

A fonte 8e025c969290c19d4a2aadbade3355842b51e0ac passou 1326 testes nativos
sem skips e Fedora 44 com 1326/26 skips, scanners e Ruff completo nos 162 Python
alterados. Restauro 1,2173 s/25,1 MiB; diff 0,0255 s/33,8 MiB. O contentor conserva
restauro HOME/idempotência/rollback, checkout arbitrário e 33 payloads construídos
sem aplicação system; não acrescenta prova de autenticação ou abertura de sockets.

Doze testes novos cobrem a consulta de alias por metadados: três fases, recusa de
fases concorrentes, UID/tipos/permissões/targets inesperados, troca do link, dados
privados/erros não exportados, associação RPM parcial, output privado/check e
recusa de --write. Também verificam o componente/aresta offline e ocorrências
públicas ssh_auto, sem recolher ssh_listen, credenciais ou valores desconhecidos.
O inventário normal de geração e a sua baseline/schema permanecem intactos.

No nativo, o socket está em generator com Documentation do gerador; o alias é
um symlink root para o sshd@.service regular vendor, associado a openssh-server.
O programa gerador é associado ao RPM systemd. A consulta nova passou também no
launcher global a partir de /tmp. Não leu unidades/credenciais, executou gerador,
carregou instâncias, iniciou serviços ou alterou boot/autenticação. A referência
upstream revista é v259, sem afirmar identidade de bytes/execução do pacote Fedora.
[Contrato e limites](../domains/security/SSH-LOCAL.md).

O catálogo tem agora 2434 recursos/2085 relações. As 244 referências/241 fontes,
38 políticas locais, 234 revisões pendentes e uma associação RPM compartilhada
permanecem; a consulta de alias não fecha intenção ou política privada. Relatórios
privados local/ssh-local-native-validation.json, local/ssh-local-full-native.log e
local/ssh-local-final-fedora-report.json. Sem mudanças de configuração nativa,
Coucou/projetos, commits ou publicação remota. Não prova precedência efetiva,
listeners carregados, autenticação, confiança de chaves ou reconstrução integral.

## SSD opcional e renderização Ansible — 22-10-2026

A fonte 3e3dbbc52907c5f35e8f0dcce8ac43b4f74fd0f2 passou 1331 testes nativos
sem skips e Fedora 44 com 1331/27 skips, scanners e Ruff completo nos 163 Python
alterados. Restauro 1,2468 s/25,1 MiB; diff 0,0257 s/33,9 MiB. O contentor conserva
os 33 payloads construídos sem aplicação system; o skip adicional do renderer
opcional não é apresentado como prova de renderização nesse ambiente.

Cinco testes novos cobrem o contrato de referências MANUAL sem deployment, esquema,
limites de módulos/destinos e o renderer Ansible real quando disponível. A CLI
test --environment ansible-render exige o renderer e não aceita um skip como prova.
O ensaio real copiou apenas playbook/templates para checkout temporário e usou
parâmetros fictícios; confirmou idempotência/inodes, check/diff, backups 0600,
recusa de UUID/paths inválidos e de symlinks em diretório/candidato. O helper
renderizado passou bash -n (ambiente limpo) e ShellCheck; não foi executado.
O CI Python 3.14 foi configurado com o lock opcional, sem publicação/execução
remota nesta etapa.

No anfitrião, três fontes selecionadas foram revistas com identificadores
substituídos. UID/modos confirmados; o alias Fedora sbin foi resolvido pelo motor
existente. A leitura dirigida confirmou o seletor privado comum aos três inputs
e à entrada fstab selecionada, sem o guardar no Git/relatório. Os parsers nativos
udev e systemd aceitaram candidatos sintéticos; o parser de unidade vê /usr do
anfitrião, incluindo o helper já existente. Isso não é prova de uma instalação limpa.
[Fontes, operação e limites](../domains/storage/OPTIONAL-SSD.md).

A primeira suite completa encontrou referências a generator-input:/etc/fstab
que dependiam do snapshot opcional. A correção manteve fstab como localização
externa e usou uma referência de mountpoint convencional, sem inventar SourcePath
ou dependência efetiva. Suites de geração/autostart e as duas suites completas
passaram depois. As falhas iniciais foram preservadas localmente.

Catálogo: 2435 recursos/2088 relações, 244 referências/241 fontes desejadas, três
templates de reconstrução separados e as mesmas 234 revisões pendentes. Nenhuma
fonte foi promovida a deployment. Sem montagens, dados de workloads, alterações
Coucou, configuração nativa, commits ou publicação remota. Provas privadas
local/optional-ssd-full-native.log, local/optional-ssd-final-fedora-report.json,
local/optional-ssd-candidate-parsers.json e local/optional-ssd-private-selector-consistency.json.
Não prova fstab completo, ativação/hotplug, disponibilidade, SELinux, mount/binds,
identidades, recuperação de dados ou restauração integral do anfitrião.
