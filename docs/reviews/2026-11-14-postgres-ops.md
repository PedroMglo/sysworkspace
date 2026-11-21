# PostgreSQL: operação e agenda

Autorização: missão PostgreSQL do proprietário de14-11-2026; arranque do Compose
existente explicitamente pedido; atualização/reinício18.7 autorizado em separado.

Fonte de Compose, CLI, SQL, backups e testes: PedroMglo/postgres-ops em
~/.config/containers/Postgres/postgres-ops. A pasta Postgres contém compose.yml
como symlink para o fonte fedora-local. Dados/secrets ficam no workload, fora do Git.
O sysworkspace gere exclusivamente estas cinco units e a integração do anfitrião.
Não contém cópias de Compose, dados, credenciais ou código PIF.

Backup lógico suplementar diário04:45+10min, 7locais/14no SSD quando disponível.
Não substitui backup coordenado Knowledge/PIF/Paperless nem altera esse fluxo.
Monitor15min, aviso desktop já disponível e journald; não instala stack pesada.
Chave de recuperação local0700/0600 fora do Git; custódia independente pendente.
O SSD /mnt/sdisk-ssd-ext apresenta I/O error: não há nova cópia independente.

Aplicar apenas os cinco targets por scripts/manage.py plan/apply. Validar com
systemd-analyze --user verify; daemon-reload e enable --now só dos dois timers.
A ativação do timer não executa explicitamente novo backup. Não modificar Docker
host, pacotes, firewall, Tailscale, Proton, SELinux ou outros serviços.

Rollback: desativar somente postgres-ops-backup.timer e postgres-ops-monitor.timer;
confirmar que o backup não está a correr, e recuperar a transação HOME destas
cinco units. Nunca apagar backups ou chave. Projeto PostgreSQL tem rollback próprio.

Worktree desta missão baseada no remoto, excluindo os quatro commits locais e
as alterações staged de outra sessão do checkout canónico. Não fazer merge automático.
