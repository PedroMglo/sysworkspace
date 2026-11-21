# Knowledge: backup compatível com processamento documental longo

Autorização: missão Knowledge até produção e orçamento integral de três horas
confirmado pelo proprietário. Só a integração systemd é gerida aqui; código,
venv, Compose, modelos e dados continuam no projeto Knowledge/PIF.

## Alteração revista

A mesma unidade pdkp-backup.service passa de TimeoutStartSec=2h para7h e de
TimeoutStopSec=120 para infinity. O coordenador Knowledge tem prazo exterior6h;
o hook oficial PIF pode drenar até4h, com lease renovada. O callback de captura
mantém prazo1h e os bytes aprovados. Estes são limites de espera, sem truncagem,
retry de IA ou fallback cloud/CPU. O prazo de paragem infinito impede que systemd
mate à força o grupo enquanto a recuperação nativa ainda precisa dele.

Não muda agenda, ExecStart, permissões, rede, Tailscale, VPN, GPU ou units PIF.
Não reiniciar os serviços nem disparar backup para verificar esta alteração.

## Aplicação e reversão delimitadas

Confirmar pdkp-backup.service inativo e nenhuma janela de manutenção própria.
Usar manage.py plan/apply só com --target .config/systemd/user/pdkp-backup.service.
Conferir systemd-analyze --user verify, executar daemon-reload e ler
TimeoutStartUSec/TimeoutStopUSec da unidade. O timer continua com a mesma agenda.
O gestor HOME guarda transação de recuperação; reverter apenas esse destino,
com backup inativo e journal resolvido, seguido de daemon-reload.

## Estado

Aplicado apenas o destino indicado pelo gestor HOME; fonte ativa e revista iguais
por SHA2563b849407d665b66be39ade8e6bf9e65155ec115d7c7b6342302130fc2a7d77ef.
Systemd-analyze verify PASS; daemon-reload concluído. Leitura nativa confirmou
TimeoutStartUSec=7h e TimeoutStopUSec=infinity, serviço inativo e timer ainda ativo.
Nenhum serviço reiniciado, backup disparado ou chamada de IA realizada. Check
sysworkspace passou757ficheiros antes deste registo de resultado. O plano/journal
de aplicação está em local/production/long-budget no projeto Knowledge, privado.
O commit focado assinado continua pendente; não declarar fecho da intervenção
antes de o verificar. Não foi alterado o restante anfitrião.
