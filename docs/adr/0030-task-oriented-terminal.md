# ADR 0030 — Interface de tarefas e planos HOME avaliados

Estado: implementada parcialmente na continuação UX; sem novos commits por ordem
do utilizador. Não declarar a nova missão concluída.

## Problema e decisão

A baseline exigia subcomando mesmo num TTY e `inspect tailscale` apresentava 736
linhas JSON sem `--json`. Existiam gestores transacionais úteis; o problema era
o esforço de os coordenar. Uma página de documentação ou um menu que imprime essa
saída não resolvia o percurso.

Textual é a única interface interativa. A dependência exata está num lock com
hashes e num ambiente opcional do projeto, instalado explicitamente por
`ui --setup`. A CLI básica/recuperação não a importa. O launcher reexecuta apenas
o interpretador do mesmo checkout; não troca o registo global, instala pacotes
globais ou muda de versão silenciosamente. Sem TTY, há resumo estável.

`workstation_core/experience/` separa modelos, consultas, operações e ecrãs.
`ReadService` reutiliza catálogo, resolução, caminhos e formatos HOME existentes.
O catálogo e o índice de pesquisa são construídos uma vez por sessão; Git/leituras
explícitas têm datas e o resultado anterior aparece como cache. Workers mantêm
a interface disponível durante leituras. Cancelamento descarta resultados tardios.

## Contrato de escrita

`review` tem um contrato novo `schema=1`, distinto do preview de argv legado de
`plan/apply --json`, que permanece inalterado. Só aceita um ID HOME exato. O plano
inclui diferenças, origem, referência, destino, gestor, efeitos, privilégios,
exclusões, pré-requisitos e limites de recuperação.

Repor um commit lê apenas o manifesto e a fonte regular selecionada desse objeto
Git, limitados a 2 MiB. Nunca executa código histórico nem aplica a fonte suja
sob o nome de “versão aprovada”. O motor atual calcula a configuração final numa
fonte temporária isolada; campos privados não são apresentados no diff. A captura
usa a projeção já suportada pelo gestor, validada pela política e pelo Gitleaks
fixado no projeto. Scanner indisponível recusa a preparação.

O token inclui contexto, fonte, manifesto, referência, política, estado do destino,
identidade do inode e checksum dos atributos privados. Não exporta os atributos.
Antes de escrever, as políticas são relidas e o token verificado sob o lock HOME;
a publicação usa os controlos de concorrência, backup e journal existentes.
Captura tem verificação adicional antes de publicar a fonte. Não há segundo writer.

`recover-operation` exige o backup exato de uma operação legível. Reutiliza o
preflight do gestor e revalida journal/destinos sob o lock. Não seleciona a última,
não usa force e não reduz um journal para contornar alvos suspensos. Recuperação
legada sem prova de propriedade continua no procedimento técnico.

Uma escrita em curso pertence à aplicação, não ao worker cancelável de leitura.
Sair/voltar/cancelar aguarda o resultado; interrupções externas conservam os
contratos de recuperação. Não se anuncia rollback só porque uma UI foi fechada.

## Limites e continuação

Ficheiros HOME suportados têm edição, adoção, aplicação e recuperação guiadas.
Links, seeds, inputs DMS/atalhos partilhados, Coucou/Mochi, registo da CLI,
geradores e recursos privilegiados exigem procedimentos próprios. As restrições
guiadas são metadados autoritativos do catálogo e não escondem drift.

O versionamento focado evoluiu na [ADR 0031](0031-focused-native-versioning.md).
Faltam o percurso de aplicações globais e a análise guiada por domínios. A implementação de versionamento deve preservar
índice alheio, hooks e assinatura, validar exatamente o conteúdo revisto e tratar
falha de assinatura como registo pendente. A suspensão de commits reais não
dispensa implementar/testar esse contrato em fixtures. Não introduzir um simples
`git add -A` ou uma publicação automática para fechar a lacuna.

Os testes usam Pilot/PTY, Git/HOME temporários, dados lentos, concorrência e
interrupções. A demonstração Fedora real é de leitura; a configuração crítica
da máquina e o launcher global permanecem fora desta demonstração.
