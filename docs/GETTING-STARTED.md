# Começar

## Usar o Fedora sem dores de cabeça

**Não é necessário utilizar o Git para criar pastas, guardar documentos, trabalhar em projetos ou experimentar preferências na interface das aplicações.** O sysworkspace não observa para remover nem reverte automaticamente alterações manuais. Só gere recursos explicitamente declarados; dados pessoais e workloads pertencem aos seus proprietários.

Quando for necessário intervir numa configuração permanente: **compreender** (`inspect`/`paths`), **rever diferenças** (`drift`), **planear** a fonte e camada corretas (`plan`), **aplicar seletivamente** (`apply`) apenas quando autorizado e **validar** (`doctor`). Para regressar ao estado versionado, usar a reaplicação do recurso; `rollback` desfaz uma transação, e `recover` trata interrupções. Não existe um “voltar toda a máquina ao original” garantido.

Para o fluxo completo e as melhorias futuras identificadas **sem as apresentar como comandos já existentes**, ver [DAILY-WORKFLOW](DAILY-WORKFLOW.md). A auditoria final obrigatória de duplicações/configurações/symlinks/arranques, **não uma sessão de tuning de performance**, está em [FINAL-CONFIGURATION-REVIEW](FINAL-CONFIGURATION-REVIEW.md) e ocorre depois da missão principal.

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
