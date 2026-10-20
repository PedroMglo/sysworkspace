# Desktop e conta

`manage.py` gere HOME por mapeamento source/target e perfis, com fragmentos INI/JSON,
preservação de pais externos e backup. Hyprland/DMS/Quickshell, shell e terminais
ficam em `home/` deste domínio; [arquitetura da sessão](../../docs/ARCHITECTURE.md) e
[guia detalhado](../../docs/DESKTOP-GUIDE.md) descrevem finalidade e dependências.

Consultar `inspect desktop`, `list desktop`, `status` e `audit` para autostart,
unidades e ambiente (só nomes, sem valores privados). Configuração gerada pelo DMS
é propriedade da aplicação; rever preferências selecionadas em vez de copiar caches.
`inspect` mostra overrides por perfil e fontes exatas.

Alterar a origem revista e usar `manage.py plan --profile portable --target-home
/tmp/ensaio-home`. A suite aplica, verifica idempotência e recupera HOME temporário.
Não executar scripts capturados durante testes. [WORKSTATION](../../docs/WORKSTATION.md)
explica captura, passos locais e limites; [RECOVERY](../../docs/RECOVERY.md) explica backup.

O autostart XDG pode produzir unidades dinâmicas. Consultar `generated --json`
para relacionar a saída com o resource ID da entrada HOME declarada, sem copiar
fragmentos de /run nem capturar ficheiros privados. Alterar a fonte desktop
mapeada por files.json e rever o plano HOME; isso não autoriza reiniciar a sessão.
[Unidades geradas](../services/README.md#unidades-geradas-e-configurações-de-origem)
separa entrada, generator documentado, origem RPM e frescura dos metadados.

## Companions e portais

`inspect companions` reúne preferências Coucou, atalhos e arranque. O fork fica
referenciado em `recipes/coucou-fork.json`; o código/build permanece no projeto.
[Operação](../../docs/COUCOU.md), [voz](../../docs/COUCOU-VOICE-SESSION.md). O drop-in
do portal KDE conserva o tema específico do backend sem mudar o tema das apps.
