# Cobertura e evolução

Primeira entrega autónoma: auditoria com limites explícitos, ADR, migração física
de rede, catálogo derivado, consultas, drift selecionado e ponte Ansible de leitura.
Não representa a adoção declarativa integral de todo o Fedora.

| Área | Declarativo / owner | Observação | Lacuna / próxima decisão |
| --- | --- | --- | --- |
| HOME e desktop | manage, manifest files/perfis, fragmentos INI/JSON | hashes/modos e entradas sem conteúdo | gestão parcial de apps; diretórios externos preservados |
| Rede persistente própria | system, domínio físico networking e manifesto | interfaces, tabelas/regras, NM tipos de perfil, portas | nftables/polkit sem leitura autorizada; DNS e regras runtime não reconciliados |
| Pacotes | packages, grupos explícitos e Flatpak | RPM/DNF cacheonly, origens capturadas, nomes de repos | apps manuais sem origem reproduzível; disponibilidade de versões |
| Tooling global | tooling por tipo; Python user observado | manifesto datado, não recolha recursiva | expandir drift de ferramentas sem adotar ambientes de projetos |
| Serviços/timers | enable/disable só onde system.json declara | todas as unidades e estados por scope | dependências efetivas systemd e ownership de unidades não declaradas |
| PAM/YubiKey/SSH/SELinux | grupo manual e módulo local selecionado | perfil, enforcement e permissões/nomes | inscrição privada, regras efetivas e ensaio de autenticação exigem procedimento próprio |
| Boot/kernel | pacotes/parâmetros declarados pontualmente | versão do kernel, Secure Boot | inventário sanitizado do bootloader/initramfs; reconstrução completa não suportada |
| Hardware/energia | grupos e overrides selecionados, profiles | sysfs GPU, power, udev, blocos/montagens | perfis por hardware, suspensão e validação do driver não automatizadas |
| Containers/VMs | instalação global nos grupos | serviços, interfaces do host, nomes de integração | workloads/volumes/redes/dados permanecem nos projetos; metadados acordados pendentes |
| Storage/utilizadores | sem novo owner nesta entrega | dispositivos, contas/grupos locais e permissões selecionadas | montagem/UIDs/ACLs/sudo efetivo não declarados integralmente |

## Aceitação e evidência

1–6: `list`, `inspect`, `dependencies`, `docs`, `discover`, catálogo e probes de
nomes/estados; testes de catálogo verificam referências/evidência e ausência de
comandos durante consultas offline. 7: drift explícito, com erro/privacidade
separados. 8: planos dos gestores e transação dry-run. 9: atalhos e procedimentos
de recuperação. 10: suite HOME e system_root em diretórios temporários/fake runners,
com idempotência e rollback; não ensaiada reinstalação completa de Fedora/boot.
11: suite existente preservada. 12: novos recursos vêm dos manifestos; metadados
adicionais têm uma fonte, sem alterar todos os módulos.

## Prioridade das fases seguintes

- P1: revisão dirigida dos recursos observados sem owner; contratos de metadados
  com projetos; auditoria sanitizada de boot, SSH/sudo e firewall privilegiado,
  preservando unavailable até haver leitura efetiva. Não inferir ausência.
- P1: decompor enablement de serviços e requisitos de runtime em verificações
  independentes por recurso; ampliar cobertura declarativa só após adoção revista.
- P2: próxima migração física de segurança/hardware com consumidores, payloads,
  capture e rollback provados; continuar a separar origem e destino.
- P2: primeira role Ansible de escrita apenas para recurso global sem gestor,
  depois de plano/backup/recuperação e ensaio isolado. Sem concorrência com system.
- P2: parser de relações systemd para tipos suportados, com evidência exata e
  tratamento de drop-ins/geradores; não inventar dependências por nomes.
- P3: contratos de descoberta/owner de binários manuais e drift de tooling.
  Só acrescentar monitorização periódica/UI/cache após medir custo e necessidade.

Cada fase deve preservar comandos, journals/locks e dados privados. Os 23 commits
locais anteriores não são incorporados nesta PR; diferenças contra essa máquina
não devem ser "corrigidas" aplicando indiscriminadamente a base main.
