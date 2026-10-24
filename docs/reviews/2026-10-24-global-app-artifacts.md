# Candidatos Bruno/Lazydocker e consultas sem snapshot — 24-10-2026

A leitura selecionada das entradas globais bruno.AppImage, lazydocker e copilot
limitou-se a metadados estáveis, prefixo de formato e SHA256 por blocos. Os três
são ELF regulares da conta/0755; o primeiro tem o marcador AppImage tipo 2.
Não se executaram os programas, leram perfis ou contactaram APIs/daemons locais.

## Evidência e implementação

O tamanho/hash Bruno coincide com o asset público 3.5.1 publicado pela API GitHub.
Duas tentativas de download completo terminaram em timeout e os parciais foram
removidos; a disponibilidade remota continua não comprovada. A revisão real usou
o ficheiro nativo coincidente, sem o executar. O arquivo Lazydocker 0.25.2 foi
descarregado e conferido com o digest publicado; o membro regular único coincide
com o ELF nativo. Instalação histórica, assinatura e comportamento não são provados.
Copilot continua apenas com metadados/hash privados, sem versão ou candidato
equivalente identificado; não se concluiu ausência de distribuição ou gestor.

prepare bruno usa agora file-artifact-review: registo único, contrato fechado,
snapshot privado e tamanho/hash, sem parser ou execução. prepare lazydocker-native
usa a opção tar.gz do leitor de arquivos existente. O tar/gzip mantém sandbox
sem rede/HOME/sockets/GPU, limites e recusa de membros ausentes, duplicados ou
não regulares. Não mudou o máximo de 128 MiB por membro. O registo da receita foi
consolidado entre os leitores RPM/archive/file; schema booleano é recusado.
[Decisão, alternativas e migração](../adr/0026-manual-file-and-gzip-review.md).

As receitas públicas vivem junto dos guias [Bruno](../../domains/development/BRUNO.md)
e [Lazydocker](../../domains/containers/LAZYDOCKER.md). Preservação das entradas e
estado privado conserva fontes únicas, sem novos pacotes ou targets. A vista
Bruno existente foi enriquecida; inspect lazydocker mantém o recurso-nome e
lazydocker-native é a vista/aplicação nova. Não se instalou programa ou runtime,
atribuiu provider por checksum, leu estado autenticado ou tomou posse de workloads.

Uma referência explícita binary de um componente passa também a conservar só
o nome quando faltam observações: query_reference, origin=catalog.json e estado
unknown, sem provider, paths ou preservação comprovados. Não se fabrica captura.
A vista Lazydocker deixou de exigir um observed-config; a relação consultiva da
política local aponta para o owner declarado e não amplia membros de aplicação.
O catálogo completo tem 2477 recursos/2228 relações, 247 referências/244 fontes
em onze domínios. Nove preservações manuais deixam 23 revisões reportadas/22 em
âmbito: dois pacotes, sete unidades, treze nomes e Coucou excluído. Estes números
não provam conteúdo/configuração efetiva ou recuperação das instalações manuais.

## Validação

A árvore 92e4585f944885b0c093438636ad522e1bd1e885 passou:

- 104 testes dirigidos, incluindo dez novos: ficheiro opaco, falhas/hash/tamanho/
  links/FIFO, registo único, preview sem artefacto, ausência de instalação,
  limites/schema, gzip e cabeçalhos, seletores antigos e consultas sem observações.
  O teste de backend tar.zst conserva a asserção desse formato; os exemplos
  negativos de preservação passaram de Lazydocker, agora revisto, para Copilot.
  Nenhum teste foi removido ou dispensado; retirar as políticas reabre exatamente
  as duas revisões, apesar de existirem candidatos.
- Suite nativa: 1741 testes em 175,705 s, sem dispensas. Fedora 44 isolado:
  1741 em 133,043 s, com as mesmas 30 dispensas; HOME/restauro/idempotência/rollback,
  checkout arbitrário, launcher e 34 payloads sem aplicação system.
- check.py, Ruff dos nove Python alterados, política, Gitleaks índice/histórico,
  Bandit, Actionlint, Zizmor e ShellCheck pelos gates existentes.
- Benchmark: restauro mediano 2,3755 s/diff 0,0655 s, dentro do contrato.

Os dois prepare reais passaram pela CLI global em /tmp com SYSWORKSPACE_REPO
explícito: Bruno como ficheiro fornecido e Lazydocker do cache público verificado.
Os relatórios conservam installed/signature_verified/historical_origin_proven=false;
Bruno também executable_validated=false. Não são provas de runtime, FUSE, GUI,
daemons, assinaturas, preferências ou recuperação nativa de programas/dados.

## Compatibilidade e entrega

O contrato anterior da árvore c825e7043171f14753089da50196b336ec95aa63 foi executado:
RPM/tar.zst preservam os campos anteriores, com archive_format agora explícito.
Esse leitor recusa tar.gz e não prepara o modo file. Código, receitas e registos
novos exigem atualização/reversão coerente; os antigos caminhos/flags continuam.
Não mudam manifests files/system/packages/tooling, privilégios, journals ou locks.
Reverter a capacidade não recupera nem desinstala programas; seguir o backup/
procedimento manual e manter perfis, coleções e workloads nos seus âmbitos.

A consulta remota da PR 18 confirmou a adenda local idêntica e os workflows
concluídos com sucesso no SHA 3e62db3, que não contém estas alterações locais.
Dois commits documentais remotos continuam unsigned; o comentário do utilizador
exige integração no fluxo assinado e P2 antes de declarar pronta. Nenhuma mensagem,
alteração remota, merge ou reescrita de histórico foi efetuada.

Após a árvore testada só se acrescentaram este relatório e a entrada de validação.
Relatórios global-app-artifact-*, bruno-public-* e lazydocker-public-* ficam em
local/. HEAD permanece 9d9808c, sem commits/push. P1/P2 e entrega integral continuam
abertos, incluindo a disponibilidade Bruno e os limites de origem/recuperação.
