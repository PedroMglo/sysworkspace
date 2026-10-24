# ADR 0008 — Gerir os inputs xray sem congelar o layout gerado

Estado: implementado e ensaiado em isolamento; sem aplicação à sessão ativa.

## Contexto e decisão

O DMS usa layout.lua em dois sentidos. loadLayoutXrayState relê dois estados
persistentes; doGenerateLayoutConfig escreve geometria e camadas segundo as
preferências atuais. Tratar tudo como cache perderia os inputs. Repor sempre o
snapshot completo imporia geometria/namespaces gerados que podem ter mudado
legitimamente. Alterar o DMS para guardar os inputs noutro local acrescentaria
patches e um contrato de migração da aplicação.

O manifesto HOME usa dms_layout_state=true e move a fonte, com os mesmos bytes,
para domains/desktop/fragments/hypr/dms/layout.lua. O destino não muda. A fonte
tem dois papéis explícitos: fallback inicial completo para o módulo ausente e
intenção persistente dos dois estados xray. A geometria da fonte não é o estado
desejado de um ficheiro existente. Nenhum output observado é promovido a intenção.

O adaptador stdlib valida a sintaxe do generator revisto, sem executar Lua. Lê
xray pela regra global e bar_xray pelo marcador nativo bar-xray off. Com inputs
iguais preserva todo o conteúdo atual. Com inputs diferentes mantém a geometria
atual e serializa os estados; ao reativar barras sem alvos existentes, usa a barra
base como fallback. O DMS deve depois regenerar as camadas de barra/island/frame
segundo o contexto atual. O plano avisa dessa necessidade; não reinicia nem
recarrega a aplicação. Isto não promete efeito visual imediato.
Importar inputs com o DMS parado e iniciá-lo depois para reler o ficheiro; uma
instância já em execução mantém os estados anteriores em memória.

Capture atualiza só esses estados na fonte revista: não copia raio, gaps, bordas
ou namespaces dinâmicos. O modo do ficheiro continua declarado. Geometria e
outras preferências usam o subset JSON já revisto quando selecionadas; os restantes
campos permanecem sob gestão da aplicação e exigem revisão própria.

Catálogo/paths/drift distinguem dms-layout-state e persistent-state-and-initial-fallback.
Tipos especiais, regras duplicadas, namespaces novos e sintaxe desconhecida
bloqueiam para revisão, antes de sobrescrever ficheiros ou capturar inputs.

## Recuperação e compatibilidade

Mantêm-se comandos, destinos, locks e backups completos antes/depois. Uma
regeneração posterior também bloqueia rollback; --force pode apagar esse output
e permanece explícito. Os journals não precisam de localizar a fonte reorganizada.
Não se acrescentou uma fusão de backups históricos. O protocolo posterior do
[ADR 0009](0009-durable-home-recovery.md) acrescenta recuperação HOME após
interrupção. Aplicar sem writer concorrente: o lock HOME não é partilhado com o DMS.

Código, manifesto e fonte devem ser usados juntos. O gestor antigo ignora o campo
e imporia o snapshot completo; um downgrade exige conciliar o conjunto anterior
e rever o plano. A fixture de transição conserva o contrato e hash anteriores.

## Prova e limites

O ensaio layout executa cinco funções do módulo instalado num processo Qt
offscreen isolado. Usa dependências sintéticas para settings/compositor/Proc;
intercepta comandos de escrita e pedidos de reload, sem os executar. O conteúdo
produzido é escrito apenas no HOME do fixture. As quatro combinações dos inputs
passam edição, captura, reconstrução, regeneração com outro contexto, reaplicação
e proteção de rollback. O código do gestor fica fora do mount gravável do Qt.

Isto prova as funções e o percurso de inputs da versão registada, sem iniciar o
serviço DMS, executar scripts Lua capturados ou provar uma sessão gráfica completa.
Um formato/versão diferente exige nova revisão e ensaio.

## Gramática Dux 2 e blur nativo

A revisão de 21-10 encontrou blur.passes no módulo ativo, uma saída legítima
que a gramática inicial não reconhecia. dms_layout_geometry.py passa a validar
as tabelas/valores literais revistos do gerador 2.0: general, os três layouts
tiling, decoration/blur e os seus cinco efeitos, glow/wobble/motion_blur e groupbar.
Exige campos obrigatórios, tipos, enums, coerência entre secções e ausência de
duplicados; expressões, chamadas, campos desconhecidos e estruturas incompletas
continuam bloqueados. Não é um interpretador Lua nem valida todos os efeitos
semânticos do compositor. O prefixo aceite é preservado sem reserialização.

A responsabilidade xray fica em dms_layout.py, com os mesmos dois inputs e
procedimentos de captura/recuperação. O ficheiro nativo não se torna fonte desejada.
As fixtures novas foram geradas com dados sintéticos pelas funções públicas e
BlurStrength.js instalado. O probe usa essa biblioteca real, mantendo Theme,
settings/capabilities e IO/reload sintéticos; não consulta nem recarrega a sessão.
Onze conjuntos incluem todos os ramos revistos, com controlo negativo que recusa
um gerador que só emita geometria antiga. Os quatro estados mantêm o percurso
de captura/reconstrução/rollback. A suite de layout também corre no guest de
reconstrução Fedora, sob a política SELinux real, sempre em HOME temporário.

O plano nativo selecionado voltou a concluir, sem escrita; o layout foi preservado
e as nove diferenças restantes continuam por rever. Não se alteraram manifesto,
fallback inicial, journals, locks ou serviço. Publicação de uma correção no parser
não autoriza aplicar as diferenças de preferências/includes/plugins à estação.
