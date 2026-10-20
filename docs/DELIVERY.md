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
| 1. Consultar componentes | list/inspect/audit/owners e manifests/observed | parcial: origens manuais e finalidades específicas ainda pendentes |
| 2. Encontrar ficheiros | paths, catálogo derivado e fontes físicas em onze domínios | implementado para os declarados; descoberta dos restantes é distinta |
| 3. Identificar o gestor | contratos em OPERATIONS; manager e origin_owner separados | parcial: RPM não prova propriedade de overrides ou intenção de ativação |
| 4. Consultar dependências | relações com evidência, parser systemd e impacto inverso | parcial: fontes não provam drop-ins/geradores efetivos |
| 5. Identificar o versionado | manifestos e classes do catálogo | implementado no âmbito declarado; observação não é requisito |
| 6. Identificar observado sem gestor | discover e coverage --pending | mecanismo implementado; revisão dos casos concretos pendente |
| 7. Comparar desejado/real | drift HOME/sistema/enablement/pacotes/repos/Flatpak/tooling | parcial: faltam contratos para regras próprias efetivas e outros tipos |
| 8. Simular alterações | gestores, seleção de camadas/grupos/alvos e dry-run privilegiado | implementado com limites; não garante efeitos futuros de pacotes/serviços |
| 9. Consultar rollback | RECOVERY, journals legados, atalhos e testes de conflitos | implementado HOME/sistema; pacotes/tooling têm recuperação própria |
| 10. Reconstruir em isolamento | checkout arbitrário, restauro/idempotência/rollback HOME, sistema com runners simulados | parcial: falta ensaio integrado em Fedora descartável e procedimentos de boot/contas/storage |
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
outros worktrees estão preservados; conciliar essas fontes de forma revista antes
de declarar que esta branch representa toda a configuração ativa.

Ansible é prioritário para recursos globais sem gestor adequado. O piloto de
observação está validado; uma role de escrita exige recurso concreto e recuperação
testada. Preservar HOME/transações e evitar gestores concorrentes. Terraform/OpenTofu
exigem recursos concretos. Cockpit conserva as restrições existentes; UI ou
monitorização nova precisam de benefício demonstrado. Comparação em [TOOLS](TOOLS.md).

## Ordem de conclusão

1. Rever pendências e conciliar fontes já versionadas noutras sessões com o estado
   ativo, preservando autoria, projetos e diferenças intencionais.
2. Completar relações efetivas e verificadores determinísticos das integrações
   próprias. Não transformar snapshots de rotas temporárias em intenção.
3. Provar recuperação de boot, contas, armazenamento e hardware; procedimentos
   separados para inscrições, identidades e recursos externos.
4. Ensaiar a reconstrução suportada num Fedora descartável, por perfil/hardware.
   Não testar alterações perigosas na rede/autenticação ativa.
5. Verificar este contrato e todas as exigências de segurança, documentação e Git
   contra evidência atual antes de declarar a entrega completa.

Alterações críticas na máquina e merge continuam a exigir autorização explícita.
Preparação no Git e diagnósticos não autorizam aplicação automática dessas mudanças.
