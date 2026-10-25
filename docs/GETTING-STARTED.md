# Começar

## Usar o Fedora sem dores de cabeça

**Não é necessário utilizar o Git para criar pastas, guardar documentos, trabalhar em projetos ou experimentar preferências na interface das aplicações.** O sysworkspace não observa para remover nem reverte automaticamente alterações manuais. Só gere recursos explicitamente declarados; dados pessoais e workloads pertencem aos seus proprietários.

Nesta continuação, o percurso principal é o terminal navegável: pesquisar,
escolher componente, comparar/editar a fonte, rever o plano e confirmar só o alvo
suportado. Para preparar a dependência opcional e abrir **este checkout**:

```sh
./sysworkspace ui --setup
./sysworkspace
```

Executar a interface e o setup como utilizador normal, sem sudo. A autorização
privilegiada é pedida pelo gestor apenas na operação selecionada.

Durante a entrega, o launcher global ainda usa a versão canónica anterior.
Para usar a continuação de qualquer diretório sem trocar o registo:

```sh
SYSWORKSPACE_REPO="$HOME/sysworkspace/local/worktrees/daily-management-ux" sysworkspace ui
```

Pesquisar “VPN” → Tailscale → fontes/relações; “Alterações” → escolher uma
diferença → preservar/adotar/repor; “Analisar máquina” → domínio → achado →
evidência/ação suportada. Tab, setas e Enter navegam; Esc volta, F1 abre ajuda e
Ctrl+G cancela uma leitura. Sem TTY, a entrada mostra resumo e termina.

CLI equivalente sem Textual: `summary`, `search VPN`, `component tailscale`,
`changes` e `analyze --domain networking`; aceitam `--json`. A interface separa
Git aprovado, propostas no checkout e observação datada. Uma leitura indisponível
não é um recurso ausente. A [adoção global](UX-ADOPTION.md) continua pendente.

Para a CLI técnica: **compreender** (`inspect`/`paths`), **rever diferenças**
(`drift`), **planear** (`plan`) e **aplicar seletivamente** (`apply`) apenas quando
autorizado. `doctor` verifica catálogo e recuperação legível; não certifica saúde.
Repor uma referência, desfazer uma transação (`rollback`) e recuperar interrupções
(`recover`) são ações distintas. Não há restauro universal da máquina.

Para os percursos e limites atuais, ver [DAILY-WORKFLOW](DAILY-WORKFLOW.md).
A revisão histórica de configuração está em
[FINAL-CONFIGURATION-REVIEW](FINAL-CONFIGURATION-REVIEW.md); os seus critérios
P1/P2 não adiam a missão de UX atual.

No checkout, sem instalar nada:

```sh
./sysworkspace paths --domain networking
./sysworkspace coverage --live
./sysworkspace list components
./sysworkspace inspect tailscale
./sysworkspace dependencies routing --mermaid
./sysworkspace list services --json
./sysworkspace doctor
./sysworkspace audit --output local/audit.json
./sysworkspace drift --grupo rede --component tailscale --json
./sysworkspace plan --layer system --system-group network
```

`inspect` é offline e localiza fontes, destinos, gestor, procedimentos e evidência.
Não declara que um recurso está instalado: `observed: unknown` só é resolvido por
leituras da máquina. `audit` e `inventory` são observações locais; os manifestos
continuam a definir o desejado. `plan` delega nos gestores sem aplicar.
As leituras automáticas comuns recusam getters firewalld que podem abrir Polkit
e clientes DNS/energia que podem ativar daemons; os respetivos campos ficam
indisponíveis no inventário legado. `analyze` tem leitores passivos próprios de
DNS/energia. O schema JSON legado e os previews de comandos permanecem; não
interpretar indisponibilidade como ausência. Uma revisão privilegiada é explícita.

Um **grupo** reúne configurações e ações que podem ser selecionadas em conjunto.
Por exemplo, power inclui um ficheiro NVIDIA, um módulo SELinux e uma ação sobre
tuned. **Fonte** é o ficheiro autoritativo no Git; **destino** é o caminho onde o
Fedora o utiliza. Assim, a fonte domains/hardware/files/etc/modprobe.d/nvidia-s0ix.conf
é instalada em /etc/modprobe.d/nvidia-s0ix.conf. O manifesto guarda o mapeamento e
o gestor faz a instalação com plano, backup e recuperação. `inspect` e `paths`
mostram estes caminhos. Um grupo pode abranger várias aplicações ou serviços.

Para reconstrução, selecionar camadas e perfil seguindo [RESTORE](RESTORE.md).
O gestor HOME requer o runtime python3-tomlkit do grupo default gestao para
fragmentos TOML. Verificar/instalar esse requisito antes do restauro HOME numa
estação nova; a ausência falha explicitamente. Em ambientes de projeto isolados,
usar requirements/runtime.txt com --require-hashes. Não instalar essa dependência
no user site para contornar o launcher isolado. [Contrato](adr/0016-partial-toml-preferences.md).
Testar primeiro HOME temporário: `python3 scripts/manage.py plan --target-home
/tmp/sysworkspace-test-home --profile portable`. A suite faz restauro, segunda
aplicação e rollback com diretórios temporários; não usar a rede ativa como ensaio.
A aplicação de `/etc`, autenticação, boot, rede e drivers requer revisão própria.

Os comandos antigos `python3 scripts/workstation.py ...`, `manage.py`,
`packages.py`, `system.py` e `tooling.py` continuam disponíveis. A entrada nova
é local ao repositório e não altera PATH nem configurações globais.


Nos comandos de gestão, --grupo/--todos só selecionam packages, --system-group
seleciona system e --tool-kind seleciona tooling; flags para uma camada ausente
são recusadas. Um --target-home alternativo exige apenas --layer home e não isola
outras operações. Perfil portable afeta só HOME. [Migração dos seletores antes
ignorados](adr/0023-layer-selector-contract.md) e [percurso de restauro por etapas](RESTORE.md).
