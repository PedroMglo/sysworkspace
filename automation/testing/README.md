# Ensaio Fedora descartável

A CLI central pré-visualiza com `sysworkspace test --json`; `--execute` inicia
este ensaio em contentor. Para aplicação privilegiada real, reboots e recuperação
num guest isolado, ver [VM Fedora descartável](VM.md) e usar
`sysworkspace test --environment vm`. Os dois ambientes são complementares.

Este ensaio pertence ao projeto sysworkspace; não instala dependências globais nem
usa workloads existentes. O default só mostra um plano:

```sh
python3 automation/testing/fedora_rebuild.py --build
# Rever/stage as alterações e executar o scanner do índice antes do ensaio:
.venv/security/bin/python scripts/security_gate.py commit
python3 automation/testing/fedora_rebuild.py --run --build
```

`commit` acima é o nome do validador: não cria um commit nem pede assinatura.
A imagem base oficial é fixada por digest em environment.json. Python/PyYAML/Lua/Zsh/Git
são instalados apenas na imagem de teste. `--pull=never` requer a base já disponível;
não usa credenciais de registry nem exporta proxies do anfitrião para o build.
O runtime também desativa a passagem automática de variáveis de proxy pelo Podman.
Os pacotes de teste são resolvidos pelos repositórios Fedora na construção; isso
não congela todas as suas versões nem prova a disponibilidade futura dos RPM.

Só se exportam ficheiros regulares do índice Git, sem alterações não revistas,
submodules/symlinks ou estado local. HEAD e tree do índice ficam no relatório,
permitindo testar alterações preparadas enquanto a assinatura está pendente.

O contentor recebe uma cópia desses ficheiros: sem bind mounts, HOME real, sockets,
dispositivos, credenciais ou dados de workloads. Executa como UID 1000, filesystem
read-only, sem rede, capabilities ou novos privilégios, com limites de CPU/RAM/PIDs.
Apenas /tmp é gravável. O build pode usar a rede para pacotes da imagem.

Verifica Fedora/version, checkout em /workspace, restauro HOME portable,
idempotência, launcher global, rollback, construção de payloads privilegiados sem
aplicação, check estrutural e suite. Não inicia sessão gráfica nem serviços e não
valida boot, drivers, PAM efetivo ou reinstalação integral numa VM. Esses requisitos
continuam no [contrato integral](../../docs/DELIVERY.md).

O contentor criado pelo ensaio é removido pelo seu ID exato. O relatório/log fica
em local/fedora-rebuild-report.json, modo 0600, fora do Git. A imagem de teste é
cache do projeto; para a remover, usar apenas o tag localhost/sysworkspace-rebuild
de environment.json. Nunca executar prune global.
