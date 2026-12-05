# Repositórios e chaves RPM

`manifests/packages.json` seleciona os diretórios de fontes e os repositórios por
grupo. As cópias autoritativas são os ficheiros revistos nos diretórios legados ou
os sources explícitos de repository_sources, junto do componente. DNF/RPM conserva as transações de pacotes e os seus ficheiros vendor;
Ansible não escreve nestes alvos. `inspect repository:NOME --json` distingue o
coordenador packages do motor transacional system e mostra create-or-verify.

## Sources por componente

repository_sources em packages.json permite manter repo e chaves no domínio da
aplicação. O grupo usa o filename em repos; só essa seleção acrescenta as chaves.
Um mesmo source pode servir vários grupos, sem cópias ou comandos duplicados.
Não colocar uma chave opcional em keys: os ficheiros desse diretório legado
continuam a ser sempre selecionados. Colisões entre os dois modelos são recusadas.
As relações bootstrap-key e os paths do catálogo derivam da declaração.
[Contrato e migração](../../docs/adr/0028-component-repository-bootstrap.md).

## Consultar e preparar

```sh
sysworkspace inspect repository:protonvpn-stable.repo --json
sysworkspace paths --domain packages
sysworkspace plan --layer packages --grupo rede
python3 scripts/packages.py plan --grupo rede
```

O plano mostra os destinos, modo/owner e hashes desejados de bootstrap, seguido
dos downloads/DNF previstos. Não abre os destinos, executa sudo, verifica a rede
ou garante a disponibilidade das versões; não é um preflight privilegiado.
O JSON do coordenador conserva o preview de comandos documentado em WORKSTATION.

`packages.plan()` conserva a API Python de comandos; referências repetidas ao
mesmo repo em vários grupos são deduplicadas. `cmd_plan` delega a cópia dos
ficheiros num único payload privado para system_root.py, em vez de executar
os antigos sudo install individualmente. Os pré-requisitos manuais são verificados
antes dessa delegação. Falha no bootstrap impede os downloads e a transação DNF.

## Âmbito de escrita

O preflight root valida todos os destinos antes de criar o journal ou publicar
ficheiros. Só aceita create-or-verify em /etc/yum.repos.d/*.repo e
/etc/pki/rpm-gpg/*, root:root 0644, sem ações de serviço ou ficheiros de substituição
misturados. Fontes e destinos têm limite de 1 MiB; pais simbólicos, links não revistos,
FIFO, dispositivos, diferenças de bytes/modo/owner e políticas desconhecidas bloqueiam.

Um ficheiro existente idêntico mantém inode e atributos, sem restorecon. Um ausente
é preparado no mesmo diretório e publicado por criação exclusiva: outro escritor
que ocupe o nome impede a cópia. O novo ficheiro exige restorecon bem-sucedido.
O motor usa os locks, estados e caminhos históricos do sistema. Não importa chaves
na base RPM, atualiza caches ou inicia serviços nesta transação de ficheiros.

Não há reconciliação automática de um ficheiro vendor alterado por atualização.
Uma diferença é um conflito a rever entre a expectativa Git e a instalação; não
autoriza repor a versão antiga. Rever o diff e a política do fornecedor antes de
atualizar uma fonte publicável ou preparar uma alteração explícita de configuração.
O bootstrap não atribui instalador histórico nem assume manutenção dos ficheiros
que DNF/RPM atualiza. Credenciais de repositórios privados continuam fora do Git.

## Recuperar

```sh
sysworkspace history --layer system --execute
sysworkspace recover --layer system
sysworkspace rollback --layer system --backup /var/backups/fedora-hyprland/TRANSACAO
```

Os últimos dois comandos são previews; acrescentar --execute apenas para a operação
revista. O journal identifica o grupo package-repositories. Rollback/recover remove
só as criações confirmadas desta transação; ficheiros que já existiam idênticos
nunca são alterados. Não há bytes anteriores para guardar quando o destino estava
ausente. Edições posteriores ficam kept; uma publicação independente conserva-se
mesmo com --force, incluindo bytes idênticos. O journal regista a identidade do
inode preparado antes de reclamar o nome e permite limpar o staging próprio após
interrupção. Preservar e rever um staging cuja identidade não corresponda.

Journals deste bootstrap são version=3 e exigem o gestor atualizado para recuperar.
Os journals normais version=2 e os caminhos legados continuam suportados. Não usar
um helper antigo para recuperar version=3. Não se migram backups, locks ou destinos
Linux. A [decisão e compatibilidade](../../docs/adr/0021-repository-bootstrap-transactions.md)
explica a mudança interna.
Em trabalho com vários checkouts, usar `./sysworkspace` a partir da árvore com
este gestor atualizado; confirmar essa versão antes de delegar na CLI global.

`repository_key_links` no mesmo manifesto permite preservar dois aliases públicos
RPM Fusion já instalados pelo vendor. Só aceita o nome relativo exato de um irmão
regular, root:root 0644, com hash igual à fonte Git e diretórios root não graváveis
por outros. O leitor abre esse irmão por um caminho independente com nofollow;
não segue o link nem cadeias. Não aceita caminhos absolutos, travessias, donos
inesperados, tipos especiais ou aliases arbitrários. Ausência do alvo continua a
criar um ficheiro regular, nunca um link. O catálogo mostra existing_key_link;
drift conserva o tipo symlink observado e compara key_target, sem falso drift de
tipo ou prova de assinatura/confiança. A configuração canónica pertence ao RPM.

DNF é uma transação posterior e independente: não há rollback conjunto de RPM,
scriptlets, repositórios e dados. Se DNF falhar ou instalar um provider que passe
a escrever o ficheiro, rever o seu estado antes de desfazer o bootstrap. Os avisos
kept e o journal importam mesmo com exit 0. [Recuperação geral](../../docs/RECOVERY.md).

## Evidência e limites

Em 22-10, a consulta RPM dirigida atribuiu /etc/yum.repos.d/protonvpn-stable.repo a
protonvpn-stable-release 1.0.5-1/noarch; o ficheiro não tinha flag config no cabeçalho
RPM. O hash do ficheiro, o registo RPM e a fonte Git coincidiam, com root:root 0644.
Isso confirma a associação e os bytes naquele instante, sem provar o instalador
ou futuras alterações. Não se reescreveu a captura anterior nem o ficheiro ativo.
O preflight deste motor passou em leitura para esse único alvo existente. Não
adquiriu lock ou criou journal e não prova permissões futuras de publicação.

Os testes temporários cobrem falhas, concorrência, edição posterior, rollback,
versões antigas e saída abrupta de processos antes/depois da publicação, incluindo
limpeza de staging. Esses testes não provam cortes de energia, SELinux privilegiado,
reboot, disponibilidade de repositórios ou efeitos de scriptlets RPM.
O cenário opt-in [package-repositories](../../automation/testing/VM.md#cenário-package-repositories)
passou a prova privilegiada em três boots: 12 fontes reais, SELinux enforcing,
idempotência, rollback, recuperação de staging e preservação de publicações
independentes. Não executou DNF; [resultados e limites](VALIDATION.md).

A revisão dos doze destinos nativos encontrou dez ficheiros idênticos e esses
dois aliases. RPM atribui links e irmãos 2020 aos release RPMs free/nonfree 44-3;
os hashes dos irmãos coincidem com as fontes Git. O preflight completo e drift
seletivo passaram em leitura, sem alterar o Fedora. Não se promoveu o inventário
a intenção de instalação nem se adotou a manutenção dos irmãos vendor.

## Providers RPM e fronteira do bootstrap — 22-10-2026

A revisão de responsabilidades consultou a base RPM para os 17 destinos públicos
de repositórios/chaves que o catálogo deriva das fontes Git, incluindo grupos
opcionais. Foram consultas -qf com plugins desativados e rc/macros de sistema
explícitos; não se leram configurações privadas ou executaram instalações,
scriptlets, downloads ou atualizações de cache.

| Destinos declarados | Provider registado na base RPM | Associação encontrada |
| --- | --- | --- |
| protonvpn-stable.repo | protonvpn-stable-release 1.0.5-1.noarch | Um ficheiro |
| rpmfusion-free.repo, rpmfusion-free-updates.repo e alias de chave Fedora 44 | rpmfusion-free-release 44-3.noarch | Três caminhos |
| rpmfusion-nonfree.repo, rpmfusion-nonfree-updates.repo e alias de chave Fedora 44 | rpmfusion-nonfree-release 44-3.noarch | Três caminhos |
| terra.repo | terra-release 44-10.noarch | Um ficheiro |
| RPM-GPG-KEY-terra44 | terra-gpg-keys 44-6.noarch | Uma chave pública |

Nos oito destinos restantes a consulta não estabeleceu provider. Isso não prova
ausência do ficheiro, origem manual, instalador histórico ou falta de responsável.
A consulta de cabeçalhos também não verifica os bytes atuais, flags de configuração,
confiança da chave, opções carregadas ou disponibilidade numa reinstalação.

Nenhum release RPM está declarado como requisito em grupos.pacotes. Não há motivo
comprovado nesta revisão para acrescentá-los ou trocar o motor de bootstrap:
create-or-verify cria só ausências e recusa substituir diferenças; DNF/RPM continua
responsável pelo ciclo de vida dos providers nativos. A cópia Git é uma expectativa
de bootstrap verificável, não um escritor concorrente de atualizações vendor.
Se um upgrade legítimo mudar esses ficheiros, rever a expectativa/procedimento;
não aplicar uma versão Git antiga para eliminar o conflito.

As observações detalhadas ficam privadas em local/. Naquela etapa, a revisão não fechou as
revisões de origem, intenção e recuperação dos pacotes observados, não acrescentou
arestas efetivas ao grafo nem modificou a baseline antiga ou a configuração ativa.

## Decisão administrativa dos quatro providers — 24-10-2026

A regra repository-provider de capture-policy.json tem agora lifecycle e
responsibility_review, usando o mesmo contrato dos pacotes observados. DNF/RPM
conserva as transações/payloads vendor; o instalador histórico fica não atribuído
por essa decisão, sem transformar @commandline numa URL de instalação.
Não há novo requisito de reinstalar os quatro release RPMs nem de fixar as suas
versões. A reconstrução dos repositórios declarados usa as fontes/bootstrap
existentes e a sua seleção por grupo; isso não certifica todas as opções nativas
ou copia repositórios privados.

O bootstrap continua create-or-verify: cria ausências, verifica os existentes e
recusa diferenças. Um upgrade legítimo do provider exige rever fontes/conflitos
e eventuais .rpmnew; não autoriza substituir automaticamente o vendor por uma
cópia Git anterior. A recuperação de ficheiros usa o journal system próprio; a
recuperação de transações RPM continua manual, com plano/artefactos e revisão dos
efeitos externos, sem rollback conjunto fictício.

A consulta atual dos quatro nomes confirmou as versões listadas na tabela acima;
não reescreveu a captura de protonvpn-stable-release 1.0.4-1 nem afirmou que a
versão atual 1.0.5-1 é drift. Não consultou sockets/VPN, importou chaves ou abriu
conteúdos de repositórios. A triagem administrativa fica revista nesse âmbito;
histórico, presença futura, payload/configuração efetiva e recuperação nativa
continuam explicitamente não certificados. Relatório privado em
local/repository-provider-responsibility-current.json.

## Conciliação dos seeds RPM Fusion — 24-10-2026

A revisão final encontrou apenas uma linha vazia final em cada ficheiro nativo
rpmfusion-nonfree.repo e rpmfusion-nonfree-updates.repo, ausente das fontes Git.
Todas as opções INI coincidiam e rpm --verify --noscripts do provider nonfree
passou, sem scripts ou alteração do sistema. A verificação contra o cabeçalho
local não autentica independentemente o artefacto de instalação.

A tentativa de conservar essa linha nas fontes foi recusada pelo git diff --check
do hook e retirada antes do commit. O controlo e os ficheiros vendor permanecem
inalterados. O bootstrap continua estrito: nestes dois destinos existentes
recusaria a diferença de bytes; a equivalência INI não é aceite automaticamente.
Não executar bootstrap/DNF para os normalizar. As fontes mantêm a configuração
revista para criação em instalações novas; uma futura adoção desses ficheiros
vendor exige um contrato próprio, sem contornar o hook ou substituir o provider.

check.py e os 53 testes direcionados de packages/repository-bootstrap/
repository-sources passaram. Dos 19 destinos públicos declarados, 16 existentes
coincidem, dois têm esta exceção vendor e vscode.repo continua ausente no contexto
consultado; pertence ao grupo dev opcional, sem adoção. Não se afirma que o
bootstrap seria uma operação sem mudanças neste anfitrião.
[Revisão e limites](../../docs/reviews/2026-10-24-final-configuration-review.md).

## Chave Microsoft do VS Code — 05-12-2026

`dnf5-automatic` falhou com «Signature verification failed … Canceled by the user»
quando chegou `code` 1.149: a chave da Microsoft nunca tinha sido importada na base
RPM e o modo automático não confirma importações. A transação inteira (curl, uv,
uwsm, tailscale e outros 30 pacotes) ficou por aplicar.

A chave pública passou a fonte Git (`keys/RPM-GPG-KEY-microsoft`, fingerprint
`BC528686B50D79E339D3721CEB3E94ADBE1229CF`, sha256 em `manifests/assets.json`) e
`vscode.repo` aponta para `file:///etc/pki/rpm-gpg/RPM-GPG-KEY-microsoft`. O bootstrap
instala-a com as restantes chaves; a primeira instalação interativa confirma a
importação. Num anfitrião já instalado: `sudo rpm --import
/etc/pki/rpm-gpg/RPM-GPG-KEY-microsoft`. Verificação: `sysworkspace health` sem
`dnf5-automatic.service` em falha e `rpm -qa 'gpg-pubkey*' | grep -i bc528686`.

Os restantes repositórios com `gpgkey` remota (COPR, Brave, Docker, Proton,
Tailscale) têm a chave já importada; se `health` voltar a mostrar
`dnf5-automatic.service`, ver o journal da unidade antes de alterar repositórios.
