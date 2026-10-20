# Começar

No checkout, sem instalar nada:

```sh
./sysworkspace paths --domain networking
./sysworkspace coverage --live
./sysworkspace list components
./sysworkspace inspect tailscale
./sysworkspace dependencies routing --mermaid
./sysworkspace list services --json
./sysworkspace doctor
./sysworkspace audit --output local/audit.json
./sysworkspace drift --grupo rede --component tailscale --json
./sysworkspace plan --layer system --system-group network
```

`inspect` é offline e localiza fontes, destinos, gestor, procedimentos e evidência.
Não declara que um recurso está instalado: `observed: unknown` só é resolvido por
leituras da máquina. `audit` e `inventory` são observações locais; os manifestos
continuam a definir o desejado. `plan` delega nos gestores sem aplicar.

Para reconstrução, selecionar camadas e perfil seguindo [RESTORE](RESTORE.md).
Testar primeiro HOME temporário: `python3 scripts/manage.py plan --target-home
/tmp/sysworkspace-test-home --profile portable`. A suite faz restauro, segunda
aplicação e rollback com diretórios temporários; não usar a rede ativa como ensaio.
A aplicação de `/etc`, autenticação, boot, rede e drivers requer revisão própria.

Os comandos antigos `python3 scripts/workstation.py ...`, `manage.py`,
`packages.py`, `system.py` e `tooling.py` continuam disponíveis. A entrada nova
é local ao repositório e não altera PATH nem configurações globais.
