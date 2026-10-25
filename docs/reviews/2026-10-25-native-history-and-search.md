# Continuação UX — pesquisa atualizada e histórico RPM

Corrigida a projeção obsoleta depois de adotar um requisito: a adoção, captura,
edição e preparação/versionamento de fontes invalidam a cache pertinente. Voltar
ao início ou pesquisar recarrega uma vez num worker. A atualização explícita
também relê catálogo, Git e registo do launcher; digitar usa só memória. Uma
reconstrução falhada não revalida os resultados anteriores para novas consultas.
A finalidade do pacote vem de `requirements` no mesmo manifesto autoritativo,
sem metadados duplicados. Os writers continuam a verificar as suas precondições.

“Recuperar” permite abrir operações RPM separadamente dos journals HOME. A lista
mostra data, pacote e resultado; escolher um registo relê o caminho exato. A
página apresenta resumo, efeitos/evidência expansíveis e limites de recuperação.
Uma instalação permanente concluída pode continuar para adoção mediante a prova
privada original; a ausência dessa prova é explicada, sem inventar intenção.

`package-history` e `package-operation` usam a mesma projeção sem carregar catálogo
ou Textual. Só leem metadados públicos limitados e o marcador nativo. Validam
ficheiros/ancestrais, ownership, âmbito e esquema; não leem logs, RPM, intenção
privada ou dados de aplicações. Dados indisponíveis, lista parcial e bloqueio
desconhecido ficam explícitos. Nenhuma consulta escolhe uma operação para escrita.

Validação executada:

- **1969 testes em 287,786 s**, sem falhas, 18 dispensas da UI opcional.
- **99 testes de experiência em 132,813 s**, sem dispensas.
- Adoção → voltar → pesquisar por finalidade na mesma sessão a 80×24, sem
  reconstrução por tecla; atualização externa e recuperação de uma leitura falhada.
- Selecionar a operação antiga concluída ou a recente incerta, sem rollback HOME;
  intenção privada indisponível; CLI independente do catálogo e ajuda sem leituras.
- Symlinks/hardlinks, ancestral com escrita indevida, JSON inválido, outro
  utilizador, falta de permissões, bloqueio desconhecido e limite explícito.
- Ruff, Bandit, validação estrutural, referências relativas e scanner/política de
  segredos passaram. O scanner inclui fontes novas, sem copiar estado observado.

Na máquina real, o launcher com override explícito consultou o histórico a partir
de `/tmp`: nenhum registo deste novo gestor e nenhum marcador. É uma constatação
desse âmbito, não ausência de histórico DNF. Não houve instalação, autenticação,
alteração de configurações, commit ou push. O launcher global continua canónico;
os seis ficheiros da outra sessão e o índice da migração foram preservados.

O encerramento assistido de `running`/`needs-review`, incluindo confirmação de que
o processo nativo terminou, continua pendente. Não apagar o marcador nem chamar
isso rollback. A recuperação da intenção arquivada em root quando a preparação
privada desaparece também precisa de um percurso próprio. Depois seguem análise
guiada por domínios, auditoria integral da experiência e adoção global revista.
O [estado da missão](../UX-DELIVERY.md) permanece aberto; commits estão suspensos.

Atualização posterior: o encerramento humano das revisões está implementado e
validado; ver [contrato e limites](../adr/0035-native-operation-review.md) e a
[revisão seguinte](2026-10-25-native-operation-review.md). A análise guiada e a
adoção global permanecem pendentes.
