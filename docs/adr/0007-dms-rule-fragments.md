# ADR 0007 — Separar inputs e regras automáticas no ficheiro DMS

Estado: aceite para implementação e ensaios isolados; sem aplicação à sessão ativa.

## Contexto e alternativas

windowrules.lua mistura regras do editor com dms-floating-windows, mantida por
CompositorService.applyDmsWindowFloatingRule através da CLI DMS. O snapshot Git
anterior continha apenas essa regra automática. Copiá-lo integralmente podia
repor um output antigo ou apagar escolhas posteriores da UI.

Conservar o snapshot continua a misturar responsabilidades. Um seed create-only
preservaria a geração, mas deixaria de reconstruir regras persistentes. Separar
fisicamente os outputs exigiria alterar o contrato do DMS e manter patches à
aplicação. Uma nova ferramenta de deployment não resolveria essa mistura.

## Decisão

O gestor HOME conserva deployment, planos, backups e rollback. O manifesto usa
dms_window_rules=true para declarar um fragmento de regras persistentes. A fonte
passa a domains/desktop/fragments/hypr/dms/windowrules.lua; o destino Linux
permanece .config/hypr/dms/windowrules.lua. A fonte revista começa vazia, sem
adotar regras da conta. O DMS continua a criar/remover a sua regra automática.

O adaptador stdlib workstation_core.dms_rules identifica blocos DMS-RULE e
preserva os IDs reservados confirmados. Captura só os restantes blocos, na ordem
em que aparecem. A aplicação substitui os slots de utilizador nessa ordem,
preserva os blocos automáticos e acrescenta novos inputs no fim. Uma mudança
isolada da regra automática não produz drift ou uma escrita do gestor HOME.
O modo do ficheiro continua declarado, como nos fragmentos INI/JSON existentes.

O parser aceita apenas o cabeçalho e chamadas de uma linha emitidos pela CLI
testada, incluindo múltiplas chamadas por bloco. Não avalia Lua. IDs repetidos,
conteúdo sem marcador, corpos desconhecidos ou uma regra reservada na fonte
desejada bloqueiam o plano/aplicação; não são adivinhados nem capturados.
Uma mudança de formato do DMS exige revisão e ensaio com a versão nova.

Catálogo, paths, cobertura e drift identificam dms-user-window-rules e o âmbito
automático excluído. Essas projeções derivam do manifesto e do contrato do
adaptador; não criam outra cópia autoritativa das preferências.

## Compatibilidade, operação e limites

Não mudam comandos, destinos, locks ou formato dos backups. Os journals guardam
ficheiros antes/depois completos; rollback antigo continua a lê-los e o novo
rollback protege qualquer edição posterior, incluindo uma regeneração automática.
--force pode repor também o bloco automático anterior e exige revisão explícita.
Não se tenta fundir silenciosamente um backup histórico com preferências atuais.

Código, manifesto e fragmento devem evoluir juntos. Uma versão antiga do gestor
ignora o novo campo e não implementa esta preservação. Um downgrade exige repor
o conjunto anterior e rever o plano, sem aplicar para testar a migração física.

O gestor recusa uma mudança detetada entre preview e escrita, mas o DMS não
partilha o seu lock: isso não prova exclusão mútua com um writer concorrente.
Aplicar preferências numa janela de manutenção sem edição/regeneração concorrente;
nenhum processo é parado/reiniciado automaticamente. Captura e aplicação continuam
explicitamente separadas. Segredos não devem entrar em critérios/ações versionados.

O ensaio isolado usa a CLI nativa para escrever, listar e reconstruir regras,
preservar o bloco automático, reconciliar um input alterado e provar o conflito
de rollback. Não executa as regras nem demonstra arranque gráfico ou efeitos em
janelas reais. Layout/xray tem um [contrato distinto](0008-dms-layout-inputs.md),
com prova específica das funções nativas em Qt isolado.

## Continuação: cabeçalho Dux Shell 2.0

A revisão posterior de 21-10 encontrou dms/dms-cli 2.0.0 com marca Dux Shell.
O leitor aceita agora os dois cabeçalhos exatos revistos, preservando o atual
em capture/merge. Corpo DMS-RULE, chamadas numa linha e IDs reservados conservam
a validação estrita; outra marca/formato continua a ser recusada. Não se migram
ficheiros ativos nem se altera branding só por aplicar preferências. Os testes
cruzam fontes/cabeçalhos das duas versões e mantêm os blocos automáticos.
