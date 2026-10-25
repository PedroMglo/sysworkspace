# ADR 0037 — Nova intenção após perder a preparação privada

Estado: implementado e ensaiado em ambientes descartáveis; sem adoção nativa.

## Problema

O journal público root conserva identidade, data, versão e resultado da operação.
A preparação privada conserva finalidade, grupo e intenção originais. Apagar a
preparação não apaga a instalação nem autoriza inferir esses campos a partir do
nome do pacote. O arquivo root `intent.json` permanece privado e preservado.

## Decisão

Manter dois percursos distintos:

1. **Continuar a intenção original**: `--after-installation` mantém as provas,
   validações de pacote/checkout/perfil e campos da preparação original. Sem essa
   prova, recusa a continuação; não inventa um contexto nem lê o arquivo com sudo.
2. **Iniciar uma nova decisão**: `--related-operation` liga a adoção ao journal
   escolhido, mas exige preencher novamente intenção, grupo, finalidade e política
   de versão. Consulta presença/versão/origem RPM atuais pelo leitor existente.
   Nunca reinstala, remove ou torna a versão histórica no estado desejado.

O histórico permite abrir esta segunda opção explicitamente. O formulário começa
sem finalidade e como experiência, sem promover automaticamente a aplicação a
requisito. Registos incertos exigem o seu percurso de revisão; não habilitam uma
adoção que finja uma instalação verificada.

O leitor público existente valida caminho exato, propriedade root, UID, schema e
metadados. A nova decisão exige pacote e perfil correspondentes, estado aplicado,
verificação histórica positiva e ausência de revisão pendente. O token fixa
também essa projeção do journal; alterações antes da publicação invalidam o plano.
Data da consulta não altera o token. A prova histórica não substitui a observação
atual nem prova funcionamento da aplicação.

O patch e o commit focado continuam no gestor de adoção existente. A referência
à instalação mantém visíveis a recuperação e «máquina alterada; registo Git
pendente» se a assinatura falhar. Esta adoção não altera a máquina por si própria.
Uma decisão nova não é alegada recuperação da intenção antiga.

## Alternativas e limites

Não dar à UI uma leitura privilegiada genérica de arquivos privados. Não copiar
o arquivo root para o Git, ressuscitar uma preparação desaparecida, repetir DNF
ou remover marcadores. Um procedimento de leitura privilegiada de intenção
arquivada poderá existir posteriormente com âmbito e contrato próprios; não é
necessário para adotar explicitamente uma aplicação já instalada.

Dados, versões futuras e efeitos de scriptlets não são recuperados por este
percurso. Fontes/índice/HEAD concorrentes mantêm as guardas anteriores. As opções
de contexto são mutuamente exclusivas na CLI/API.

## Evidência

`test_experience_application_continuation.py` usa os leitores reais de journals
numa raiz temporária e adoção num Git/HOME descartável. Cobre versão atual distinta
da histórica, proibição de ler intenção privada, preservação do índice, recusa de
mudança de journal/pacote/resultado, CLI e percurso interativo a 80x24 até falha de
assinatura simulada. Assinaturas reais e hooks em Git/GPG descartáveis conservam
os testes nativos existentes. Nenhuma autenticação ou instalação no anfitrião.
