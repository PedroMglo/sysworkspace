# Contrato de entrega integral do Fedora

O objetivo é gerir e compreender a configuração persistente do anfitrião e da conta,
com uma fonte Git por recurso. Dados, credenciais e ambientes de projetos conservam
a sua gestão. Este contrato conserva o âmbito integral enquanto as entregas progridem.
Um catálogo navegável, zero diferenças num subconjunto ou CI verde não provam a
entrega integral. `coverage.complete` refere-se apenas ao âmbito que o comando
declara, nunca à totalidade deste contrato.

## Critérios de aceitação

| Critério original | Evidência atual | Estado / prova ainda necessária |
| --- | --- | --- |
| 1. Consultar componentes | list/inspect/audit/owners, proveniência RPM/uv/npm/Python user e captura sanitizada datada em manifests/observed | parcial: 50 origens de executáveis, outras origens manuais e finalidades específicas ainda pendentes; metadados não provam bytes |
| 2. Encontrar ficheiros | paths, fontes em onze domínios, boot externo e inspect --live que relaciona caminhos carregados com destinos declarados | implementado para os declarados/documentados; restantes caminhos mantêm-se não inspecionados |
| 3. Identificar o gestor | contratos em OPERATIONS; responsabilidades de ficheiros, links/ações, runtime, origem RPM e entradas de unidades geradas | parcial: política das entradas, restante configuração e origens manuais exigem revisão; origem RPM não prova propriedade de overrides |
| 4. Consultar dependências | fontes com evidência e snapshots systemd por unidade/componente, entrada/saída e Mermaid | parcial: leitura limitada aos membros e propriedades selecionados; não atribui cada relação a um ficheiro nem cobre toda a máquina |
| 5. Identificar o versionado | manifestos e classes do catálogo | implementado no âmbito declarado; observação não é requisito |
| 6. Identificar observado sem gestor | discover e coverage --pending | mecanismo implementado; revisão dos casos concretos pendente |
| 7. Comparar desejado/real | drift HOME/sistema/enablement/pacotes/repos/Flatpak/tooling, seis checks de rede e dois sysctl derivados das fontes | parcial: regras próprias/zonas/socket e escalares kernel selecionados; restantes políticas efetivas, boot/contas/storage continuam pendentes |
| 8. Simular alterações | gestores, seleção de camadas/grupos/alvos e dry-run privilegiado | implementado com limites; não garante efeitos futuros de pacotes/serviços |
| 9. Consultar rollback | RECOVERY, journals legados, testes de conflitos e recuperação real após reboot em VM | implementado HOME/sistema; runtime legado pode exigir revisão; pacotes/tooling têm recuperação própria |
| 10. Reconstruir em isolamento | contentor Fedora 44 com HOME/suite/31 payloads; VM com HOME portable, instalação real de journald, idempotência, dois reboots, rollback e recover após interrupção | comprovado nesse âmbito; bootloader, contas, storage, hardware e restantes grupos não estão provados |
| 11. Evitar regressões | suite, scanners, CI Python 3.12/3.14 e benchmark | verificar em cada alteração; testes não provam sozinhos a entrega integral |
| 12. Extensibilidade | fontes por domínio, mapeamentos e metadados autoritativos | implementado para tipos existentes; novo tipo exige adaptador e testes |

## Cobertura do sistema e integração

SO/kernel/boot, contas/permissões/PAM/Polkit, pacotes/aplicações manuais, rede e
DNS/VPN/firewall/routing, segurança/atualizações, containers/virtualização do host,
hardware/energia/storage e desktop/conta pertencem ao objetivo. [COVERAGE](COVERAGE.md)
separa gestão, observação e lacunas por área. Sondas privilegiadas selecionadas não
provam todos os efeitos de autenticação, firewall ou políticas SELinux.

A CLI global está instalada seletivamente e foi verificada fora do checkout. As
fontes reorganizadas não foram aplicadas em massa. Os commits locais anteriores e
outros worktrees estão preservados. As fontes de d5e1da6 foram conciliadas com
main por alvo/contrato, sem fazer merge dos históricos ou aplicar à sessão;
ver [ADR 0003](adr/0003-reviewed-reconciliation.md). O utilizador autorizou commits
assinados e publicação de cada etapa estável, com continuação do desenvolvimento
depois. A [PR 16](https://github.com/PedroMglo/sysworkspace/pull/16) conserva o âmbito
da entrega em progresso; publicação e CI não provam a conclusão integral.

Ansible é prioritário para recursos globais sem gestor adequado. O piloto de
observação está validado; uma role de escrita exige recurso concreto e recuperação
testada. Preservar HOME/transações e evitar gestores concorrentes. Terraform/OpenTofu
exigem recursos concretos. Cockpit conserva as restrições existentes; UI ou
monitorização nova precisam de benefício demonstrado. Comparação em [TOOLS](TOOLS.md).

## Ordem de conclusão

1. Rever as 225 pendências de propriedade e política das entradas, sem tratar
   todas as diferenças como erro na máquina. Preservar a conciliação revista.
2. Completar relações efetivas e verificadores determinísticos das integrações
   próprias. Não transformar snapshots de rotas temporárias em intenção.
3. Provar recuperação de boot, contas, armazenamento e hardware; procedimentos
   separados para inscrições, identidades e recursos externos.
4. Alargar o [ensaio em VM](../automation/testing/VM.md) por perfil/hardware e
   restantes grupos. A prova atual instala journald e restaura HOME portable;
   o contentor continua a cobrir a suite e os payloads sem os instalar. Não testar
   alterações perigosas na rede/autenticação ativa.
5. Verificar este contrato e todas as exigências de segurança e documentação
   contra evidência atual; criar commits assinados, atualizar PR e verificar CI
   em cada etapa estável. Não declarar a entrega completa apenas por publicar.

Alterações críticas na máquina e merge continuam a exigir autorização explícita.
Preparação no Git e diagnósticos não autorizam aplicação automática dessas mudanças.
