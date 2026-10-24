# ADR 0027 — Input Zram isolado e ativação diferida

Estado: aceite em 24-10-2026; prova nativa registada separadamente.

## Problema e opções

O input administrativo Zram tinha apenas observação. A revisão pública selecionou
ram / 2 e zstd, mas adicionar o ficheiro ao gestor atual dispararia daemon-reload
pelo watch /etc/systemd/. Isso pode executar geradores. Alterar globalmente o watch
mudaria o comportamento dos grupos existentes. Um symlink privilegiado para o Git
acoplaria boot, disponibilidade da worktree, ownership e SELinux.

Compararam-se manter só a referência externa, usar um playbook Ansible dedicado,
ou estender o gestor transacional. Ansible oferece templates/check/diff maduros,
mas um novo writer teria de integrar os locks, backups, atributos e recuperação
após interrupção já existentes. Para este único input a extensão file-only é
menor e conserva essas garantias; Ansible mantém o piloto de leitura/renderização,
sem concorrência sobre o destino. Não se cria um segundo gestor de memória/swap.

## Decisão

Fonte física no domínio hardware, mapeamento source/target no manifesto único e
pacotes opcionais separados. O componente reúne fonte, consumidor vendor,
referências externas, consulta e recuperação. O input é gerido; os dispositivos,
outputs, drop-ins e kernelargs não são adotados. Sem relações de geração inventadas.

O contrato activation=deferred exige default=false, ausência de ações/probes na
definição e seleção de um único grupo. O coordenador rejeita misturas antes de
consultar unidades/ficheiros. A fonte tem validação zram-input, destino canónico,
root:root 0644 e capture=false. O helper root valida independentemente um único
ficheiro/grupo, sem ações, e o mesmo subconjunto fechado, sem eval ou subprocesso.
Não executar o gerador no preflight, porque a linguagem completa suporta comandos.

A extensão não solicita reload/restart/swapoff/reboot. Não impede consumidores
externos de lerem o input. Repor ficheiros não repõe memória; pacotes têm os seus
próprios scriptlets/efeitos. Os limites e os valores aceites estão no
[guia autoritativo](../../domains/hardware/ZRAM.md), sem uma segunda gramática.

## Compatibilidade e migração

Os doze payloads anteriores e a seleção default foram comparados e permanecem
iguais. Não mudam versão das transações, formatos de journal, locks, diretórios
de backup ou destinos Linux. Código, novo contrato e manifesto são uma unidade
de atualização. O helper anterior recusa o novo validation antes de escrever;
um ensaio temporário também recuperou o journal file-only com esse helper.
Isso não autoriza aplicar novos manifestos com código antigo. Um downgrade deve
retirar novo grupo/entrada/requisitos juntamente com o código e preservar backups.

A prova anterior dos doze grupos mantém os seus hashes e datas; compatibilidade
de payloads e testes não se apresentam como nova execução dessas VMs com o helper
alterado. Zram tem cenário próprio, cinco boots, consumidor RPM assinado, política
pública, rollback, interrupção e recuperação da baseline. Nenhuma migração ou
ativação no anfitrião é parte desta implementação.

## Consulta do contrato com SourcePath não reportado

O catálogo associa agora o input declarado ao output suportado por uma relação
própria, uses-declared-generator-input, com âmbito explícito e effective=false.
SourcePath continua desconhecido. Preencher esse campo a partir do nome do
generator inventaria uma observação; manter só o componente impedia localizar a
fonte ao consultar a unidade. O adaptador do tipo zram resolve essa lacuna sem
outro scanner ou writer.

generated_inputs em capture-policy.json declara preservação dos inputs externos;
a fonte gerida e o mapa de caminhos derivam dos manifestos existentes. Só a
combinação suportada de output dinâmico, evidência completa, fonte com validação
declarada e grupo diferido produz a revisão administrativa. O plano/preflight
valida os bytes; esta consulta não os interpreta. Escritores adicionais reabrem-na.
Isso não certifica conteúdo/precedência/execução nativos, autentica o RPM ou
converte o runtime em desired. A relação serve consulta, sem expandir deployment.

O tipo novo é recusado pelo leitor anterior: atualizar/reverter código e decisão
em conjunto. Retirar a decisão reabre a revisão sem qualquer rollback nativo.
Não mudam helpers privilegiados, payloads, transações, locks ou recuperação.
