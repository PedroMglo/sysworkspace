# Validação de repositórios — 22-10-2026

Fonte funcional testada: `3e4ad5056260252a5d444e453dcfcbd28e61ca0e`.
Depois dessa árvore só documentação de resultados/estado mudou. Os ensaios
anteriores de HOME, autenticação, storage, boot e Ollama conservam as suas fontes
e limites; não foram relabelados ou repetidos por esta etapa.

| Verificação | Resultado e âmbito |
| --- | --- |
| Suite local e scanners | 1275 testes, zero skips; gates, Ruff/Bandit, Gitleaks e validadores de workflows passaram |
| Contentor Fedora 44 | 1275 testes/25 skips; HOME, launcher, idempotência/rollback e 33 payloads construídos, sem os aplicar |
| VM package-repositories | Três boots/dois reboots, SELinux enforcing, 12 ficheiros declarados criados e recuperados |
| Nativo, só leitura | Dez ficheiros e dois aliases públicos correspondem ao contrato; preflight e drift seletivo passaram |
| Estilo | Ruff nos 150 ficheiros Python alterados |
| Performance | Restore mediano 1,3710 s/25,1 MiB; diff 0,0263 s/33,7 MiB, três amostras |

## Reconstrução privilegiada e recuperação

Run VM `e3ec28c57d7f431f95b057f369027305`, na imagem Fedora fixada pelo runner.
O primeiro boot criou os 12 repos/chaves do plano rede, com root:root 0644,
hashes e contextos confirmados. A segunda aplicação manteve os inodes e não
alterou ficheiros. Uma fixture pública separada confirmou o alias de chave
preservado, a comparação do irmão e a recusa de conteúdo diferente, seguida de
limpeza própria. Nenhum release RPM foi instalado para produzir essa fixture.

Após reboot, o rollback repôs a baseline de ausência dos 12 alvos. Um processo
root terminou com os._exit durante outra publicação controlada: havia um ficheiro
próprio aplicado e um alvo em writing ocupado por uma publicação independente
com bytes idênticos; o staging próprio permaneceu. O journal version=3 bloqueou
nova aplicação. No terceiro boot, recover removeu a criação e o staging próprios,
preservou a publicação independente e repetiu essa proteção com force. A fixture
foi depois removida por identidade confirmada; a baseline inicial ficou igual.

QEMU terminou, a base permaneceu com o hash fixado e as credenciais temporárias
locais foram confirmadas ausentes. Relatório privado
`local/repository-bootstrap-vm-final-report.json`; logs e relatórios de suite em
`local/repository-bootstrap-vm-final-`. Não houve comandos DNF, importação de
chaves, ações de serviço do payload, aplicações ou workloads da estação.

## Compatibilidade nativa e testes de contrato

A primeira fonte 6ea152e3bcbdf46855c775c26afd0404feb182c6 passou 1267 testes e o
contentor, mas a leitura nativa completa recusou os dois aliases RPM Fusion.
Não se iniciou a VM com essa fonte nem se aplicou o bootstrap à estação. A revisão
confirmou por cabeçalhos RPM os links/irmãos 2020 e os hashes públicos iguais ao
Git. O contrato final usa repository_key_links, sem seguir links arbitrários.
Provas privadas local/repository-key-alias-review.json e
local/repository-key-alias-native-preflight.json.

Há 26 testes do bootstrap, incluindo processo real sem cleanup, conflitos,
preservação de publicações independentes, version=2, aliases e leitura nofollow;
oito testes do cenário verificam guardas, payload, fixtures e CLI. O drift usa
o mesmo leitor limitado do helper, sem privilégios, e conserva o tipo symlink
observado. Os dois casos nativos deram ok, sem drift/unknown ou escritas.

## Limites restantes

São reboots normais após falha de processo, sem power cuts. Não se provam todos
os filesystems/ACLs/xattrs, confiança/expiração de chaves, assinatura ou disponibilidade
dos repositórios, instalação/recuperação de pacotes e scriptlets, VPN/firewall/DNS,
ou o sistema integral. O Fedora ativo não recebeu cópias de repos/chaves nesta
etapa; o preflight de leitura não prova permissões futuras de escrita.
Commits/publicação continuam suspensos. [Operação](REPOSITORIES.md) e
[contrato integral](../../docs/DELIVERY.md).

## Consulta de políticas DNF — 22-10-2026

A fonte 9737f83241c11f8ecc7a6aa637c10a7ae1a774da passou 1302 testes nativos
sem skips, Fedora 44 com 1302/26 skips e scanners. O skip adicional do contentor
é o ensaio real libdnf5/Bubblewrap indisponível nesse ambiente; esse ensaio passou
no anfitrião, com inputs temporários, rede isolada e árvore só de leitura. Não
instalar dependências no anfitrião para compensar a limitação do contentor.
Ruff completo passou nos 157 Python alterados; restauro 1,2294 s/25,3 MiB e
diff 0,0256 s/33,8 MiB. O ensaio Fedora conserva os 33 payloads construídos sem
aplicação system; não acrescenta prova de transações DNF.

O novo comando repositories e a sonda rpm_repository_policy delegam resolução
de opções públicas na libdnf5. Os dois verificadores são derivados da fonte única
movida para packages, sem alteração de bytes, alvo, modo ou grupo network.
No nativo, os 60 repositórios foram consultados sem refresh; o componente deu
três ok/zero diferenças/unknown e um externo excluded. Não houve aplicação,
credenciais em relatórios, mudanças Coucou/projetos, commits ou publicação.
O launcher global consultou os dois IDs a partir de /tmp; o apontador local já
coincidia com o worktree, com plano seletivo zero e sem escrita necessária.
[Contrato, recuperação e limites](POLICY.md). Relatórios privados
local/dnf5-policy-full-native.log, local/dnf5-policy-final-fedora-report.json,
local/dnf5-policy-drift-preview.json e local/dnf5-policy-migration-preparation.json.
