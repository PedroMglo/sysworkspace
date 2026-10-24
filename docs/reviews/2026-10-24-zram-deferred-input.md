# Zram declarativo sem ativação e LinuxToys preservado — 24-10-2026

O input público Zram passa a fonte física do domínio hardware, com aplicação
transacional opt-in para o destino Linux. LinuxToys mantém a instalação por
cancelamento explícito da remoção; não existe uma ação pendente na fila offline.
Não houve mudança persistente de configuração no anfitrião, commit ou publicação.

## Alterações e compatibilidade

[Zram](../../domains/hardware/ZRAM.md) tem fonte Git de 57 bytes, grupo isolado
activation=deferred, root:root 0644 e capture=false. O novo validador partilhado
entre plano, check e preflight aceita só o subconjunto público fechado, sem
executar o gerador. O helper root repete o contrato, recusa mistura de grupos,
ficheiros, ações, aliases lexicais e metadados indevidos. Assim evita o
daemon-reload que o watch anterior faria ao introduzir um input /etc/systemd.
[Decisão, alternativas e migração](../adr/0027-deferred-zram-input.md).

Os doze payloads anteriores e os grupos default foram comparados e permanecem
iguais. O helper anterior recusa zram-input antes de escrever; também recuperou
um journal file-only novo num diretório temporário. Não mudam versões de journal,
locks, caminhos legados ou destinos Linux. A prova nativa antiga desses doze
grupos conserva os seus hashes/datas; não se apresenta como nova execução com
o helper alterado. O grupo Zram tem prova atual própria.

A política [LinuxToys](../../domains/automation/LINUXTOYS.md) exige todos os
registos RPM publicados com motivo User e classe external-application antes de
projetar a revisão administrativa. Falta ou contradição reabre a revisão. Não
cria requisito de instalação, writer de outros recursos ou leitura do registry.
O diagnóstico RPM selecionado confirmou 7.7.1-1 instalada; não houve transação DNF,
consulta adicional da fila offline ou execução da aplicação.

## Provas isoladas

O gerador nativo aceitou o input num sandbox Bubblewrap, com RAM/cmdline
sintéticos, criação de dispositivos desativada pelo modo de teste, sem HOME,
rede ou sysfs do anfitrião. Gerou a unidade swap e bindings; isso não prova setup.

O run 435daa9b931440568b887b0d3c194bb6 passou cinco boots/quatro reboots em
Fedora 44 SELinux enforcing. A árvore VM foi 4d7355b6705c381f05c130b2e836e73f8f1c3c18;
os helpers, fontes, manifestos e fixture mantêm os bytes dessa prova na árvore
final testada. Confirmou:

- Aplicação idempotente do input, backup privado e swap ativo inalterado.
- Consumo nativo de ram / 2 e zstd após reboot; rollback do ficheiro/modo sem
  mudar o dispositivo carregado; ram / 4 sintético consumido no reboot seguinte.
- Interrupção de processo após escrita, deteção do journal após reboot e
  recuperação do input anterior, preservando o swap então ativo.
- Ausência original do input reposta, runtime original no último boot e baseline
  de pacotes do cenário (após bootstrap partilhado) preservada. Os dois RPMs Zram
  já existiam nas versões fixadas: identidades/assinaturas foram verificadas,
  sem instalar/remover esses pacotes ou provar uma transação de reinstalação.

As credenciais temporárias da VM foram removidas e a imagem base não foi alterada.
Não se provam pressão de memória, páginas recuperadas, writeback, hibernação,
precedência integral de inputs ou comportamento físico desta estação.

## Validação e correções

A primeira integração detetou quatro fixtures antigas sem definições de grupos.
Foram completadas, preservando as asserções de segurança. O ensaio em contentor
juntava todos os grupos; agora constrói cada transação separadamente e mantém
cobertura dos 35 destinos. Um teste garante essa enumeração completa/isolada.
Corrigiu-se também a leitura do campo command no teste da CLI. Nenhum controlo
foi desativado, dispensado ou substituído por sucesso artificial. Logs da falha
inicial ficam privados e distinguem-se dos resultados seguintes.

A árvore eba2498d7f3e2e0f0400f76a56c52c4b97ec29b8 passou:

- 1776 testes nativos em 198.494 s, sem dispensas; Fedora isolado:
  1776 em 147.767 s, 30 dispensas. O contentor validou HOME, idempotência,
  rollback, launcher em checkout arbitrário e 35 payloads, sem aplicar system.
- 41 testes dirigidos de Zram, fstab, paths, fontes e reconstrução; 19 de política
  RPM. Incluem preflight independente, injeção de comandos, modos/ownership,
  grupos misturados, ausência de ativação, rollback, conflitos e interrupções.
- check.py, Ruff dos Python alterados, política, Gitleaks índice/histórico,
  Bandit, Actionlint, Zizmor, ShellCheck e o gate de performance existentes.
- Benchmark: restauro 2.6029 s/diff 0.0654 s, dentro do contrato.

inspect/paths/plan e preview JSON passaram a partir de /tmp. O plano real só
consultou o input declarado; não chamou o gerador ou ativou swap. São 2486 recursos,
2241 relações e 250 referências/247 fontes em onze domínios. Há 17 revisões
reportadas/16 sem Coucou: oito nomes, sete unidades e um pacote; 65 decisões RPM
administrativas são outra dimensão. Declarados 13 grupos/35 destinos; uma prova
com o helper atual e doze provas nativas anteriores com payloads equivalentes.
Isto não certifica reconstrução integral do Fedora. P1, P2, decisão PAM e entrega
Git continuam pendentes. Os relatórios/provas privados têm prefixo zram-* e
linuxtoys-retention- em local/. HEAD mantém-se 9d9808c; commits suspensos.
