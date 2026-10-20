# ADR 0001 — Domínios físicos com deployment explícito

Estado: aceite para a primeira entrega; 20-10-2026.

Continuação: [ADR 0002](0002-complete-source-domains.md) conclui a migração das
restantes fontes declaradas. Este documento regista a decisão e a primeira fatia.

O coordenador e os gestores já oferecem inventário, planos, fragmentos HOME,
transações privilegiadas, recuperação e testes. A organização por destino obriga
porém a procurar uma integração entre vários caminhos. A auditoria encontrou
fontes de rede relacionadas em `system/root/etc` e `system/root/usr/local`.

| Opção | Clareza/manutenção | Segurança/reprodução | Custo de migração e escala |
| --- | --- | --- | --- |
| A: estrutura atual + catálogo | melhora consulta; mantém dispersão física | preserva mecanismos | barato agora; acumula navegação e exceções |
| B: tudo por domínio | boa proximidade; domínios transversais podem fragmentar | exige mapeamentos e validação | migração ampla de consumidores, testes e docs |
| C: domínio no Git e em todos os caminhos locais configuráveis | coerência aparente | XDG configurável não significa que todos os consumidores o respeitem; risco de permissões, SELinux e arranque | exige prova por aplicação; custo contínuo elevado |
| D: domínios para integrações coesas, fontes legadas durante migração e destinos Linux normais | proximidade real, sem impor um esquema uniforme | deployment explícito, mesmo gestor por destino | incremental e testável; adaptadores comuns evitam duplicação |

Escolhemos **D**. A primeira fatia física é `domains/networking/files/`, com as
11 fontes privilegiadas do grupo `network` e o seu guia. O campo opcional `source`
em `manifests/system.json` separa origem no Git de destino Linux. As restantes
fontes continuam no fallback `system/root`, até serem revistas por domínio.
O novo pacote `scripts/workstation_core/` separa catálogo, auditoria, drift,
consultas e resolução de fontes. `workstation.py` conserva os comandos antigos.
Não se extraem agora os motores transacionais: mudá-los simultaneamente alargaria
a superfície de falha sem benefício demonstrado nesta entrega.

Não há symlinks de deployment, nem alteração dos caminhos ativos. O repositório
é fonte autoritativa das preferências revistas; as cópias instaladas são saídas
dos gestores. Estado gerado pelas apps e credenciais conservam os seus donos.
Ansible não escreve destinos já atribuídos a estes gestores.

## Migração e compatibilidade

1. Mapear consumidores: `system.repo_file`, `wanted`, `capture`, `transaction`,
   `check.py`, testes de rede e documentação. Nenhum serviço ativo lê o checkout.
2. Mover as fontes sem alterar bytes, modos declarados, owners, grupos ou ações.
3. Resolver `source` com validação de caminho, recusar traversal e symlinks;
   preservar o fallback para manifestos anteriores.
4. Comparar SHA-256 e metadados com fixture anterior à migração; testar payload,
   captura e recuperação isolados. Correr a suite e scanners completos.
5. Publicar a PR; não aplicar o grupo `network` à máquina para testar a mudança.
6. Para reverter esta migração de código/fontes, reverter os commits em conjunto.
   Os backups existentes continuam recuperáveis com as ferramentas anteriores.

Permanecem `/var/backups/fedora-hyprland`, `/var/lib/fedora-hyprland`,
`/run/lock/fedora-hyprland-system.lock` e `~/.local/state/hyprland-setup/`.
O journal contém destinos e conteúdo de backup, sem depender das origens movidas.
O catálogo é derivado; `manifests/catalog.json` acrescenta só agrupamentos,
finalidades e relações com evidência verificável. Não substitui os manifestos.

## Próximos passos

Migrar segurança/hardware só depois de mapear consumidores e provar igualdade dos
payloads. Considerar a separação dos coletores de inventário mantendo a API usada
pelos testes e por `capture_inventory.py`. Medir antes de introduzir caches ou
bases de dados. Só migrar diretórios locais configuráveis quando uma aplicação
concreta demonstrar benefício e houver plano de recuperação próprio.
