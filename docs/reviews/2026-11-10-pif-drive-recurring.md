# PIF Drive — recorrência da pasta autorizada

10-11-2026. Integração host dentro do âmbito Drive/produção já autorizado.
Código, dados e credenciais pertencem à PIF; commits/tags/push PIF continuam suspensos.
Este commit não publica código PIF nem muda rede, Serve, grants, GPU ou Paperless.

## Fontes exatas e âmbito

Projeto `/home/pmglo/_projects/personal-ingestion-framework-v0.2`.
Fontes locais revistas em `.pif/production/archive/systemd/`:

- `pif-drive-archive.before-adoption.service` SHA256 `4e71e2b1684f6a6f7e8a82f9cede8a7629c414d9f3113f0477794fab6f425f42`.
- `pif-drive-archive.service` SHA256 `fdc6ec60ee7ae2b9748b02b4e982ec11d6b42097b925b819b9c53dcc64299dc4`.
- `pif-drive-archive.timer` SHA256 `f66b20e91fa61c06fe1a7bd94b5d56e4f49a4549c8f5dda66e058349b1c7ead2`.

Service usa CLI congelado0.8.4, projeto archive.drive, pipeline generic.drive.paperless@3,
identidade runner existente por ficheiro, sem emissão/rotação/grants adicionais.
Política archive.existing-reals@2 conserva a aprovação humana exata dos três
roots já existentes e aprova aliases só de entregas próprias confirmadas desta
mesma pipeline: tarefa nativa success/owner, root, bytes e ACL atuais conferidos.
A aprovação própria não concede acesso a outros documentos nem altera ACL.
Históricos failed/tasks/outbox ficam preservados. Aliases partilham versionamento;
divergências futuras exigem revisão, não cópias silenciosas ou replay de POST.

O timer executa trigger tick de dez em dez minutos, RandomizedDelaySec30,
OnBootSec5min, Persistent=true. Usa o mesmo journal da UI e chave60s; não cria
outro scheduler/engine. Run ativo aplica backpressure; falha bloqueia novo scan.
Deferred conhecido só permite next-scan após partial terminado sem erro,
sem converter o estado em succeeded ou ativar Knowledge.

## Gate e aplicação delimitada

Ativar SOMENTE depois do snapshot real completo e recibos/auditoria de todos os
formatos admitidos. MP4 fica explicitamente deferred; não suporte inventado.
Validar units com systemd-analyze --user verify. Criar exclusivamente os dois
symlinks próprios em ~/.config/systemd/user/ para estas fontes, recusando alvos
existentes diferentes; daemon-reload e enable --now pif-drive-archive.timer.
Não iniciar o service manualmente nem reiniciar API/worker/consumidor.
OnBoot já decorrido pode disparar um primeiro tick imediato: observar esse tick
como prova real de recorrência/idempotência, sem nova submissão manual.

Verificar active/enabled, próxima ativação e scan recorrente pelo SDK oficial;
comparar root/version/task/hash antes/depois para fontes inalteradas, sem ler OCR.
Guardas do conector e auditoria continuam no worker central0.8.4 já instalado,
imagem4bcb9c672459df4c5c9df8103f6093090d66b889b82815f36852ccef0b6f1d23.
Não existe novo DDL, checkpoint, upload de QA ou inferência neste registo.

Rollback da agenda: disable --now pif-drive-archive.timer; não apagar journal,
root/version/task/outbox e não cancelar trabalho ativo cegamente. Retirar apenas
os dois symlinks se ainda apontarem às fontes revistas; daemon-reload.
Credenciais privadas nunca entram no sysworkspace. O recibo operacional final
fica no estado PIF e a síntese sanitizada em docs/releases do projeto.
