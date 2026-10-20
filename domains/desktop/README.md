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
