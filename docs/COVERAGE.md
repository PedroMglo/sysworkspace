# Cobertura e evolução

A organização física das fontes declaradas está concluída; a adoção declarativa
integral do Fedora ainda não. Consultar `./sysworkspace coverage --live --json`
para distinguir fontes, observação, origem conhecida e responsabilidade pendente.
A saída deriva dos manifestos e dos resultados das sondas, não de uma marcação manual
"completo". [ADR 0002](adr/0002-complete-source-domains.md).
O [contrato de entrega integral](DELIVERY.md) conserva todos os critérios de aceitação;
o indicador deste comando não é prova da entrega de todo o Fedora.

| Área | Declarativo / owner | Observação e verificação | Lacuna restante |
| --- | --- | --- | --- |
| HOME/desktop | manage, fontes em domains, fragmentos INI/JSON e perfis explícitos | hashes/modos; restauração, idempotência e rollback noutro checkout | preferências parciais; diretórios externos preservados |
| Rede própria | system, fontes networking e manifesto | interfaces/regras/tabelas, NM, DNS, portas, zonas; fontes e enablement declarados | nftables/polkit sem leitura autorizada; regras runtime não reconciliadas |
| Pacotes/repos/chaves | packages, fontes declaradas no manifesto | RPM/DNF cacheonly e Flatpak; repos/chaves com hash/modo/owner | apps manuais sem origem reproduzível e disponibilidade de versões |
| Tooling global | tooling por tipo, coletores comuns | presença/origem de extensões/uv/npm; versões informativas | ambientes de projetos excluídos; Python user continua só observado |
| Serviços/timers | enable/disable só onde system.json declara; ficheiros por gestor | inventário, origem RPM e relações de fontes com evidência | intenção de ativação não é inferida; relações efetivas/geradores pendentes |
| PAM/YubiKey/SSH/SELinux | grupo manual, fontes security, módulo local hardware | perfil, enforcement, permissões e política SSH se legível | inscrições privadas e políticas efetivas precisam de procedimento próprio |
| Boot/kernel | requisitos pontuais já declarados | versão, Secure Boot, argumentos permitidos e nomes de boot | reconstrução integral de boot/initramfs não suportada |
| Hardware/energia | grupos, overrides e variantes por domínio | sysfs GPU, power, sysctl, udev, blocos/montagens | validação de driver/suspensão e hardware de destino continua explícita |
| Containers/VMs | instalação global nos grupos e referências | serviços/integração do host; workloads excluídos | projetos conservam Compose, redes, volumes, imagens e dados |
| Storage/contas | preferências de ficheiros em storage; restante observado | blocos/mounts/fstab selecionados, contas/grupos sem shadow | UID/ACL/mounts/contas não são adotados só por terem sido observados |

## Evidência da continuação

Foram movidas mais 204 fontes depois das 11 de rede: **212 origens principais e
três variantes portáteis**, em onze domínios. O mapa não depende do local do clone
nem de /tmp. Journals, backups, locks e destinos Linux mantêm-se. Duas fontes HOME
tiveram alterações intencionais adicionais: o adaptador opcional de fontes do
scanner desktop-doctor e as referências do contexto Codex; constam da fixture.

A auditoria usa **41 sondas explícitas**. A origem RPM foi confirmada para **842
unidades, fornecidas por 214 pacotes**; a observação publicada não inclui caminhos
HOME/projetos nem ambientes. As consultas por unidade são isoladas para uma falha
não esconder as restantes. RPM owner/summary explicam a origem, sem declarar que
um serviço deva estar ativo. Nesta captura, 85 consultas de propriedades ficaram
indisponíveis; casos sem provider confirmado conservam a responsabilidade pendente.

## Aceitação e limites

Consultar componentes, fontes, gestores e relações: list/inspect/paths/dependencies,
com JSON e grafo. Comparar: drift selecionado, com unknown/excluded explícitos.
Simular: planos e dry-run dos gestores. Recuperar: atalhos e procedimentos
[RECOVERY](RECOVERY.md). A suite testa restauro HOME, idempotência, rollback,
transações privilegiadas com runners simulados, captura mapeada e checkout arbitrário.
Não ensaia uma reinstalação completa de Fedora nem mudanças perigosas na rede ativa.

## Prioridade seguinte para completar o plano principal

1. Rever origens/responsabilidades pendentes e decidir o que é MANAGED, EXTERNAL,
   MANUAL ou SENSITIVE. Não promover observações automaticamente a estado desejado.
2. Auditoria dirigida de políticas efetivas de boot, SSH/sudo, firewall/SELinux e
   contas/storage; manter unknown até haver evidência. Preparar procedimentos de
   reconstrução/recuperação antes de declarar suporte integral.
3. Contratos de metadados com projetos, sem assumir código, ambientes ou dados.
4. Primeira role Ansible de escrita apenas para recurso global sem gestor, com
   plano/backup/recuperação e testes de falha; sem concorrência com system.
5. Relações efetivas systemd/geradores e origem de binários manuais; monitorização
   ou UI apenas após benefício e custo demonstrados.

Os 23 commits locais anteriores permanecem fora desta PR. Diferenças contra main
não autorizam restaurar main indiscriminadamente na máquina em utilização.

## Integração e auditoria autenticada

A CLI foi instalada apenas nos dois alvos declarados, com backup HOME, e validada
fora do checkout; a reaplicação tem zero alterações. São agora 214 fontes e três
variantes. O motor continua no Git; o launcher só resolve o checkout registado.

A origem RPM está confirmada para 935 unidades. Templates usam a ordem dos caminhos
de unidades, sem ler conteúdos ou confundir origem com configuração efetiva; owners
repetidos de RPMs de várias arquiteturas/versões são deduplicados. As 85 consultas
de propriedades indisponíveis continuam explicitamente distintas dessa origem.
Restam 174 recursos no indicador de revisão; `coverage --pending` lista os IDs.

As cinco sondas privilegiadas passaram numa chamada autenticada de leitura. A
baseline sanitizada está em manifests/observed/security.json, consultável no
catálogo. Inclui tabelas nftables, campos SSH selecionados, nomes Polkit, sintaxe
sudo e resumo de módulos SELinux. Não captura regras completas nem prova todos
os efeitos de autorização. Sem credenciais em cache, leituras futuras continuam
indisponíveis e a baseline datada não substitui uma verificação live.
