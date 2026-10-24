# Adoção final no Fedora ativo — 24-10-2026

Estado: **adoção seletiva aplicada e verificada no anfitrião**.
Esta adoção é seletiva. As fontes autoritativas continuam nos domínios Git e os
destinos nos caminhos exigidos pelo Fedora; não se criam symlinks privilegiados
para o checkout nem se apagam cópias, backups ou dados pessoais por heurística.

## Seleção e decisões

| Âmbito | Decisão e efeito |
| --- | --- |
| Pacotes base | Os 130 RPM dos grupos desktop-base/gestao e 15 Flatpaks declarados estão presentes. Sem instalação, remoção, atualização ou transação DNF. A atualização offline preparada permanece fora desta intervenção. |
| Ferramentas globais | 74 ferramentas declarativas presentes; pedidos Python/origens uv revistos correspondem. Não executar as aplicações para comprovar presença. Ambientes de projetos permanecem externos. |
| HOME | Dos 196 alvos, 49 DMS/Coucou/Mochi e três integrações preservadas ficam excluídos. Aplicação dos outros 144 pelo gestor existente: apenas um comentário de kitty.conf mudou; 143 têm comparação local conforme e um namespace externo é preservado sem seguir o link. |
| Repositórios | Dos 19 destinos públicos, 16 coincidem; dois RPM Fusion nonfree diferem apenas numa linha vazia final e passam a verificação RPM local; vscode.repo opcional está ausente. O hook recusou conservar a linha vazia nas fontes; a tentativa foi retirada. O bootstrap continua estrito e recusaria esses dois ficheiros existentes. Nenhuma escrita nativa ou transação de pacotes. |
| Sysctl | Retirar apenas vm.swappiness=20 repetido de 99-sys-config-performance.conf; o valor permanece em 99-swappiness.conf. Manter vm.vfs_cache_pressure=100. Sem chamada de sysctl ou restart de systemd-sysctl. |
| PAM greetd | O utilizador aprovou especificamente aplicar a política password-auth do Git, após explicação da alternativa password/chave e das integrações opcionais GNOME Keyring/namespace/sepermit. Não selecionar outro perfil authselect ou alterar sudo, inscrições e chave. |
| Unidade Ollama | O utilizador aprovou especificamente adotar a unidade base do Git sem reiniciar. Só a opção PATH difere. Daemon-reload renova a unidade carregada para próximos arranques; o processo atual conserva o seu ambiente. Não consultar modelos ou alterar dados/drop-ins de projetos. |

As três integrações HOME preservadas são binds.lua, plugins.lua e spatial/Theme.qml
nos respetivos caminhos declarados em manifests/files.json. Não se conciliam
DMS/Coucou/Mochi nem AI Local/Symbiont. LinuxToys permanece instalado. A análise
física da dock fica como acompanhamento separado, para o fim, sem bloquear esta
entrega, por instrução posterior do utilizador.

## Preflight e mecanismo

HOME usa plan/apply do gestor original, com seleção exata de alvos e perfil
original. O diff de Kitty foi comparado também sem comentários/linhas vazias:
as opções operacionais são iguais. A aplicação guardou um journal schema=3;
a segunda aplicação não alterou nada e o preflight de rollback passou. Não houve
reload do compositor ou execução de scripts capturados.

A transação system é produzida por system.transaction para performance, session
e ollama-service, filtrando **apenas** estes destinos:

- `/etc/sysctl.d/99-sys-config-performance.conf`
- `/etc/pam.d/greetd`
- `/etc/systemd/system/ollama.service`

As ações são substituídas pelo único daemon-reload que observa /etc/systemd/.
Não executar os três grupos completos: performance renovaria globalmente os
sysctl e session incluiria recursos que não pertencem a esta adoção. Não se cria
um novo motor de escrita; o payload selecionado passa pelo system_root.py
inalterado, com o lock, preflight, backup, journal e recuperação legados.

Antes da escrita, verificar hash do helper e bytes/inode/modo/owner/mtime dos três
inputs contra a proposta revista. Uma mudança concorrente interrompe a adoção.
O parser da unidade passou em Bubblewrap. authselect check passou, sem nouserok
para U2F no perfil custom/vfoc-yubikey; os módulos PAM necessários estão presentes.
namespace.conf não contém regras ativas e não há entradas *.conf em namespace.d.
Não se leram inscrições ou mapas da chave.

A consulta nativa systemd-analyze cat-config, filtrada apenas para as duas chaves
numéricas, confirmou os mesmos valores persistentes 20/100 antes/depois da remoção
da repetição. Não avalia todos os sysctl do computador. O ensaio em raízes
temporárias passou aplicação, idempotência, rollback, falha após publicação e
recover depois de interrupção; sem chamadas systemctl/sysctl/semodule/mount.
O payload final dos três ficheiros passou também essas três sequências em raízes
temporárias, com comandos/parser/restorecon simulados: publicação/idempotência/
rollback, falha após publicação com reversão automática e corte com bloqueio do
novo writer seguido de recover. Esse teste do protocolo não é prova de login.

A primeira invocação privilegiada foi recusada antes do preflight de escrita:
o guarda local comparava o mesmo modo 0644 como string e inteiro. Os três
snapshots continuavam exatos; corrigiu-se apenas a representação no invocador
local, preservando o resultado falhado. O helper de produção não foi alterado.

## Resultado e recuperação

A transação system terminou com status=done, três ficheiros alterados e apenas
daemon-reload executado. As fontes, modos 0644 e root:root correspondem nos três
destinos. O Ollama permaneceu active/running com MainPID=1411 antes/depois; os
valores kernel continuam vm.swappiness=20 e vm.vfs_cache_pressure=100. Não se
reiniciou o servidor, consultaram modelos ou modificaram drop-ins externos.

A verificação posterior confirmou 144 alvos HOME segundo as suas políticas,
incluindo a preservação externa; 31 ficheiros system foram lidos de novo e
correspondem. Os quatro ficheiros protegidos conservam a prova autenticada de
18:12 UTC, anterior a esta transação, que não lhes escreveu; não se apresentam
como uma nova leitura. As seis intenções de ativação correspondem, as 30 unidades
selecionadas estão carregadas/mascaradas como esperado e sem NeedDaemonReload.
Os 12 verificadores determinísticos passam, authselect check passa e SELinux
permanece Enforcing. A consulta passiva dos 23 tipos anteriormente alinhados não
propõe alterações. Doctor encontra catálogo válido e nenhuma recuperação pendente
nos históricos legíveis; não é prova de toda a máquina.

Uma primeira consulta passiva usou alvos HOME relativos a partir do checkout e
foi recusada por ausência desses caminhos. Foi repetida com os caminhos absolutos
corretos; ambos os resultados ficam privados. Não se fez relabel nessa consulta.

O backup HOME desta aplicação está em
`~/.local/state/hyprland-setup/backups/repo-20261024-210103-6dfpt1o0`.
Para consultar o preflight sem repor nada:

```sh
python3 scripts/manage.py rollback --backup \
  ~/.local/state/hyprland-setup/backups/repo-20261024-210103-6dfpt1o0 --dry-run
```

Rollback HOME exige o estado pós-aplicação ainda esperado. Remover --dry-run
efetua a reposição dessa transação, não de toda a conta. O backup system é
`/var/backups/fedora-hyprland/20261024-211145-ke7_6s6r`; consultar o journal antes
de executar a recuperação. A CLI central mostra o comando sem o executar:

```sh
./sysworkspace rollback --layer system \
  --backup /var/backups/fedora-hyprland/20261024-211145-ke7_6s6r
```

Acrescentar --execute apenas para a reposição revista. O rollback repõe os três
ficheiros com daemon-reload; não reinicia o Ollama nem reavalia os sysctl. Uma mudança
posterior na autenticação exige nova revisão antes de restaurar o PAM anterior.
Interrupções usam recover, como em [RECOVERY](../RECOVERY.md).

Planos, guardas e resultados privados ficam em
local/final-native-adoption-20261024/, com permissões restritas e fora do Git.
As [provas por cenário](../VALIDATION.md) mantêm os seus hashes e limites: não
equivalem a uma instalação conjunta, login gráfico físico/YubiKey, inferência
GPU, toda a política VPN ou recuperação de dados. Não se faz logout/reboot ou
teste destrutivo da rede ativa para fechar esta entrega.
