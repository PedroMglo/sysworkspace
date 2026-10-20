# Ensaio numa VM Fedora descartável

Este ambiente pertence ao projeto sysworkspace. Usa ferramentas já disponíveis
na conta; não instala pacotes nem altera políticas do anfitrião. O default apenas
mostra o comando e o âmbito. A execução cria ficheiros privados em local/ e inicia
QEMU como utilizador, sem sudo no anfitrião.

```sh
sysworkspace test --environment vm --json
# Rever/stage as fontes e verificar o índice antes de executar:
.venv/security/bin/python scripts/security_gate.py commit
sysworkspace test --environment vm --execute --fetch
```

`commit` é o nome do validador, sem commit nem assinatura. A forma direta é
`python3 automation/testing/fedora_vm.py`; acrescentar `--run` para executar e
`--fetch` para obter a imagem pública se faltar. Sem KVM acessível à conta, usar
explicitamente `--accel tcg`, mais lento; o ensaio não muda permissões de /dev/kvm.
`--fetch` não atualiza silenciosamente a versão fixada. Downloads parciais são
preservados para inspeção antes de repetir.

## Fontes e isolamento

vm-environment.json fixa Fedora Cloud 44, URL, SHA-256, certificado público e
fingerprint do signatário. A assinatura do CHECKSUM é verificada com GPG/gpgv num
diretório temporário que só contém o certificado público selecionado em keys/.
Não usa o keyring pessoal ou a YubiKey. Só depois verifica o hash da imagem e
o formato qcow2, recusando backing externo. A base fica read-only e o hash é
confirmado de novo no fim. Atualizar a versão exige revisão destes dados.

O export contém apenas ficheiros regulares do índice Git revisto. Alterações
não preparadas, ficheiros privados, symlinks e submodules são recusados. Não
exporta .git, HOME, caches ou workloads. HEAD e tree do índice ficam no relatório,
permitindo testar fontes cuja assinatura aguarda o utilizador.

Cada execução tem UUID e diretório 0700, overlay novo, 2 vCPU e 2 GiB de RAM.
Não usa libvirt, discos físicos, passthrough, mounts ou sockets do anfitrião.
A rede user-mode está restrita, sem saída do guest nem IPv6; só há SSH encaminhado
de uma porta efémera de 127.0.0.1. O download público ocorre no anfitrião antes
do arranque. A imagem de teste não recebe proxies, agentes SSH ou credenciais reais.

O seed NoCloud contém chaves SSH criadas só para este teste e um marcador de
identidade. A conta fedora tem password bloqueada e sudo sem password **apenas
no guest descartável**; root e passwords SSH estão desativados. O cliente usa
host key previamente fixada, identidade explícita, sem configuração pessoal,
agente ou forwarding. O código guest recusa executar fora do checkout fixo,
produto SMBIOS e marcador root correspondente ao UUID, antes de alterar ficheiros.

## Âmbito comprovado pelo ensaio

São três arranques, com dois reboots e poweroff final:

1. Restaurar HOME portable, verificar idempotência e launcher; aplicar realmente
   apenas o grupo journald pelo gestor privilegiado, verificar journal, serviço
   ativo e label SELinux do destino. A segunda aplicação é um no-op. O launcher
   consulta ainda a proveniência RPM de python3, sem executar version probes.
   Uma distribuição Python user fictícia comprova associação RECORD e captura
   sanitizada: fica OBSERVED, os manifestos desejados conservam os hashes e um
   .pth de teste não é carregado pelo launcher. Não instala pacotes de terceiros.
   Consulta ainda vm.swappiness por /proc/sys e confirma o âmbito de runtime,
   sem instalar o grupo performance nem escrever parâmetros do kernel.
   A consulta boot lê metadados reais, conserva a falta de acesso BLS quando existe
   e não altera fontes. No terceiro arranque repete a leitura de runtime; isso não
   equivale a reconstruir o bootloader ou provar uma alteração de argumentos.
   `generated` consulta ainda metadados reais e confirma uma unidade system
   gerada com entrada fstab, sem executar generators ou publicar essa observação.
   Um gestor user indisponível continua parcial; o ensaio não inicia um bus.
   `inspect --live` relaciona ainda o fragmento HOME de protonvpn-app com o seu
   resource ID e gestor, mantendo a aplicação inativa antes/depois da consulta.
   Isso não verifica conteúdo, não instala a VPN e não confunde configuração do
   daemon journald com overrides da sua unidade systemd.
2. Após reboot, confirmar persistência e fazer rollback HOME/sistema. Criar uma
   transação journald e interromper o processo depois dos ficheiros, antes da ação,
   usando o motor real no guest, sem introduzir failpoints no gestor de produção.
3. Após novo reboot, confirmar que a transação incompleta bloqueia nova aplicação;
   executar recover, verificar ficheiros originais, journal final e renovação do
   PID do journald ativo. Desligar o guest.

O cenário cobre interrupção de processo seguida de reboot normal. Não simula
falha física do disco ou corte de energia durante uma escrita. Só instala o grupo
journald, não toda a configuração privilegiada. Não prova desktop gráfico,
drivers, bootloader, PAM/YubiKey, contas, storage ou integração VPN/firewall real.
O [contrato integral](../../docs/DELIVERY.md) continua aberto.

## Relatórios e limpeza

O resultado fica em local/fedora-vm-report.json e local/vm-rebuild/runs/UUID/report.json,
modo 0600, com logs seriais privados, fases e identidade da fonte. Falhas mantêm
os artefactos para diagnóstico. Em sucesso, remove chaves privadas locais, user-data
e seed ISO. O overlay ainda contém estado do guest de teste; permanece privado,
fora do Git, sem dados reais. A cache pública e o overlay não são removidos por prune.

Saída normal, SIGINT ou SIGTERM encerram apenas o processo QEMU criado pelo
controlador. Se o controlador for perdido, há limpeza explícita por UUID:

```sh
sysworkspace test --environment vm --cleanup UUID --json
sysworkspace test --environment vm --cleanup UUID --execute
```

A pré-visualização não para processos. A execução valida relatório privado da
conta, executável QEMU, UUID e instante de criação em /proc. Usa pidfd para evitar
sinalizar um PID reutilizado e grava um cancelamento que impede o próximo boot.
Recusa identidades divergentes. Nunca usa pkill, prune ou remoção global de VMs.
No lançamento, aguarda no máximo dois segundos por uma identidade completa;
sem essa prova, encerra o seu processo e falha. A limpeza de um run existente
continua a exigir correspondência estrita, sem aceitar dados incompletos.

Testes unitários usam mocks/fixtures para as fronteiras; não arrancam VMs durante
a suite normal. O [ensaio em contentor](README.md) continua disponível para a
suite e restauro sem serviços. A execução real da VM é explícita e complementar.
