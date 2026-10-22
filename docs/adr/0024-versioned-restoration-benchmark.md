# ADR 0024 — Referência versionada do benchmark de recuperação

Estado: aceite pelo utilizador e implementado em 22-10-2026; ensaios locais passaram.

## Problema e evidência

O benchmark mede apply portable, reaplicação idempotente e rollback num HOME
temporário, além de um diff de 5000 pacotes sintéticos. A base main não tem o
protocolo durável, recuperação de ownership/SELinux/ACL/user.* e proteção da
identidade durante a reposição descritos nos ADRs [0009](0009-durable-home-recovery.md)
e [0010](0010-home-inode-metadata.md). As fontes e o número de alvos também
evoluíram; comparar os percursos não isola o custo de uma única garantia.

Cinco amostras Python 3.12.13 em Bubblewrap sem rede/HOME privado/SELinux, com
tmpfs, deram 0,1233 s na base antiga e 1,1926 s no protocolo atual. O mesmo
protocolo com JSON indentado deu 4,2900 s. A serialização compacta preserva
checkpoints/fsync e reduziu esse custo, mas não cumpre a comparação relativa com
o gestor antigo. Estes ensaios não predizem a latência da máquina ou da CI.

O utilizador aprovou explicitamente uma referência versionada para o novo
protocolo, mantendo limites absolutos e a regra de regressão. Não se alteram as
guardas de recuperação para aproximar o tempo do gestor antigo.

## Decisão

O cenário e os tetos mantêm-se: restore 5 s/128 MiB; diff 1 s/128 MiB. A regra
relativa continua a falhar somente acima de ambos os limites, 2× e mais 100 ms:
head > max(referência × 2, referência + 0,1 s). Mede-se a mediana de cinco
execuções e o maior RSS, com o mesmo intérprete para todas as referências.

O próprio journal concluído do fixture identifica formatos conhecidos: legado,
schema=2, schema=3 com metadados, ou schema=3 com metadados e restore_source.
HEAD tem de apresentar o último contrato. Contratos desconhecidos, mistos ou
incompletos falham; valores não finitos/inválidos e amostras inconsistentes também.
Esta identificação de formato complementa os testes de recuperação e as VMs;
os campos do journal, por si, não provam a eficácia de todas as guardas.

Na PR, a base imutável continua a ser medida e publicada. Se tiver o mesmo
contrato, governa a regra relativa e nenhuma alternativa pode sobrepor-se.
Somente uma transição conhecida do contrato antigo para o atual pode usar
--contract-baseline-ref, exigindo também --baseline-ref. Ambos aceitam apenas
SHA completo de 40 ou 64 caracteres, nunca branches ou HEAD.

A referência inicial aprovada é
232a9e7e7a807227a6104e7952f0a8a22fd15ba9, commit assinado e publicado que passou
1412 testes nativos/Fedora e os ensaios home-recovery/home-metadata com seis
arranques e quatro cortes no total. O valor autoritativo usado pela CI está em
RESTORE_CONTRACT_BASELINE_SHA de [.github/workflows/performance.yml](../../.github/workflows/performance.yml).
O benchmark não o escolhe automaticamente. A alternativa tem de executar o mesmo
contrato observado em HEAD; ausência, indisponibilidade ou diferença falham.
Os tetos absolutos continuam sempre ativos. O diff conserva a comparação com a
base principal quando disponível e nunca utiliza esta calibração de restauro.

O relatório mostra os tempos, contratos e razão para a base antiga, mesmo quando
a regra relativa usa a referência aprovada. Mostra separadamente qual comparação
governa a recusa. A publicação de métricas também é tentada quando o job falha.
Depois da integração do protocolo na main, as PRs seguintes usam normalmente a
sua base. Outra alteração de contrato exige decisão e calibração explícitas;
não há atualização automática da referência.

## Compatibilidade, riscos e recuperação

O JSON de métricas passa a schema=2: conserva head/baseline, seconds/rss_mib e
failures, acrescentando contract_baseline, references e comparisons. Leitores
devem verificar schema; relatórios antigos permanecem históricos. As opções
anteriores mantêm-se. Comparar contratos diferentes sem a nova opção passa a
recusa explícita, mesmo se os tempos forem próximos. Sem baseline, o percurso
local/push conserva os tetos absolutos e exige o contrato atual.

Não há mudança ao Fedora, fontes desejadas, journals reais, locks ou recuperação.
Reverter este commit repõe a comparação antiga e a respetiva falha conhecida;
não permite ignorar a CI. A referência aprovada pertence ao histórico Git e tem
de permanecer acessível. Variações do runner e diferenças dos manifestos limitam
a interpretação causal dos tempos. O protocolo é identificado pelo formato
concluído, não por uma comparação integral das garantias de implementação.

## Validação

Os testes cobrem um apply/idempotência/rollback real com um pequeno manifesto
temporário, formatos conhecidos e recusados, perda do contrato em HEAD, tetos,
transição sem referência, referência incompatível, regra 2×/100 ms e impossibilidade
de usar a alternativa contra uma regressão de contrato igual. Exercitam também
SHA mutável/parcial, métricas inválidas e escolha da referência no relatório.
As medições integrais e controlos remotos são registados em [VALIDATION](../VALIDATION.md).
Esta etapa não altera o motor HOME; as provas VM de 232a9e7 conservam o seu âmbito.
