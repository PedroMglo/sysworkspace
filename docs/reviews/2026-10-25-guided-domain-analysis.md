# Análise guiada por domínio — 25-10-2026

Continuação em `ux/daily-management`, isolada da migração staged e da sessão
preservada. Nenhum novo commit, push, adoção global ou escrita no anfitrião nesta
etapa. A missão de UX completa permanece ativa: este relatório não é a aceitação
final dos seis percursos. Contrato na [ADR 0036](../adr/0036-guided-domain-analysis.md).

## Resultado utilizável

“Analisar máquina” agora permite escolher verificação rápida ou um dos 11
domínios. Abertura do seletor e filtros não recolhem estado. A recolha explícita
é incremental, cancelável, limitada a quatro sondas e com orçamento por domínio.
Cache mostra data/âmbito, invalida após escritas suportadas e não autoriza ações.

Os achados têm categoria, responsável, evidência datada, consequência, proposta,
gravidade, confiança, risco e recuperação. O agrupamento facilita navegação sem
afirmar uma causa comum nem oferecer escrita em massa. É possível escolher um
recurso, preparar a decisão HOME, instalação exata ou recuperação correspondente,
localizar fonte/gestor e ler o procedimento do checkout. Componentes também têm
ação de análise selecionada. A CLI equivalente é `analyze`, com JSON `schema=1`
e apresentação humana sem a dependência Textual.

## Demonstração no Fedora, só de leitura

Verificação rápida e 11 domínios recolhidos sequencialmente, com o catálogo
reutilizado. A rápida demorou 2,58 s; cada domínio demorou entre 1,11 e 1,74 s
nesta execução com caches nativas existentes. Não são limites garantidos nem
medição de arranque a frio. Os orçamentos e cancelamento têm ensaio independente.

Não foram encontrados problemas confirmados nas comparações disponíveis.
Isto não certifica saúde, integridade, conectividade ou cobertura total do Fedora.

- 21 diferenças HOME no desktop: 19 protegidas pelos holds existentes de
  Coucou/Mochi/inputs partilhados; `hypr/conf/plugins.lua` e `spatial/Theme.qml`
  preservados como diferenças por decidir. Nenhum campo foi adotado ou reposto.
- Duas diferenças textuais RPM Fusion: a comparação INI adicional confirmou
  os mesmos grupos, chaves e valores. Não são falhas de repositórios e não foram
  reescritas. A fonte declarada continua identificada, sem promoção automática.
- Rede teve 11 achados indisponíveis: três ficheiros protegidos, sete leituras
  firewalld deliberadamente adiadas e a leitura nftables indisponível.
- Sistema teve três observações parciais; segurança três indisponíveis;
  containers duas parciais. Libvirt e ficheiros protegidos não foram lidos com
  sudo. Esses números representam âmbitos possivelmente sobrepostos, não
  defeitos distintos nem uma contagem global somável.
- Exclusões de projetos, namespace externo do editor e registo de outro
  checkout continuam visíveis. AI Local/Symbiont não são inspecionados internamente
  nem removidos. LinuxToys e a dock separada permanecem preservados.

A leitura revelou e corrigiu uma falha do parser global RPM: uma versão local
não canónica impedia observar todos os pacotes. O fingerprint passou a preservar
o registo alheio à seleção, mantendo a recusa estrita dessa identidade como
candidato de instalação. O teste verifica também a conservação antes/depois da
transação de outro pacote. Nenhum RPM foi instalado, removido ou atualizado.

## Verificação da experiência e segurança

O ensaio de interação a 80x24 escolhe domínio/achado, consulta evidência, repõe a
referência Git identificada com o gestor HOME real, verifica backup e resultado,
preserva campos privados, ficheiro pessoal e índice alheio e confirma a resolução
numa nova análise. Outro ensaio exercita ajuda/resize/cancelamento durante sonda
lenta e recusa resultados tardios. Apenas fixtures temporárias recebem escritas.

Ensaios separados cobrem grupos opcionais, alias/máscaras, runtime versus política,
cache desatualizada, timeout nativo, metadata parcial, HOME alternativo, leitura
limitada, ausência de consultas por ajuda e leitores que não acionam firewalld/SSH.
O procedimento só pode ler Markdown limitado do checkout, sem links externos ou
execução de comandos. Leituras reais desta etapa não abriram sudo ou Polkit.

Validação do código final desta etapa:

- Suite geral: **2012 testes em 286,580 s**, sucesso; 22 dispensas da dependência
  opcional de interface no Python do sistema.
- Ambiente Textual: **125 testes da experiência em 144,437 s**, sucesso, sem
  dispensas; inclui os percursos anteriores e a análise guiada.
- 21 testes focados de análise/adaptadores/CLI/UI e dois de fingerprint RPM;
  contemplados pelas suites acima, sem somar como testes distintos adicionais.
- `scripts/check.py`, Ruff, Bandit, política de conteúdo e gitleaks fixado nos
  ficheiros públicos incluindo os novos. Referências locais revistas em sete
  documentos e `git diff --check` sem erros.
- Seis ficheiros/índice da outra sessão intactos; overlay staged da migração
  idêntico ao checkout canónico; HEAD e registo global preservados. Sem commits.

## O que falta no objetivo completo

Rever a cobertura dos seis percursos e os deltas da baseline P2, fechar o
procedimento/limite da intenção arquivada quando uma preparação DNF desaparece,
medir a experiência final e preparar a adoção global da versão correta. Registo
e publicação seguem suspensos por ordem do utilizador. Não repetir toda a
história P1/P2 nem mudar configurações ativas para melhorar contagens.
