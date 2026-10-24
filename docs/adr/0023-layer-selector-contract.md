# ADR 0023 — Seletores de camadas sem alargamento silencioso

Estado: aceite; 22-10-2026. Validação da CLI, sem alterar a máquina.

## Problema confirmado

O coordenador aceitava seletores de outras camadas e simplesmente não os
encaminhava. O preview JSON de apply --layer system --grupo rede produzia
system.py apply sem --group: a execução normal usaria grupos system por omissão,
sem a seleção que o utilizador tentou fazer. Não se executou essa aplicação.

Um --target-home temporário também não isolava outras camadas: só manage recebia
esse argumento, enquanto packages/tooling/system continuavam na máquina ativa.
Capture aceitava grupos/kinds que não eram encaminhados, dando uma expectativa
incorreta de captura parcial. --write em plan/apply era ignorado. Por fim,
--todos fazia o coordenador descartar --grupo, embora o gestor de pacotes permita
explicitamente acrescentar um grupo manual à seleção normal de --todos.

## Decisão

Validar os seletores antes de gerar/delegar comandos, inclusive no preview JSON:

| Seletor | Camada aplicável |
| --- | --- |
| --grupo, --todos | packages, apenas plan/apply |
| --system-group | system |
| --tool-kind | tooling, apenas plan/apply |
| --home-target | apenas home, contrato anterior |
| --target-home diferente do HOME da conta | apenas home em plan/apply/capture |
| --profile portable | exige que home faça parte das camadas; afeta só HOME |
| --write | apenas capture; continua incompatível com --json |

Seletores válidos podem coexistir quando as respetivas camadas foram escolhidas,
mas um HOME alternativo exige uma operação exclusivamente HOME. Inventário e
status conservam a observação de pacotes/serviços da máquina ativa: target-home
não se torna um sandbox. Perfil portable não adapta kernel, drivers, PAM ou os
grupos system. --todos e --grupo são ambos encaminhados; o gestor packages conserva
as regras default/manual e só acrescenta hardware quando explicitamente pedido.

Nenhum motor de deployment, fonte de verdade, journal ou lock novo. A lista de
camadas continua explícita em apply; plan/capture conservam os seus defaults.
O preview JSON continua sem executar gestores ou validar destinos/efeitos.

## Compatibilidade e migração

Comandos que dependiam de seletores ignorados passam a erro de argumentos (2),
antes de qualquer gestor. Usar --system-group network para o grupo system e
--grupo rede para os pacotes; separar chamadas quando a intenção for um HOME
sintético. Capture por grupo packages/kind tooling não é implementado: retirar
esses seletores significa aceitar o âmbito de captura existente, não selecionar
silenciosamente o conjunto inteiro. Não o fazer sem rever o âmbito/privacidade.
Plan/apply não precisam de --write; só capture usa essa confirmação.

A combinação legítima --todos --grupo hardware-nvidia passa a preservar também
o grupo manual explicitamente solicitado, conforme a API do gestor. Isso é uma
correção observável: consumidores que contavam com o descarte devem remover o
pedido manual. Os grupos por omissão não mudam e --todos sozinho mantém as
exclusões existentes. [Percurso de restauro por seleção](../RESTORE.md).

## Validação e recuperação

Testes com subprocessos interceptados cobrem seletores incompatíveis em todos
os três verbos, preview JSON, HOME alternativo com outras camadas, captura sem
seleção implementada, --write fora de capture, combinações válidas, grupo manual
com --todos e preservação do perfil/target HOME. Nenhum deles executa DNF/sudo,
serviços ou escritas na máquina. O comportamento foi inicialmente reproduzido
apenas em preview; não há alteração nativa a reverter. Recuperar configurações
continua a usar os journals HOME/system e os mecanismos dos gestores de pacotes.
