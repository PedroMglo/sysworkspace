# Continuação UX — planos DNF avaliados

A preparação de uma instalação global já está acessível na TUI e na CLI.
Pode listar origens configuradas, escolher uma versão exata e preparar os RPM
e dependências resolvidos pelo DNF. O ecrã apresenta efeitos, âmbito, origem,
privilégios e recuperação. Não lança a instalação no anfitrião.

Os comandos novos são `application-repositories`, `application-candidates` e
`application-plan`, também com JSON. Consultas de origens usam o JSON nativo;
candidatos usam campos de repoquery e o plano usa a transação guardada do DNF.
Nenhuma tabela humana é raspada. A seleção nunca é aproximada ou automática.
Descargas exigem escolha explícita; sem ela, cache-only e rede isolada.

O contrato, os diretórios privados e limites estão na
[ADR 0033](../adr/0033-native-dnf-preparation.md). O backend de preparação e o
parser do contrato estão separados da apresentação. O gestor nativo mantém
solver, assinatura, RPM e histórico. Não houve novos pacotes/dependências globais:
bubblewrap já pertence ao grupo `gestao`, DNF/RPM à base Fedora.

Validação executada:

- **1940 testes em 288,186 s**, suite nativa sem falhas, 15 dispensas da UI opcional.
- **91 testes em 119,092 s**, suite dedicada no ambiente Textual, sem dispensas.
- O novo contrato tem 11 testes, incluindo resolução/descarga reais de RPM
  fictícios, listagem nativa de origens, seleção de candidato e replay isolado.
  A repetição estrita foi recusada; a instalação temporária foi confirmada.
- RPM dos ensaios assinados por chave descartável; a chave pública foi importada
  apenas no installroot temporário. Política RPM `all`, `gpgcheck` e
  `localpkg_gpgcheck` ativos no replay. Não se desativou a verificação de assinatura.
- Cabeçalhos e hashes dos RPM verificados; testes recusam remoções, origens
  diferentes, obsoletions entre nomes, grupos, JSON duplicado, caminhos e links
  inesperados. Falta de cache fica indisponível e não prova ausência.
- Interação a 80×24: escolher origem, consultar versões, selecionar explicitamente,
  preparar, ler dependências, invalidar por edição e voltar. CLI equivalente,
  intenção de projeto e preservação do manifesto/índice também testadas.
- Ruff, Bandit, `check.py`, ligações relativas e `git diff --check` passaram.

A consulta no Fedora real devolveu 28 origens ativas, incluindo Fedora/updates,
sem rede, sudo ou exportação de URLs/credenciais. Nenhum RPM/chave foi instalado
no anfitrião. Os ensaios com escrita ficaram em árvores temporárias, com raiz
do anfitrião montada em leitura; foram removidas no final dos testes.

Ainda falta a execução privilegiada guiada: congelamento/revalidação do plano,
proteção de atualizações offline e recursos críticos, coordenação dos locks,
resultado verificável, histórico/recuperação nativos e continuação da intenção
permanente para adoção/versionamento. Os botões de preparação não fingem executar
essa parte. Análise guiada por domínios e adoção global final continuam pendentes.

O launcher global continua no checkout canónico. Commits reais e push permanecem
suspensos; esta etapa não conclui a missão.
