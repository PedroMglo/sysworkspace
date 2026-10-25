# Continuação UX — adoção de aplicações globais

Foi implementado o percurso de adoção de **um RPM já instalado**, na TUI e na
CLI `application`. É uma parte do percurso de aplicações; instalação guiada
com dependências avaliadas e análise por domínios continuam por concluir.

O utilizador distingue experiência, dependência de projeto e requisito
permanente. Só a última escolha prepara um patch no manifesto existente.
Observações RPM/DNF são cruzadas; a origem observada não identifica o instalador
histórico. Ausência de registos sem prova de presença fica desconhecida.
Versão exata ou acompanhamento dos repositórios são intenções explícitas,
separadas de `installed`. [Contrato e limites](../adr/0032-global-package-intent.md).

Adoção não instala, atualiza ou remove software. O manifesto tem de estar
conciliado; a confirmação revalida índice, referência, estado observado e fonte
antes da publicação atómica. O commit focado aceita apenas o delta desta
aplicação e reutiliza o guard, hooks e assinatura nativos. O seletor técnico
`packages.py --package` não acrescenta grupos por omissão nem prepara repositórios
ou chaves; o seu plano continua um preview de argv, sem promessa de simulação.

Validação executada:

- Suite completa no Python nativo: **1924 testes em 280,450 s**, 14 dispensas
  relativas à UI opcional.
- Suite dedicada no ambiente Textual: **86 testes em 113,190 s**, sem dispensas.
- Integração Git/pre-commit/GPG: **10 testes em 77,913 s**, incluindo commit
  assinado da adoção num repositório descartável e preservação do índice alheio.
- Após a revisão final, passaram novamente os oito testes de adoção e os cinco
  testes de interação de aplicações/versionamento. Estes cobrem intenção,
  invalidação do plano, confirmação, resultado e revisão Git a 80×24.
- Os 22 testes do gestor de pacotes passaram. Ruff, Bandit, `check.py`, ligações
  relativas dos documentos alterados e `git diff --check` passaram.
- Política e Gitleaks fixado passaram no corpus explícito de 887 ficheiros
  públicos tracked/propostos antes deste relatório. Nenhum segredo foi exportado.

No Fedora real, foi apenas consultada a adoção de `btop`, com versão e origem
DNF observadas. Não se publicou esse requisito no manifesto nem se instalou,
removeu ou atualizou qualquer pacote. A sonda exploratória `libdnf5` correu com
filesystem de leitura e sem rede; não conseguiu carregar repositórios disponíveis
em cache. Isso não demonstra ausência de versões ou de conectividade.

Os seis ficheiros/staging da outra sessão, o overlay staged da migração, os HEADs
e o launcher canónico foram novamente verificados e preservados. Não houve
commits reais, push, adoção global desta UI ou alterações críticas no anfitrião.
Mantém-se a suspensão de commits. A missão permanece ativa.
