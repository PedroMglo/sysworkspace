# Preservação de três entradas auxiliares locais — 24-10-2026

Os nomes keepassxc-remember-yubikey, keepassxc-use-yubikey e
keepassxc-yubikey-check existiam na observação de executáveis sem provider ou
fonte declarativa. Uma leitura nativa selecionada confirmou entradas regulares
da conta, executáveis, modo 0700, com metadados estáveis entre duas consultas.
Não se abriram bytes, seguiram links ou executaram programas/argumentos. Nome,
modo e dono não provam a implementação, finalidade, origem, dependências ou segurança.

## Decisão e consulta

Uma decisão em capture-policy.json preserva as três entradas sob administração
manual, aceitando origem histórica desconhecida e sem requisito automático de
reinstalação. A política usa o mecanismo existente, com o mesmo formato e leitor;
não é uma decisão de que os helpers sejam dispensáveis. Código publicável e
parâmetros privados exigem revisão separada antes de qualquer futura adoção.
[Limites, alteração, validação e recuperação](../../domains/security/KEEPASSXC.md#três-entradas-auxiliares-locais--24-10-2026).

A nova vista MANUAL keepassxc-local-helpers agrupa apenas os três nomes e aponta
para esse procedimento. Os recursos-nome continuam OBSERVED/manager=none,
declarative=false, com origem/integridade/consumidores/recuperação não verificados.
Não se atribuem os ficheiros ao RPM KeePassXC ou ao fabricante da chave, nem se
inferem dependências a partir dos nomes. O catálogo tem 2473 recursos/2222 relações,
245 referências/242 fontes em onze domínios e sete preservações manuais de
executáveis. São 25 revisões reportadas/24 em âmbito: dois pacotes, sete unidades,
quinze nomes executáveis e a configuração Coucou excluída. As três decisões
fecham apenas a preservação administrativa limitada das entradas datadas.

inspect/paths mostram a vista, localização observada e procedimento sem ler o
HOME. inspect keepassxc mantém a aplicação anterior e o preview do plano conserva
quatro targets HOME. A vista dos helpers não tem alvos de instalação; pedir o seu
plano HOME falha. Não se alteraram os manifestos files/system/applications/tooling,
fontes, fatores, autostart existente, cofres ou parâmetros privados. A captura
publicada conserva a sua data e não foi substituída pela consulta nativa.

## Validação e recuperação

A árvore d689bb3d845d25e13cbb51ad25c244195de22291 passou:

- Nove testes de preservação e 85 existentes relacionados. Dois novos verificam
  que o catálogo só abre ficheiros do repositório, não executa programas/resolve
  links privados, mantém o seletor antigo e não produz planos para os helpers.
  Retirar a política reabre exatamente três revisões sem mudar nós/relações ou
  outros recursos; perder metadados também reabre as partes não comprovadas.
- Suite nativa: 1731 testes em 172,630 s, sem dispensas. Fedora 44 isolado:
  1731 em 130,026 s, com as mesmas 30 dispensas; restauro/idempotência/rollback
  HOME e construção de 34 payloads, sem aplicação system.
- check.py, Ruff do Python alterado, política, Gitleaks índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck pelos gates existentes. Nenhum controlo ou teste
  foi removido; só se atualizou a contagem esperada de preservações para sete.
- Benchmark: restauro mediano 2,3789 s e diff 0,0647 s, dentro do contrato.

A CLI global foi consultada em /tmp com SYSWORKSPACE_REPO explícito. A vista,
três paths observados e preview antigo passaram; JSON é só uma lista de comandos,
sem invocar o gestor ou validar alvos ativos. O backend e schema não mudaram.

Retirar a vista remove o agrupamento; retirar a política reabre as revisões,
sem apagar ou substituir ficheiros. Recuperar código exige backup privado revisto
e compatível, que não foi criado/testado nesta auditoria. Git e rollback de
preferências não contêm esses bytes nem recuperam fatores/identidades. Não se
executa automaticamente um script restaurado. Journals, locks e caminhos Linux
mantêm-se. Depois da árvore testada só se acrescentaram este relatório e a entrada
de validação; relatórios keepass-helper-* ficam em local/. HEAD permanece 9d9808c,
sem commits/push ou alterações de autenticação. P1/P2 e entrega continuam abertos.
