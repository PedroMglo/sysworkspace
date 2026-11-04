# Personal Knowledge: agenda e recuperação de backups

Autorização: o proprietário declarou «autorizo tudo ate à produção!», incluindo
a integração necessária do anfitrião. Commits/push dos projetos continuam
suspensos; este registo é só da integração global, com hooks/assinatura ativos.

## Âmbito

Quatro units de utilizador, fontes em domains/services/home/.config/systemd/user
e entradas exatas em manifests/files.json. Não instalar pacotes, capturar venv,
modelos, Compose, bases, chaves/tokens ou configurações privadas dos projetos.
Não alterar rede, Proton, firewall, drivers ou units PIF. O timer executa apenas
o coordenador Knowledge; quiesce/checkpoint/resume PIF ficam na CLI oficial PIF.

Agenda03:15, atraso aleatório até5min, Persistent=true. Recuperação por journal
antes do backup; alerta local/journald em falha e verificação diária de credenciais
com aviso antes de24h. O comando de backup foi executado e verificado manualmente;
não repetir a captura para testar o timer. A primeira marca temporal do timer
é a captura real já concluída, nunca uma execução fictícia.

## Aplicação delimitada

Usar scripts/manage.py plan/apply com --target repetido apenas para as quatro
units pdkp declaradas nesta revisão. O gestor HOME preserva backup/rollback.
Depois: systemd-analyze --user verify, systemctl --user daemon-reload e enable
--now pdkp-recovery.service pdkp-backup.timer. Conferir estados e próximo disparo.
Os serviços/documentos continuam geridos pelo respetivo projeto.

## Recuperação

Primeiro confirmar que o backup não está em execução. Desativar só
pdkp-backup.timer e pdkp-recovery.service. Recuperar uma manutenção interrompida
por scripts.run_daily_backup --recover antes de remover as units; o journal
impede reativar imagens alteradas. Restaurar somente a transação HOME destas
quatro units pelo gestor. Não regressar ao worker PIF0.4/0.5, apagar volumes ou
executar controlos restaurados. Segredos e journals permanecem fora do Git.

## Resultado da aplicação

Aplicado pelo gestor HOME apenas aos quatro destinos. Transação de recuperação:
`~/.local/state/hyprland-setup/backups/repo-20261104-094834-1g_tixn9`.
Validação estática sysworkspace:753ficheiros/PASS; systemd-analyze user verify PASS.
Recovery e timer enabled/active; próximo disparo05-11-2026,03:18:41WET.
A marca inicial veio do backup manual real04-11,09:32UTC, verificado/copiado no
SanDisk; nenhuma segunda captura foi disparada para ensaiar o timer.

A recorrência Knowledge arrancou com dois runs PIF succeeded, fonte autorizada
inicialmente vazia e ACL sem alteração. O backup conjunto cifrado contém quatro
bases, os quatro diretórios Paperless, configuração protegida e checkpoint PIF
oficial; SHA256 `cca83a470a62421565dffdfcdd6bfd5248863f929540232666f2588801d2df9e`.
A cópia externa foi retomada sem repetir dumps quando o SanDisk foi religado.
Nenhuma chave foi copiada. A custódia independente no KeePassXC permanece decisão/
confirmação do proprietário, fora desta intervenção.
