# Notificações PIF e Não incomodar

O centro DMS abriu pela API nativa e foi observado numa captura privada.
O Não incomodar já estava ativo, mas notificationDndAllowCritical=true
permitia os avisos críticos do FUMonitor. O timeout crítico nativo era zero.
O histórico retido continha 42 falhas críticas e oito recuperações do FUMonitor,
todas relativas a serviços pif-*.service. O centro mostrava 138 avisos nesse
grupo. pif-worker.service estava em auto-restart, com 444 reinícios observados.

Preferências revistas:

- notificationDndAllowCritical=false: Não incomodar bloqueia também críticos.
- Regra ignore com appName exatamente FUMonitor e body correspondente a uma
  única unidade pif-*.service. Não afeta os avisos de outras unidades nem
  mensagens agregadas de várias unidades. Impede novos popups, entradas no
  centro e histórico correspondentes; não apaga o histórico anterior.

As duas chaves passam a integrar o fragmento JSON declarado. A aplicação usou
manage.plan/manage.apply com um manifesto temporário limitado a essas duas
chaves e ao alvo .config/dms/settings.json; as restantes preferências ativas
foram preservadas, incluindo diferenças locais em barra, dock e energia.
O gestor conservou metadados e criou o backup privado
~/.local/state/hyprland-setup/backups/repo-20261115-041609-l499h6kl.
Para recuperar, usar manage.py rollback --backup com esse diretório, revendo
primeiro eventuais alterações posteriores ao ficheiro completo.

A API DMS confirmou DND=true, notificationDndAllowCritical=false e a regra
carregada, sem restart. clearAll retirou os avisos ativos acumulados e close
fechou o centro. A abertura do centro funciona; o clique físico no ícone não
foi validado. Os serviços e código PIF não foram alterados.

Validação: scripts/check.py passou. A suite executou 2084 testes, com 28 skips e
três falhas ligadas ao hash preexistente de domains/desktop/home/.local/bin/coucou
nas provas históricas (duas diretas e uma no ensaio Git que as reutiliza).
As alterações já staged de outra sessão foram preservadas. Um teste de emissão
sintética não chegou a executar por timeout da revisão automática de permissões;
a verificação final usou as preferências e ações da sessão real. Por pedido do
utilizador, não se prolongaram os testes.
