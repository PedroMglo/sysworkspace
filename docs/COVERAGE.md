# Cobertura e evolução

A organização física das fontes declaradas está concluída; a adoção declarativa
integral do Fedora ainda não. `./sysworkspace coverage --live --json` distingue
fontes, observação, origem conhecida e responsabilidade pendente. O resultado
refere-se apenas aos recursos declarados/auditados, nunca ao sistema todo.
O [contrato integral](DELIVERY.md) conserva os doze critérios de aceitação.

| Área | Declarativo / proprietário | Observação e verificação | Lacuna restante |
| --- | --- | --- | --- |
| HOME/desktop | manage, fontes em domains, fragmentos INI/JSON e perfis | hashes/modos; Fedora isolado com restauro, idempotência e rollback, também após reboot em VM | preferências parciais; sessão gráfica e diretórios externos fora do ensaio |
| Rede própria | system, fontes networking e manifesto | regras próprias via rede; zonas permanent/runtime e listeners Cockpit; fontes/enablement | políticas nftables/VPN/serviços e conectividade ainda sem verificador completo |
| Pacotes/repos/chaves | packages, fontes declaradas no manifesto | RPM/DNF cacheonly, Flatpak; hashes/modos/owners de repos/chaves | disponibilidade de versões; origens manuais e builds não verificados só por presença |
| Tooling global | tooling por tipo | presença/origem de extensões/uv/npm; Python user via RECORD; versões informativas | metadados Python são observação; origens autónomas/ambíguas por rever; projetos excluídos |
| Serviços/timers | ações system.json; links .wants/.requires e máscaras HOME explícitos; ficheiros por gestor | responsabilidades por âmbito, origem RPM, relações declaradas/efetivas; entradas e generators documentados para saídas geradas | intenção não inferida de [Install]; runtime, política das entradas e restantes overrides não são assumidos conhecidos |
| PAM/YubiKey/SSH/SELinux | grupos manuais, fontes security e hardware | authselect, enforcement, permissões, campos SSH, nomes Polkit, visudo e resumo SELinux | inscrições privadas e efeitos completos exigem procedimento próprio |
| Boot/kernel | ferramentas Fedora conservam a gestão; requisitos pontuais declarados | boot/inspect/paths: runtime, inputs kernel-install, literais GRUB e BLS anonimizado, com leituras parciais explícitas | não resolve bootloader/precedência/UKIs; reconstrução e recuperação por media não provadas |
| Hardware/energia | grupos opt-in, overrides e variantes | sysfs GPU, power, dois escalares sysctl derivados das fontes, udev, blocos/montagens | runtime não prova precedência externa/persistência; driver, suspensão e hardware de destino exigem validação própria |
| Containers/VMs | instalação global e referências do host | serviços e integração; workloads excluídos | projetos conservam Compose, redes, volumes, imagens e dados |
| Storage/contas | preferências storage; restante observado | mounts/fstab selecionados, contas/grupos sem shadow | UID/ACL/mounts/contas não são adotados automaticamente |

## Evidência atual

A [migração física](adr/0002-complete-source-domains.md) abrange onze domínios.
A [conciliação revista](adr/0003-reviewed-reconciliation.md) incorpora as fontes
anteriores de d5e1da6, preserva fixes de main e acrescenta integração global sem
copiar código/ambientes dos projetos. Os históricos originais permanecem intactos.
Há **234 referências de fontes, 232 origens distintas e três variantes portáteis**,
zero fontes legadas ou órfãs. A contagem inclui receitas de proveniência; partilhas
intencionais Copilot/Gemini não são cópias independentes. Os manifestos são autoritativos.

A CLI global foi instalada seletivamente nos dois alvos declarados, com backup e
verificação fora do checkout; a reaplicação foi idempotente. As fontes conciliadas
agora estão preparadas no worktree. O launcher foi depois reforçado com Python
isolado e reaplicado só nesse destino, com backup e idempotência; o apontador ficou
inalterado. O utilizador autorizou entretanto commits assinados e publicação das
etapas estáveis, continuando o desenvolvimento depois de cada publicação.
As restantes fontes conciliadas não foram aplicadas em massa.

A auditoria tem **41 sondas explícitas**, mais cinco diagnósticos privilegiados
fixos de leitura. A baseline confirma origem RPM para **935 unidades de 226 pacotes**,
sem publicar caminhos HOME/projetos. Templates e providers repetidos são tratados;
85 consultas de propriedades ficaram indisponíveis, separadamente da origem RPM.
RPM owner/summary não prova propriedade de overrides nem intenção de ativação.
A observação foi repetida e conserva as mesmas 935 origens únicas. Acrescenta um
caso ambíguo separado: systemd-network-generator.service associa-se a systemd-networkd
e systemd-udev. Ambos são apresentados sem escolher um owner ou adotar configuração;
ambiguous_rpm_origins=1 conserva a pendência e o total de revisões continua 225.
Os 200 nomes de executáveis têm agora metadados sanitizados explicitamente capturados
em manifests/observed/executables.json. Destes, 150 têm os âmbitos publicados revistos;
50 conservam origens por confirmar. Com as 174 revisões anteriores e a unidade de
autostart Coucou agora observada, há **225 recursos para revisão** no catálogo
offline. Os nomes vêm das declarações
ou de observações publicadas; não significam 200 programas instalados. A captura
produz 160 relações de fornecedor e 55 distribuições Python observadas, sem adotar
instalações. `binary` obtém evidência live; só `--write` publica a seleção sanitizada.
`coverage --pending --json` lista IDs, dimensões e a consulta sugerida.

A captura selecionada generated-units publica **25 unidades**: sete com entrada
/etc/fstab, 16 autostarts (cinco entradas HOME declaradas, onze inputs globais com
origem RPM) e duas sem SourcePath. As referências Documentation identificam quatro
generators; não provam execução histórica. As saídas confirmadas são DYNAMIC;
as revisões passam a incidir nas entradas e na intenção, sem se fecharem
automaticamente. A leitura foi completa no âmbito selecionado, com **um metadado
stale** de Coucou conservado e nenhum reload. Esse aviso continua pendente separado
das 225 revisões. `generated --check` permite repetir a verificação de leitura.

`inspect --live` acrescenta atribuição lexical de FragmentPath/DropInPaths aos
destinos declarados, sem abrir conteúdos. A revisão dirigida das outras 21 unidades
obteve metadados de caminhos completos para 20, incluindo duas máscaras; dez
fragmentos/máscaras e três drop-ins corresponderam a declarações. Ficaram 28
referências não inspecionadas: 17 vendor, quatro system-local, seis account/external
e uma runtime. As categorias são locais de caminho, não prova de origem RPM.
Quatro snapshots de relações permaneceram incompletos (template, máscaras e unidade
não encontrada); isso não prova ausência de configuração. Não houve declarações
não reportadas nas unidades loaded com metadados completos. As revisões continuam
abertas: correspondência lexical não valida conteúdo nem a política restante.

As cinco sondas privilegiadas passaram numa chamada autenticada autorizada:
tabelas nftables, campos SSH selecionados, nomes Polkit, sintaxe sudo e resumo de
módulos SELinux. A baseline sanitizada em manifests/observed/security.json é datada;
não substitui uma verificação live nem prova todas as regras/autorizações efetivas.
Sem credenciais em cache, a consulta comum continua indisponível, sem abrir diálogos.

## Aceitação e limites

Consultar: list/inspect/paths/dependencies, com JSON e grafo. Comparar: drift
selecionado com unknown/excluded. Simular: planos e dry-run dos gestores.
Recuperar: [RECOVERY](RECOVERY.md), backups/journals legados e testes de conflitos.
Pacotes MANUAL, como Coucou, são preservados e requerem restauro próprio antes de
apply quando ausentes ou incompatíveis em modo locked; presença não prova build.

O [ensaio rootless Fedora 44](../automation/testing/README.md) comprova restauro
portable, idempotência, launcher, rollback, construção de 31 payloads privilegiados
sem instalação e suite. A [VM Fedora](../automation/testing/VM.md) acrescenta
instalação real de journald, persistência após reboot, rollback HOME/sistema e
recover de uma interrupção de processo seguida de novo reboot, com renovação do
serviço ativo. A falha encontrada e a correção estão no [ADR 0004](adr/0004-recovery-after-reboot.md).
Resultados e contagens datados ficam na auditoria, evitando apresentar uma suite
anterior como prova do código atual. Não valida PAM efetivo, drivers, bootloader,
contas/storage nem todos os grupos; não toca nas políticas críticas do anfitrião.

## Próximas provas necessárias

1. Rever origem, finalidade e propriedade dos recursos pendentes. Não promover
   observações automaticamente a estado desejado.
2. Completar relações systemd efetivas e verificadores determinísticos das regras
   próprias de rede/segurança, distinguindo política persistente de runtime.
3. Preparar/provar procedimentos de reconstrução e recuperação de boot, contas,
   armazenamento e hardware; inscrições e identidades conservam gestão privada.
4. Alargar a instalação real dos grupos por perfil/hardware na VM descartável,
   incluindo falhas e recuperação; journald/HOME portable já têm essa prova limitada.
5. Ansible de escrita apenas para recurso global concreto sem gestor adequado,
   com plan/backup/rollback e sem concorrência. UI/monitorização exigem benefício medido.

Detalhes datados e resultados de cada etapa estão na [auditoria](AUDIT-2026-10-20.md).
Diferenças contra qualquer branch não autorizam restaurá-la indiscriminadamente
na máquina em utilização. Merge e mudanças críticas continuam sem autorização.
