# PIF central — integração production COORD008, 04-11-2026

Estado: procedimento revisto e autorizado para a integração; esta review não
declara aplicação. Evidência operacional fica no deployment-receipt privado da
PIF e em docs/VERIFICATION.md do projeto, após o efeito ser confirmado.

Autorização comunicada diretamente pelo proprietário via PIF-PRODUCTION-COORD-008:
«autorizo tudo ate à produção!», abrangendo P1/P2/P3 e commits focados necessários
à integração host. Commits/tags/push PIF e Knowledge continuam suspensos; sem merge.
Esta review só regista a integração das duas units da conta, no âmbito PIF.

## Fontes e recursos

Projeto: /home/pmglo/_projects/personal-ingestion-framework-v0.2.
Templates/renderer/guardas pertencem à PIF: deploy/pif-api.container.example,
deploy/pif-worker.container.example, deploy/pif-scratch.volume.example,
scripts/render_production.py e scripts/production_preflight.py.
Runtime/state/containers/env/TLS permanecem privados no projeto; não capturados aqui.

Candidata final com sandbox corrigida e auditoria completa por snapshot/run:
core0.6.0 SHA256510fb415b0eb67f0fdc6c1a6fcc1f2b4fcf4411aef72a8033f34e5ca5fa61946;
SDK0.3.4 SHA25656ce4af7894726dc3c7279b6488a857b84946944a2452e15826bdba8c6ee5f1f;
Podman image sha256:a0ebf320b5fd385b5b8842fe3280806a6c8b7442dc064314b9ed5114aee5d888.
A publicação0.5.0 permanece imutável; esta é promoção local de bytes revistos.

Control ingestion_control/schema7 e roles migrator/runtime foram autorizados e
criados separadamente. Sem nova migração/role/DDL nesta troca. Só a credencial
runtime/mTLS entra nos containers; nunca owner, CA privada ou chaves Knowledge.

## Aplicação delimitada

Antes: verificar hashes/links/drop-ins/imagem rootless e drenagem, conferir o
checkpoint oficial privado e o ACK da cifra/cópia pelo owner Knowledge. Não ler
as suas chaves ou montar diretórios privados alheios. Backend antigo fica intacto
até o checkpoint estar confirmado. Guardar duas units/symlinks ativos no projeto.

Gerar/validar só as candidatas em .pif/production/quadlet-coord008. Parar/desativar
apenas pif-api.service e pif-worker.service, preservando os ficheiros antigos;
ligar os três Quadlets no diretório .config/containers/systemd da conta, sem
sobrescrever destinos existentes. daemon-reload e arranque das duas units geradas.
Quadlet trata WantedBy; não systemctl enable sobre units geradas.

API512MiB/worker768MiB, CPU1/PIDs128, UID10001 com keep-id, rootfsRO/capsdrop/NNP.
API stateRO, worker stateRW e scratch tmpfs128MiB/4096inodes. Só diretórios novos
PIF recebem labels/mounts partilhados :z; sem SELinux global. Imagens não fazem pull.
Unit override padrão Fedora10-timeout-abort.conf é preservado e conferido por hash,
sem o mascarar. O plugin continua sujeito a Landlock/seccomp default-deny.

Preservar pif-tailnet.service, Serve/svc:pif/HTTPS443/backend127.0.0.1:8765 e
allowlist/autenticação existentes. Sem VPN/firewall/grants/rede/globalOllama,
serviços Knowledge, pacotes globais, drivers ou linger alterados. Outras reviews,
workstation.py e network.py concorrentes são preservados.

## Verificação e recuperação

Confirmar unidades/imagem/mounts/cgroups, endpoint HTTPS e scopes; smoke sintético
PIF próprio e auditoria paginada completa pelo SDK. Sem repetir baterias já verdes.
Registar resultado real e encerrar com um commit focado só deste ficheiro,
hooks/assinatura YubiKey ativos. Não incluir alterações de outras sessões.

Falha: fechar admissão/parar apenas API/worker novos e preservar DB/state/recibos.
Não reativar automaticamente worker0.4.0 vulnerável, baixar fences, repetir WRITE
unknown ou fazer downgrade SQL. Rede/Serve continuam intactos. PIF documenta o
resto da operação e backups; não importar a gestão dos projetos para sysworkspace.
