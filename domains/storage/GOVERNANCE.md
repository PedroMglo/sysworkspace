# Governação local de armazenamento

Entrada: `python3 ~/sysworkspace/scripts/storage_governance.py --help`.
O manifesto [storage-governance.json](../../manifests/storage-governance.json)
declara fontes, destinos, limites e o writer nativo. A política
[governance.json](policies/governance.json) classifica recursos T0–T4 e permite
soft limits por projeto. Não instala dependências nem modifica ambientes dos
projetos. Python, Cargo/Rustup, npm, XDG e runtimes dos agentes permanecem internos.

## Consultar e medir

```sh
storage-governance audit --summary
storage-governance audit --measure --containers --save --summary
storage-governance report
storage-governance plan
storage-governance build-inventory --project "$HOME/Projects/coucou-codex" \
  --recipe "$HOME/sysworkspace/domains/desktop/recipes/coucou-fork.json" --measure --save
```

Sem `--measure`, não há `du` recursivo. O relatório privado contém projetos e
worktrees, mounts/dispositivos, propriedades selecionadas de serviços/timers,
PID+starttime, cgroups, namespace de mounts, cwd/exe e descritores abertos.
Não lê corpos de documentos, credenciais, argv completos, ambientes completos,
perfis autenticados nem logs de aplicações. A inspeção AST dos scripts de build
é engenharia de código, com referências literais e limites explícitos; expressões
dinâmicas permanecem por resolver. Nenhum dado privado entra em Git.

Os coletores nativos são telemetria da estação, não uma pipeline documental.
Extração/ingestão/indexação de conteúdos segue a PIF e conexões autorizadas;
não criar parsers ou conectores paralelos. O inventário de identidades PIF
observado não contém principal Sysworkspace: uma futura ingestão dos relatórios
pela PIF exige pedir a conexão/capacidade ao proprietário, sem reutilizar as
identidades Archive, Knowledge ou Trading.

`du` fornece alocação referenciada, repetindo extents reflink. Totais sobrepostos
não são somáveis. `recoverable_bytes=null` significa desconhecido. Compsize mede
extents físicos referenciados pelo conjunto, não os bytes que uma eliminação
libertará. Exclusivos BTRFS também exigem interpretar compressão/referências.
Usar a variação global de `btrfs filesystem usage -b` após uma intervenção
autorizada para medir o efeito físico, separando atividade concorrente.

`io_activity.write_bytes` mede escrita por processo na amostra; `wchar` inclui
escritas em cache. Não atribuir esses bytes a cada FD. `write-open` prova apenas
abertura para escrita. A série `growth.accounted_net_bytes` é uma diferença de
medidas `du`, separada da escrita, sem equivalência a crescimento físico.
PID reuse é separado por starttime; processos que terminam entre amostras e
ficheiros já fechados podem escapar. Não inferir orfandade por inatividade.

Estado: `~/.local/state/storage-governance`, 0700, JSON/SQLite 0600. Último JSON
e última medição profunda até 16 MB cada; SQLite até 32 MiB, 192 amostras/14 dias,
journal DELETE sem WAL crescente. `report` inclui a medição anterior com data.
Alertas são JSON/journal e notificações locais deduplicadas por seis horas;
falhas e fontes inacessíveis mantêm UNKNOWN.
Nenhum serviço é parado ou reiniciado por um alerta.

### Backups e journals de transação

```sh
storage-governance transactions          # resumo por classe
storage-governance transactions --json   # lista completa
```

Owners: gestor HOME (`~/.local/state/hyprland-setup/backups`, usado por
`history/rollback/recover --layer home`) e gestor system
(`/var/backups/fedora-hyprland`, journal 0644 legível sem sudo). Ambos são T1
internos em `governance.json`; `transaction_retention` define quantos manter e a
idade mínima. Classes:

- `required-for-recovery`: operação inacabada ou journal ilegível; `recover` depende dela.
- `current-rollback`: transação aplicada mais recente para pelo menos um alvo.
- `unrecognized`: snapshots manuais/legados sem journal; revisão manual.
- `recent`: dentro das N mais recentes ou da idade mínima.
- `expirable-candidate`: as restantes; só candidatas.

O relatório não apaga nada nem depende do SSD externo. Uma remoção exige lista
revista e autorização. Estes backups ficam no NVMe interno: protegem contra
erros de aplicação, **não** sobrevivem à perda do disco. A reinstalação parte
das fontes no Git e dos backups externos de dados.

## Builds e trabalho dos agentes

Antes de criar SDKs/targets, consultar a política e o inventário. T0 é sistema
crítico, T1 desenvolvimento crítico/offline, T2 artefactos regeneráveis, T3 dados
volumosos e T4 histórico/descontinuado. O tamanho ou nome cache não decide o tier.
Retenção depende de custo de reconstrução, publicação, rollback e dependências.

```sh
storage-governance build-run --project /PROJETO/windows --sdk-id HASH-REVISTO \
  -- /CAMINHO/INTERNO/cargo test --offline --locked --lib
# Reutilização explícita sem copiar um target quente já existente:
storage-governance build-run --project /PROJETO/windows --sdk-id HASH-REVISTO \
  --existing-target /PROJETO/.build/sdk/windows/target \
  --compatibility-lock /PROJETO/.build/podman-shared-mount.lock \
  -- /CAMINHO/INTERNO/cargo test --offline --locked --lib
storage-governance build-plan --project /PROJETO/windows
```

Identidade inclui rustc completo, Cargo, lockfile, configurações, flags, target,
perfil, features e SDK/linker revisto. `--isolation NOME` separa tarefas que não
devem partilhar outputs; a partilha deve ficar no mesmo domínio de confiança.
Cada bucket usa flock exclusivo, recibo de início/conclusão/erro e duração.
Cargo conserva os seus locks e fingerprints. Não exportar CARGO_TARGET_DIR
globalmente nem alterar Rustup/Cargo registry. Não partilhar um SDK mutável
entre domínios de confiança ou montagens de containers com relabels concorrentes.
Manter o lock legado do Coucou quando o workflow o usa.

O target novo vive em `.build/storage-governance` do workspace. Um target existente
é usado no lugar e nunca adotado para eliminação pelo wrapper. O recibo de uma
execução interrompida não autoriza cleanup. Ao concluir uma tarefa, consultar
build-plan e registar o destino dos artefactos/checkpoints. A política inicial
é revisão após 14 dias, sem eliminação automática. Eliminação exige lista exata,
dependências, reconstrução/rollback e autorização. Não usar cargo clean global.

Reutilização tem de ser medida: primeira e segunda execução, cache quente,
concorrência, bytes físicos e overhead. `sccache` não está instalado nem imposto:
adotá-lo exige ensaio no projeto, limite interno e medir compilação incremental,
path remapping, misses e linker. Não há promessa de ganho a partir de uma opção.

## Workloads externos

```sh
storage-governance configure-external --uuid UUID-REVISTO
storage-governance external-run -- COMANDO ARGUMENTOS
```

A identidade fica em external.json privado. O guard exige mountpoint exato,
UUID, EXT4 rw e número do dispositivo coerente; não cria pastas para simular
disponibilidade. `unshare --user --map-current-user --mount --propagation private`
fixa as montagens do filho e a identidade é revalidada dentro do namespace.
Um umount no anfitrião não expõe o diretório interno ao filho. Uma falha USB
mantém a referência ao filesystem e pode produzir EIO; não garante durabilidade
nem conclusão do workload. Não há fallback quando unshare falha.

Esta proteção só abrange comandos que usam o wrapper. Não declarar protegidos
os workloads antigos antes da integração pelo respetivo projeto. O diretório
subjacente do mountpoint tem hardening administrativo próprio:

```sh
pkexec /usr/bin/python3 -I "$HOME/sysworkspace/scripts/storage_mount_guard_admin.py" \
  --uuid UUID-REVISTO --action plan
# Após rever o plano, a operação autorizada muda só o diretório interno:
pkexec /usr/bin/python3 -I "$HOME/sysworkspace/scripts/storage_mount_guard_admin.py" \
  --uuid UUID-REVISTO --action apply
# Recuperação de owner/mode/ACL anteriores, se a pós-condição ainda coincidir:
pkexec /usr/bin/python3 -I "$HOME/sysworkspace/scripts/storage_mount_guard_admin.py" \
  --uuid UUID-REVISTO --action rollback
```

O helper requer autenticação nativa, valida o mount EXT4 e projeta o pai com
bind não recursivo num namespace privado root. Recusa alterar o diretório se
continuar no dispositivo externo. Journal root 0700/0600 guarda owner/mode/ACL;
o destino interno fica root:root 0000, impedindo travessia/escrita por utilizadores
quando o SSD falta. O root montado do EXT4 permanece inalterado. Não protege
escritores root, que continuam a precisar do guard. Não mudar o mountpoint ou
substituir o journal sem revisão/recuperação. O helper não muda fstab, udev,
GRUB, NTFS ou partições. Não aplicar BindsTo de um
mount do system manager num user service como se partilhassem o mesmo manager.

## VS Code offline

`internalize-vscode` prepara apenas a migração revista do antigo perfil Code em
Tesy/app-state/vscode. `--apply` copia para NVMe com rsync, materializa links
restritos à árvore Tesy, verifica checksums e usa renameat2 EXCHANGE. Recusa
ciclos, escapes, ficheiros especiais e VS Code aberto. Preserva origem e o link
antigo em `.config/.Code.internal-TIMESTAMP`; recibo privado no estado.
Para rollback, fechar VS Code e rever alterações locais posteriores antes de
trocar atomicamente o diretório pelo link retido. O perfil contém dados privados
e nunca é copiado para este repositório. A migração aumenta a ocupação interna;
é necessária para desenvolvimento sem SSD.

## Instalação e recuperação da integração

Fontes novas não concorrem com os alvos existentes do gestor HOME. Como files.json
continha alterações concorrentes, esta integração tem manifesto próprio e writer
nativo explícito; não aplicar outros grupos como consequência desta instalação.

```sh
# Rever fontes/manifesto; recusar qualquer destino já ocupado por outro writer.
ln -s "$HOME/sysworkspace/scripts/storage_governance.py" "$HOME/.local/bin/storage-governance"
systemctl --user link "$HOME/sysworkspace/domains/storage/systemd/"storage-governance-*.service
systemctl --user link "$HOME/sysworkspace/domains/storage/systemd/"storage-governance-*.timer
systemctl --user daemon-reload
systemctl --user enable --now storage-governance-audit.timer storage-governance-measure.timer \
  storage-governance-retention.timer
systemctl --user start storage-governance-audit.service
```

Serviço leve cada 30 min; medição diária às 12:45 com jitter e catch-up. Nice/IO
idle, CPUWeight/IOWeight baixos, memória/tarefas/tempo limitados. Lock comum recusa
auditorias concorrentes com rc75; não acumula trabalhos. systemd-analyze verify
e execução real devem confirmar compatibilidade. Timers não dependem do SSD.

Rollback: desativar/parar **estes três timers**, aguardar auditoria em curso,
remover apenas os seis links que apontam para estas fontes e o link da CLI;
daemon-reload. Preservar estado privado e dados dos projetos. Desativar a
monitorização não desfaz a migração Code nem apaga targets/relatórios.

## Retenção por regra (ficheiro ou pasta)

O utilizador escolhe um caminho e um limite; a partir daí o timer
`storage-governance-retention` (cada 15 min) aplica a regra sozinho:

```sh
storage-governance retention add tmp-tesy ~/caminho --max-age 48h --every 1h          # pré-visualizar
storage-governance retention add tmp-tesy ~/caminho --max-age 48h --every 1h --write  # ativar
storage-governance retention preview tmp-tesy    # o que sairia agora; não apaga
storage-governance retention run tmp-tesy        # executar já
storage-governance retention list                # estado, última e próxima execução
storage-governance retention history tmp-tesy    # recibos
storage-governance retention pause|resume|remove tmp-tesy --write
```

As regras ficam em [retention-rules.json](policies/retention-rules.json) (Git,
com `@HOME@`); commitar a alteração. Ativar uma regra autoriza execuções
automáticas só para aquele caminho e aquelas condições; recibos e última execução
ficam em `~/.local/state/storage-governance/retention/<id>/` (200 recibos).

- A idade conta-se desde a última modificação (`mtime`). `--max-age` remove os
  ficheiros mais antigos que o limite; `--max-size` (bytes alocados) remove depois
  os ficheiros elegíveis mais antigos até ficar abaixo do limite. Com ambos,
  aplica-se primeiro a idade e depois o tamanho.
- Nunca saem: ficheiros modificados há menos de 10 min, abertos por um processo
  (`/proc/*/fd`; âmbito `partial` quando há processos ilegíveis), com hardlinks,
  symlinks (nem os seus destinos), outros filesystems e ficheiros de outros donos.
  Diretórios ficam. Se os protegidos impedirem o limite, o recibo mostra
  `bytes_over_limit`.
- `--release-marker NOME`: só ficheiros abaixo de um diretório com esse ficheiro
  (o produtor declara que terminou). `--verified-copy CAMINHO`: só ficheiros com
  cópia de igual tamanho e SHA-256 nesse caminho do SSD configurado
  (`configure-external`, UUID validado); com o SSD ausente tudo é conservado.
- Perfil `tesy-tmp` (contrato em PedroMglo/Tesy#53): raiz
  `/var/tmp/tesy-retention/released/<campanha>/`, marcador `.tesy-released-v1`
  por campanha (um marcador na raiz nunca liberta nada), espelho verificado em
  `/mnt/sdisk-ssd-ext/Tesy/outputs/retention/<campanha>/`, 48 h, 10 GiB, cada hora.
  O Tesy cria a cópia e publica o marcador; o sysworkspace só verifica e remove.
- Recusa raízes que sejam/contenham HOME, `~/.local/state`, o checkout, caminhos
  críticos ou recursos T0/T1, ou que fiquem dentro de caminhos críticos.

## Aceitação da missão

A implementação e um teste unitário não demonstram a missão integral. São
obrigatórios: baseline físico/compressão/ficheiros; destino e retenção dos
produtores; builds Coucou e concorrência; Python e agentes offline; SSD presente,
ausente e falha segura; preservação de dados; suspensão/retoma e reboot reais;
commit assinado e evidência final por requisito. Ensaios de ausência num namespace
são identificados como simulação, não teste de desconexão física. Nunca provocar
falhas USB durante workloads ou reiniciar a estação sem coordenar a sessão.
O [registo de aceitação](ACCEPTANCE.json) conserva requisitos abertos e evidências.
`storage-governance validate-offline` executa os ensaios descartáveis sem rede,
SSD presente e oculto apenas no namespace, preservando o mount do anfitrião.

## Integrações aplicadas e limites de aceitação

TESY: código, Git independente, `.deps` e venv recriado no caminho canónico
`~/Projects/Tesy` ficam internos. O ADR 0005 do projeto regista a decisão.
O original externo, modelos, campanhas e builds históricos ficam preservados;
o recibo privado `tesy-publication.json` identifica o link de rollback.
`tesy-ssd` mantém pip/uv/npm/bytecode e XDG internos, valida a identidade EXT4
e fixa os mounts no namespace antes de chamar o helper de dados do projeto.
Não alterar pesos, quantização, controlos científicos ou a plataforma PIF.

Coucou: `AGENTS.md` e `STORAGE.md` do projeto orientam os próximos agentes.
SDKs e fontes dentro de targets antigos são inputs protegidos. `build-run`
serializa o target existente entre diferentes identidades, além do lock legado.
Amostras reais offline: duas compilações completas de cerca de 303/299 segundos
e reutilização estável de 0,36 segundos. A causa da invalidação inicial não foi
demonstrada; sccache não foi instalado sem benefício medido.

A proteção administrativa usa `scripts/storage_mount_guard_admin.py`, autenticação
`pkexec` e um namespace root privado. Protege exclusivamente o diretório
interno sob `/mnt/sdisk-ssd-ext`. O alias MOSAIC foi mandado retirar pelo
proprietário; seguir `MOSAIC-RETIREMENT.md`, sem manter um guard para esse alias.
`--action plan|apply|rollback` exige o UUID EXT4 já montado e preserva owner/mode/ACL
em `/var/lib/sysworkspace-storage-governance/underlay*.json`, root 0700/0600.
A recuperação usa UUID BTRFS, FSROOT e inode, porque st_dev pode mudar entre boots.
Journals schema 1 exigem `--adopt-underlay-uuid UUID_INTERNO_REVISTO` uma única vez.
A projeção não desmonta o SSD e os dados ocultos não são eliminados. Processos
root e consumidores ainda não integrados continuam a precisar do seu próprio guard.

`audit --producers` consulta apenas contratos nativos e metadados selecionados.
Um PASS antigo não é backup atual; Postgres rc=2 com JSON STALE/MISSING é um
resultado válido e gera alerta. A falha PIF foi encaminhada ao proprietário em
https://github.com/PedroMglo/PIF/issues/24, sem alterar core/deployment.

Remoção autorizada: apenas os 1.038 caches Mesa do plano SHA256
`7f0f3954586a6dfa4f9ffc20358320d233507fc5fbedb7cb18fb98cba47e63b9`.
Foram removidos 152.505 inodes (ficheiros e diretórios). A redução global BTRFS
observada foi 2.557.911.040 bytes, com atividade concorrente; não é uma atribuição
exclusiva. Perfis, fontes, SDKs, targets, checkpoints e a reciclagem foram preservados.

`ACCEPTANCE.json` conserva o estado por requisito. Testes com SSD oculto e sem
rede em namespaces descartáveis não provam desconexão física, suspensão ou reboot.
Não executar esses eventos no anfitrião durante workloads ativos.
