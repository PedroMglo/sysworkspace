# PIF — lock operacional, drenagem SQL e rotação owner-only, 04-11-2026

Estado: procedimento revisto e autorizado COORD008; preparado, ainda não declara
aplicação. Provas operacionais ficam no projeto PIF. Commits/push/tag dos projetos
continuam suspensos; exceção só para commits focados de integração sysworkspace.
Manter hooks e assinatura YubiKey; sem merge ou alterações concorrentes incluídas.

## Fontes e delta

Projeto /home/pmglo/_projects/personal-ingestion-framework-v0.2. Sem rebuild ou
troca dos bytes core0.6.0/SDK0.3.4/imagem Podman a0ebf320…e5d888 já revistos.
Scripts e timers pertencem ao projeto; esta review guarda só a integração host.

Fonte API deploy/pif-api-graceful.conf.example -> privado
.pif/production/operations/30-pif-graceful.conf. Symlink único na conta:
.config/systemd/user/pif-api.service.d/30-pif-graceful.conf. Recusar destino alheio.
Apenas TimeoutStopSec=infinity: Uvicorn fecha admissão e espera pedidos em curso;
SQL tem os próprios limites. O operador pode desistir de esperar sem SIGKILL no
executor. Não alterar o override padrão Fedora ou sinais/serviços de outros projetos.

Fonte deploy/pif-identity-rotation.{service,timer}.example -> fontes privadas
renderizadas .pif/production/operations/ com os dois nomes sem .example. Symlinks
na .config/systemd/user com os mesmos nomes. Timer verifica cada5min/Persistent;
oneshot usa Python do runtime congelado, scripts/production_rotation.py tick,
ExecStopPost recover. UID da conta, NNP, CPU25%, memória256MiB, Tasks32, UMask0077.
Não recebe credencial control por argv ou por ficheiros do consumidor.

## Contrato e limites

Uma só operations.lock e journals/leases em .pif/production excluem backup,
deploy, registry e emissão/revogação de credenciais. Expiração não liberta holds;
owner recupera/retoma, incluindo hold explícito de piloto sem parar o motor.
Scripts oficiais compartilham esta autoridade. Não é sandbox contra root/um
operador que contorne diretamente as ferramentas com credenciais do serviço.

Autorrotação: TTL7dias, renovar48h antes, grace15min. Ficheiros0600 publicados
atomicamente em identities/current/PROJETO/PAPEL/{token,profile.json}, dirs0700.
Só os scopes3runner/2verifier e refs anteriormente aprovadas, por projeto. Nunca
credenciais control/owner/migrator em Knowledge; sem IAM ou endpoint admin novo.

O tick só fecha admissão quando não há trabalho; espera o shutdown gracioso API,
verifica novamente filas/SQL e adia se um pedido em curso admitiu trabalho. Só
então emite/revoga; não cancela jobs ou repete SQLunknown. Worker não é reiniciado.
Journal permite recuperar uma interrupção e retomar apenas a API que o tick fechou.
Piloto/checkpoint ativos bloqueiam emissão/revogação. Revogação antiga espera
pendências dessa identidade; bloqueios são visíveis, sem alargar scopes.

Primeiro enroll copia valores já emitidos, sem rodar/revogar. O consumidor owner
configura referências lidas a cada ciclo; para containers monta só o diretório
do papelRO, para observar replace, não o inode de um ficheiro nem todo identities.
Ativar timer após handoff das refs. Configuração já existente e linger preservados.

## Aplicação/verificação/recuperação

Verificar operação inativa, fontes/hashes, symlinks ausentes ou já próprios.
Instalar só os três symlinks descritos; daemon-reload não reinicia a API. Conferir
TimeoutStopUSec=infinity. Enroll dos quatro perfis explícitos, status redigido,
provar os ficheiros por identidade via HTTPS, sem imprimir valores. Só depois do
ACK consumidor activar pif-identity-rotation.timer. Sem source role/control novos.

Provas dirigidas:8testes de rotação/locks/manutenção passaram; SQL real aprovado
em PGUUID/55432 terminou succeeded após SIGTERM da API no runtime congelado,
sem unknown/replay (1pass/4,57s). Não repetidas baterias/LLM anteriores. Verificar
unit/timer nativos e um ciclo real; recibos privados PIF, sem tokens nos logs.

Rollback: desactivar só timer novo; manter valores/grace válidos. Recuperar API
pela CLI do journal, sem reactivar runtime0.4/0.5. Remover só symlinks criados por
esta operação se necessário, daemon-reload e preservar evidência. Nenhuma alteração
VPN/firewall/Serve/grants/globalOllama/serviços Knowledge, SELinux global ou linger.
Preservar reviews/backups PDKP e outros ficheiros staged concorrentes.

## SHA256 das fontes revistas

- scripts/production_guard.py: 4e49b75bc778affce862cd403fa384b32941a62dd1416a047571b5315fb43d4f
- scripts/production_rotation.py: 70721f48996098ee13516d9a0a0ab52fab92aa7cfdca48bfbee0e39ed9e04512
- scripts/production_maintenance.py: bf448b6f7ae275b772e3b0b9e242ec55a84b757c2d65adb74386eb48ec44fb9e
- scripts/production_cutover.py: 9499774a6c8ff90c7ad0a67a0b1f0c9df96648a6f2b6f5efe96cc258c30281cc
- scripts/knowledge_onboarding.py: c454781088ac014cab77a18ba6a8e6c8ddb1f32aa9551fcaedcba0d5e4ad2bc0
- scripts/production_client.py: 083f68b42c567557954f4819e79471d8d83c70a8ae9d12451c2faf06af89356e
- deploy/pif-api-graceful.conf.example: 41d5da46f70eba2e71f1c242be8f8d3551a7cd1066fe6e0d7c73a839967c2854
- deploy/pif-identity-rotation.service.example: 9b6ab53418f2723f1f453a1e85f59eab300d74e07a746307d7587734fa4bd781
- deploy/pif-identity-rotation.timer.example: d455e074fcb5f47abe7972aa86301758d5ffc3c974468da45adaa08f68fa728d
