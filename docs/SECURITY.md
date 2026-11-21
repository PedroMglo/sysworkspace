# Segurança do código e da publicação

O [Security Center](../domains/security/CENTER.md) gere a leitura/planeamento de
identidades na CLI/TUI e mantém inventários privados. Os controlos de publicação
abaixo também se aplicam aos seus metadados explicitamente aprovados. Não é um
gestor de segredos nem substitui OpenSSH, GnuPG, KeePassXC ou a autenticação nativa.

## Ativar num clone

Executar como utilizador normal no repositório. O ambiente é local ao clone e
as ferramentas nativas suportadas são Linux x86_64. Gitleaks, Actionlint e
ShellCheck são dependências deste projeto, com versões e hashes no lock nativo.
O bootstrap abaixo não instala pacotes globais nem altera as cópias da conta.

```sh
python3 -m venv .venv/security
.venv/security/bin/python -m pip install --require-hashes -r requirements/security.txt
python3 scripts/security_setup.py
.venv/security/bin/pre-commit install --hook-type pre-commit --hook-type pre-push
```

`security_setup.py` descarrega apenas releases HTTPS oficiais de Gitleaks,
Actionlint e ShellCheck. Verifica SHA-256 do arquivo e do executável, lê apenas o membro
regular esperado sem extrair caminhos, e instala em `.cache/security-bin/`.
Os hashes do executável são novamente verificados antes de cada execução.
`python3 scripts/security_setup.py --check` verifica o cache sem rede.

O campo opcional member em native-tools.json identifica um membro relativo
exato quando a release tem prefixo de diretório. O basename tem de ser o nome
da ferramenta; paths absolutos/não canónicos, outro programa, duplicações e
symlinks são recusados. Sem member, conserva-se o nome simples anterior.
Só esse membro regular é lido e verificado; o arquivo não é extraído no filesystem.

Os gates passam a cópia ShellCheck verificada tanto ao Actionlint como à
verificação dos scripts. Cache ausente ou alterada bloqueia a execução; PATH
não seleciona esse scanner. Os argumentos, severidade e restantes gates mantêm-se.

As [cópias globais observadas dos scanners](../domains/development/NATIVE-TOOLS.md)
têm uma decisão manual separada. O setup deste clone não as instala, substitui ou
usa como fallback; o lock dos scanners não declara versões globais desejadas.

Os hooks falham se faltarem ferramentas; instalar as dependências documentadas
e repetir o comando Git. A instalação preserva hooks existentes através do
mecanismo do pre-commit. O ambiente `.venv/`, caches, relatórios e snapshots de
`local/` estão excluídos do Git.

Se a assinatura SSH pedir `/usr/libexec/openssh/ssh-askpass` e esse executável
não existir, pode usar-se o diálogo já instalado nesta estação para o comando:
`SSH_ASKPASS=/usr/libexec/seahorse/ssh-askpass SSH_ASKPASS_REQUIRE=force git commit`.
O desbloqueio e o toque FIDO ocorrem localmente; não alterar `commit.gpgsign`,
desativar hooks ou colocar segredos no terminal/chat para contornar a falha.
A interface seleciona esse frontend já instalado apenas no subprocesso de um
commit confirmado, quando há sessão gráfica e não existem preferências explícitas
`SSH_ASKPASS`/`SSH_ASKPASS_REQUIRE`. Não exporta variáveis globais, instala um
frontend ou recolhe credenciais; consultas não iniciam esse diálogo. Sem sessão
gráfica/frontend, mantém o mecanismo nativo e o resultado Git pendente em caso de falha.

Se `~/.cache/pre-commit` apontar para um disco externo desligado, manter o
symlink e executar o comando com `PRE_COMMIT_HOME="$PWD/.cache/pre-commit"`
a partir deste clone no disco interno. Esta [opção suportada pelo pre-commit](https://pre-commit.com/#managing-ci-caches)
muda apenas a cache local, já ignorada pelo Git; os mesmos hooks continuam a
executar. Não permite assinar sem a YubiKey: nesse caso, conservar o índice e
as alterações até a chave voltar a estar ligada.

Se o disco de destino tiver sido retirado definitivamente, distinguir esse caso
de uma indisponibilidade temporária. Depois de confirmar o alvo e que se trata
apenas de cache gerada de pre-commit/uv, pode substituir-se o link quebrado por
um diretório local privado com modo 0700. Não seguir nem remover o destino, nem
tratar essa cache como configuração desejada ou dados a migrar. A alternativa
PRE_COMMIT_HOME continua disponível; ambas conservam os hooks e a assinatura.

## O que bloqueia cada fase

| Fase | Verificações |
| --- | --- |
| Commit | Política sobre os blobs no índice Git, Gitleaks sobre as alterações preparadas, estrutura/manifestos e erros de Python |
| Push | Política sobre ficheiros versionados, Gitleaks no histórico alcançável, Ruff, Bandit, actionlint, zizmor, ShellCheck, testes e orçamentos de performance |
| PR/push no GitHub | Restauro/testes isolados em Python 3.12 e 3.14, os mesmos scanners, auditoria das dependências fixadas e medições de performance |
| Semanal/manual | Scanners de segurança e auditoria com a base pública de vulnerabilidades atualizada |

Antes de iniciar os testes e o benchmark, o hook limpa apenas as variáveis de
ambiente locais do repositório Git. Assim, os repositórios temporários descobrem
o seu próprio diretório e índice, também quando o push parte de um worktree.

Executar as mesmas verificações manualmente:

```sh
.venv/security/bin/python scripts/security_gate.py push
.venv/security/bin/python scripts/security_gate.py audit
python3 scripts/bench_restore.py --samples 5 --output local/performance/manual.json
```

O Gitleaks usa redação total nos relatórios e não aceita comentários de bypass.
A política impede caminhos privados, cofres KeePass, identidades KeeShare e
chaves privadas; os erros mostram o nome do ficheiro e a regra. Só lê ficheiros
versionados; não pesquisa diretórios privados do computador. O hook de commit
analisa o índice mesmo que o ficheiro no disco entretanto tenha sido limpo.

Cookies PulseAudio podem ser binários sem assinatura textual. A política recusa
os caminhos convencionais pulse/cookie, .pulse/cookie e .pulse-cookie, incluindo
targets HOME/system com fontes renomeadas. O gestor HOME recusa esses novos
targets antes de plan/apply/capture; não abre o cookie para o identificar. A
classificação privada do namespace prevalece sobre subconjuntos de preferências
declaradas. Overrides de ambiente ou caminhos arbitrários não são descobertos
por este filtro e continuam sob revisão privada. [Contrato e limites](../domains/desktop/AUDIO.md).

Há uma exceção na regra genérica do Gitleaks apenas para linhas TSV completas
de três nomes RPM (`libyubikey`, `stoken-libs`, `volume_key-libs`), com razão
Dependency e origem literal fedora ou installer-origin-unconfirmed. O segundo
rótulo não prova origem Fedora. A linha tem campos e formato limitados; os testes
de integração confirmam que um segredo simulado noutra linha, ou acrescentado à
mesma linha de metadados, continua a bloquear a publicação.

Os repositórios RPM exigem `gpgcheck=1` e transporte HTTPS ou chaves públicas
locais. Os assets exigem SHA-256 e caminhos sem traversal. Todos os pacotes
pedidos explicitamente no inventário publicado têm uma decisão de cobertura.
Bandit bloqueia findings de severidade média/alta e confiança alta; exceções
pontuais de diretórios públicos/URLs verificadas incluem a razão junto do código.
Ruff verifica erros em todo o Python (incluindo wrappers sem extensão) e regras
adicionais nos novos gestores; Bandit também analisa esses wrappers.

Os workflows usam actions fixadas por SHA completo, token apenas de leitura,
checkout sem credenciais persistentes, timeouts e cancelamento de execuções
substituídas. Não recebem segredos. Valores de eventos chegam ao shell por `env`.
A política bloqueia eventos privilegiados e aumento de permissões nestes workflows.

## Performance e limites de cobertura

O ensaio mede restauro, idempotência e rollback de um HOME temporário, mais a
comparação de 5000 pacotes simulados. Limites absolutos: restauro 5 s/128 MiB;
diff 1 s/128 MiB. Na PR também mede o SHA imutável da base: falha se ficar mais
de 2× e mais de 100 ms lento contra uma referência do mesmo contrato. Quando a
base tem o protocolo antigo, só a referência explicitamente aprovada no workflow
pode calibrar o novo; a diferença para a base continua visível. A alternativa não
contorna regressões de contrato igual, perda do contrato ou tetos absolutos.
[Decisão, compatibilidade e limites](adr/0024-versioned-restoration-benchmark.md).
O diff só tem comparação se já existir na base. Só as métricas são publicadas
como artifact por sete dias, incluindo a tentativa quando o benchmark falha.
Desempenho GPU/Hyprland e alterações reais do sistema continuam a exigir ensaios
locais adequados ao hardware.

A auditoria online cobre os locks de segurança (incluindo requirements/runtime.in)
e do piloto Ansible. O runtime HOME acrescenta TOML Kit para edição parcial,
fixado com hashes em requirements/runtime.txt e fornecido no Fedora por
python3-tomlkit. [Contrato e isolamento](adr/0016-partial-toml-preferences.md).
Pacotes RPM, extensões, ferramentas observadas e aplicações autenticadas exigem
os seus mecanismos de atualização e revisão.
Os inventários não são uma promessa de ausência de vulnerabilidades no sistema.

O job de desempenho instala apenas requirements/runtime.txt num venv próprio e
executa o benchmark com esse intérprete. A instalação usa hashes; não depende
do Python global ou do ambiente dos scanners. A mesma fonte runtime continua
incluída no lock de segurança e na auditoria. Os limites absolutos/relativos
mantêm-se; a referência aplicável ao novo protocolo segue a decisão acima.

A auditoria de 22-10 sinalizou virtualenv 21.14.8 no lock; a atualização dirigida
para 21.14.11 e respetivos hashes mantém as restantes versões. A restrição mínima
em security.in evita regressar à versão anterior numa recompilação. As
[notas upstream](https://virtualenv.pypa.io/en/21.14.11/changelog.html) documentam
as correções da série. A auditoria continua obrigatória, sem ignorar o finding.

Em 24-10, o [job de auditoria da PR #18](https://github.com/PedroMglo/sysworkspace/actions/runs/40094371587/job/120873433530)
rejeitou filelock 4.2.0 por seis vulnerabilidades conhecidas. A atualização
dirigida para [4.2.1](https://github.com/tox-dev/filelock/releases/tag/4.2.1)
altera apenas essa versão transitiva, acrescenta o mínimo em security.in e
regenera os dois hashes a partir do PyPI. A instalação com hashes no venv do
projeto e a auditoria estrita de ambos os locks passaram sem findings conhecidos.
Os workflows, hooks e critérios de segurança mantêm-se; os dez checks remotos
passaram para c1110b8. Esta correção pertence às ferramentas do projeto e
não altera o Python global ou a configuração do anfitrião. Para recuperar o
ambiente, reconstruir o venv a partir de um lock revisto e corrigido; não repor
a versão vulnerável como solução para uma falha de instalação.

## Atualizar validadores

1. Rever releases oficiais, ajustar `requirements/security.in` e regenerar o
   lock com hashes, usando a cache local do clone quando a global está indisponível:
   `UV_CACHE_DIR="$PWD/.cache/uv" uv --no-config pip compile requirements/security.in
   --generate-hashes --python-version 3.12 --default-index https://pypi.org/simple
   --output-file requirements/security.txt`. Uma atualização transitiva dirigida
   pode usar `--upgrade-package NOME==VERSÃO`; rever os hashes e confirmar que
   não foram alteradas outras versões sem intenção.
2. Rever a origem, ambos os hashes e eventual member em `requirements/native-tools.json`
   quando houver atualização de Gitleaks/Actionlint/ShellCheck. Não aceitar binários sem checksum.
3. Reinstalar as ferramentas, correr os gates e rever o diff numa PR.

Dependabot propõe atualizações semanais de actions e Python. Conferir sempre
o lock gerado e os hashes; a CI rejeita resoluções incompletas. `CODEOWNERS`
identifica o proprietário para revisão. Exigir checks/revisões no servidor
depende das regras e funcionalidades disponíveis no repositório; esta PR não
altera essas regras nem permite merge automático.

## Domínios e integração opcional

Os defaults de labels SELinux pertencem à política Fedora; não criar regras
fcontext concorrentes só para reproduzir um label observado. A [revisão P2](reviews/2026-10-24-final-configuration-review.md)
regista a normalização autorizada de 23 tipos, com snapshot privado, consulta
passiva, ensaio de recuperação e verificações posteriores. Não houve recursão,
alteração de conteúdo ou enfraquecimento da política. Backups/journals anteriores
mantêm os atributos históricos e podem exigir revisão no preflight de rollback.

O gate inclui Ruff no pacote `scripts/workstation_core/` e na entrada
`sysworkspace`; Bandit e Gitleaks continuam a selecionar o código/ficheiros
versionados. A auditoria de dependências cobre também o lock opcional
`automation/ansible/requirements.txt`, sem consultar ambientes dos projetos ou o
Python privado do utilizador. Regenerar com `uv pip compile --generate-hashes
--python-version 3.12 --output-file automation/ansible/requirements.txt
automation/ansible/requirements.in` e repetir o audit. O playbook não é executado
pelos hooks; syntax-check/check/idempotência são ensaiados num ambiente isolado.

As regras RPM verificam todos os ficheiros .repo versionados, independentemente
da pasta; mover origens para domains não desativa a validação de gpgcheck/HTTPS.
Os coletores de ownership só publicam campos unidade/scope/pacote/summary e data;
caminhos locais e propriedades privadas ficam fora do metadado versionado.
