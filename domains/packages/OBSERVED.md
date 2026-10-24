# Pacotes observados fora da instalação declarada

O RPM/DNF conserva a gestão destas instalações; o sysworkspace inventaria-as sem
as acrescentar a grupos. `inspect observed-package:NOME --json` mostra a decisão
publicada; `manifests/capture-policy.json` define as famílias e os motivos.
Os nomes e versões observados ficam em `manifests/observed/`; não duplicar aqui
listas de instalação. As datas são importantes: uma observação não prova presença
atual, intenção de reinstalar, assinatura ou integridade dos bytes.

A revisão administrativa atual tem 65 nomes, incluindo os dois
[RPMs manuais preservados](MANUAL-RPM.md#preservação-administrativa-dos-pacotes--24-10-2026).
É uma decisão explícita de gestão/preservação; não significa 65 instalações
desejadas ou configurações efetivas verificadas. As revisões datadas abaixo
conservam as contagens e os âmbitos de cada etapa.

## Metadados publicados na consulta

O campo `published_rpm` de `inspect` projeta o ficheiro existente
`manifests/observed/rpm.tsv`, sem executar RPM/DNF nem criar recursos a partir das
suas linhas. Inclui todas as versões/arquiteturas publicadas de cada nome, razão
de instalação, rótulo de repositório e disposição histórica. A ordenação é apenas
lexical para serialização; não escolhe uma versão mais recente nem substitui a
comparação de versões do RPM. A disposição da captura também não substitui uma
decisão atual em `capture-policy.json`.

```sh
sysworkspace inspect observed-package:kernel --json
sysworkspace inspect observed-package:protonvpn-stable-release --json
sysworkspace inspect package:proton-vpn-gtk-app --json
```

`snapshot_available` distingue o ficheiro ausente de um snapshot publicado;
`status=not-published` só indica ausência de registos desse nome, nunca ausência
do pacote na máquina. `snapshot_sha256` identifica os bytes da fonte. O TSV não
guarda data: `snapshot_date=null` é explícito, e o histórico Git permite consultar
a publicação. Não se atribui a data de outro artefacto que pode ter sido escrito
separadamente. `current_presence_verified` e `installer_verified` ficam false.

Os parsers públicos partilhados estão em
`scripts/workstation_core/package_metadata.py`; `packages.origin_rows`,
`packages.observed_repository` e `packages.DEPENDENCY_REASONS` mantêm as interfaces
anteriores. Captura e catálogo usam o mesmo contrato de motivos/rótulos, sem
importar o gestor de deployment para esta consulta. O leitor recusa symlinks,
tipos especiais, ficheiros excessivos e registos contraditórios. Os pseudo-registos
RPM `gpg-pubkey` são reconhecidos separadamente, sem criar recursos ou confiar
automaticamente nas chaves. Nenhum escritor, journal ou lock mudou.

A leitura dirigida de 22-10 consultou os mesmos 66 nomes pendentes por DNF com
`--cacheonly --installed`: 78 registos, 39 User e 39 External User. As razões
coincidem com a captura; 77 registos completos coincidem após normalizar só o
epoch zero. A exceção é `protonvpn-stable-release`: observado agora 1.0.5-1/noarch
do repositório `protonvpn-fedora-stable`, contra 1.0.4-1/noarch de `@commandline`
na captura. Não se reescreveu a baseline nem se classificou a atualização como
drift estático. Estes metadados não provam o instalador, a intenção pessoal ou
o procedimento de reconstrução; naquela etapa, as 66 revisões continuaram abertas. O relatório
dirigido fica privado em `local/package-reason-review-native.json`.

DBeaver e Docker Sandbox têm agora candidatos oficiais da versão observada,
fixados em receitas junto dos respetivos domínios. O [verificador RPM](MANUAL-RPM.md)
compara o artefacto fornecido com o hash/tamanho e o cabeçalho esperados. Os candidatos
não provam qual ficheiro originou a instalação atual; intenção, recuperação e
compatibilidade dos dados continuam pendentes. [ChatGPT desktop](../development/CHATGPT-DESKTOP.md)
tem agora referência oficial RPM/canal e paths vendor documentados; a consulta
dos artefactos devolveu HTTP403, sem candidato fixado. A origem histórica e a
reconstrução/recuperação verificadas continuam por rever.

## Responsabilidades e recuperação

| Família da política | Finalidade e gestão | Alteração, validação e recuperação |
| --- | --- | --- |
| base | Fedora, kernel, bootloader, layout e política da distribuição; DNF/ferramentas Fedora conservam a gestão | Não reinstalar kernels antigos por aparecerem no snapshot. Consultar RPM/DNF e [boot](../system/BOOT.md); alterações de arranque exigem plano próprio, media e recuperação verificada. |
| installer | Componentes da imagem de instalação/live; não são automaticamente aplicações pessoais | Preservar o estado observado. A classificação não autoriza remoção nem prova que deixaram de ser necessários. Reinstalação segue a distribuição e a imagem de instalação. |
| repository-provider | RPMs de bootstrap de repositórios | As fontes/chaves Git definem a expectativa inicial create-or-verify; DNF/RPM conserva as atualizações dos ficheiros vendor. Uma diferença exige rever o plano/fontes e eventuais .rpmnew; não restaurar a cópia Git antiga automaticamente. Rollback do bootstrap só recupera as suas criações, sem desfazer a transação RPM. [Contrato](REPOSITORIES.md#providers-rpm-e-fronteira-do-bootstrap--22-10-2026). |
| hardware-manual | CUDA, integração NVIDIA de containers e módulos ligados ao kernel | [Procedimento manual e limites](../hardware/PACKAGES.md). Não instalar kernels/kmods de outra máquina nem alterar drivers ou inscrições de assinatura durante inventário. RPM/DNF conserva o payload; não há novos requisitos SDK/toolkit nem prova de recuperação física. |
| manual-source | DBeaver, Docker Sandbox e ChatGPT observados com origem DNF @commandline | O rótulo não identifica o ficheiro original ou o instalador. DBeaver/Docker Sandbox têm candidatos fixados e preservação nativa explicitamente revista, sem requisito de reinstalação; ChatGPT mantém revisão própria. Não capturar perfis, ligações, sandboxes, volumes ou dados. Transação, compatibilidade e recuperação nativa continuam separadas. |
| external-native | Quarenta RPMs identificados por metadados: BCC, LLVM/Clang 21, bibliotecas Python/nativas, AppStream RPM Fusion e ferramentas WireGuard | A política enumera os nomes revistos e exige a razão DNF External User. Se a razão mudar, o caso volta a review. Não atribui instalador, consumidores ou intenção de reinstalação; a origem histórica pode continuar unknown. Não são venvs nem dados de projetos. |
| external-application | LinuxToys identificado por RPM/DNF, com evidência publicada User | Preservação manual explícita após cancelamento da remoção em 24-10; sem requisito de reinstalação ou delegação de outros recursos. Não executar ações durante inventário. O repo observado não prova build/bytes, uso atual ou intenção de instalar noutra máquina. |
| review | Origem/finalidade ou intenção ainda incompleta | User, External User e razões desconhecidas não viram requisitos. Manter a revisão aberta; Group, Dependency e Weak Dependency são metadados DNF, sem provar todos os consumidores ou necessidade atual. |

## Ciclo de vida nativo e âmbitos ainda por rever

As regras base e installer de manifests/capture-policy.json têm uma decisão
administrativa lifecycle, com manager, disposition, motivo, reviewed_at e referências
públicas. A classificação e esta decisão partilham scripts/workstation_core/package_policy.py;
a captura conserva apenas a observação, sem copiar a política para a baseline.
Não há uma segunda lista de pacotes desejados. O validador de metadados públicos
é partilhado com as políticas de aplicações, mantendo a interface Python anterior.

```sh
sysworkspace inspect observed-package:kernel --json
sysworkspace inspect observed-package:dracut-live --json
sysworkspace coverage --pending --json
```

package_responsibilities.lifecycle identifica DNF/RPM como gestor das transações
nativas. distribution-base preserva a gestão Fedora de base/boot; preserve-observed
conserva os componentes de instalação observados. Nenhuma disposição autoriza
remoção, fixa versões antigas ou acrescenta requisitos a packages.json.
A política só se projeta quando a primeira regra corresponde ao nome e à classe
publicada; uma classe antiga diferente ou condição de razão DNF sem evidência
não recebe a decisão nova. A precedência de declarações pessoais permanece.

O gestor exterior continua none: a decisão limitada de ciclo de vida não atribui
quem instalou originalmente o pacote, quem gere cada configuração ou como recuperar
os efeitos de uma transação. Sem uma responsibility_review explícita, coverage mantém essas dimensões abertas junto da
responsabilidade conhecida. Na primeira etapa havia 14 recursos com essa decisão
(11 de base e três de instalação), dentro das mesmas 66 revisões de pacotes.
As famílias manual-source e hardware-manual conservam os seus contratos anteriores;
external-native tem agora a decisão condicional descrita abaixo. Nenhuma recebe
a política de base apenas por ser RPM.

A leitura dirigida de 21-10 confirmou os 14 nomes por metadados RPM locais, sem
plugins, rc/macros pessoais ou execução de programas instalados. Havia três versões
para cada um dos seis nomes kernel selecionados; não se copiam essas versões para
requisitos nem se atualiza retrospectivamente a captura de 20-10. Isso não prova
assinaturas, bytes, necessidade atual de todos os componentes ou ausência de outros.

Alterar esta decisão no manifesto, rever inspect/coverage e executar check.py e
os testes de captura/catálogo. São consultas offline; não executam DNF, grubby ou
kernel-install. A reversão desta política repõe a fonte Git anterior e não muda
pacotes. Alterações reais seguem o plano do gestor adequado e os procedimentos
[de recuperação](../../docs/RECOVERY.md) e [boot](../system/BOOT.md); a recuperação
de ficheiros sysworkspace não desfaz scripts RPM ou o arranque.

## Ciclo de vida externo condicionado à evidência — 23-10-2026

Quatro regras external-native existentes têm agora lifecycle rpm-dnf /
preserve-observed em capture-policy.json. Não são uma lista de instalação:
identificam o responsável pelas transações RPM/DNF, com origem histórica,
configuração, recuperação e intenção de reinstalação separadas. O conjunto
revisto tinha 40 nomes; wireguard-tools já tem representação por provider RPM
externo no catálogo e conserva essa autoridade. Os outros 39 recebem a nova
projeção; com os 14 de base/installer, há 53 decisões de lifecycle consultáveis.

```sh
sysworkspace inspect observed-package:bcc --json
sysworkspace inspect observed-package:llvm21-libs --json
sysworkspace inspect package:wireguard-tools --json
sysworkspace coverage --pending --json
```

A classe em coverage.json não transporta a razão que a sustentou. Por isso a
regra condicional só se projeta após o parser do RPM TSV existente confirmar
registos desse nome, todos com External User e disposição external-native.
Snapshot ausente, vazio, tipo/classe/razão divergente ou uma versão concorrente
discordante impedem a atribuição. Mantém a precedência da primeira regra; não
salta para outra decisão conveniente. Não consulta RPM/DNF, modifica a baseline
ou transforma unknown em ok. published_condition referencia o hash da fonte e a
contagem de registos; snapshot_date=null permanece porque o TSV não guarda data.

Alterar a decisão exige editar as quatro regras e rever inspect/coverage/testes.
Reverter a fonte Git retira a atribuição administrativa, sem afetar pacotes.
Uma futura transação exige plano DNF, análise dos consumidores e procedimento de
recuperação próprio: history não garante artefactos antigos nem restitui todos
os efeitos dos scripts/dados. Nenhum writer de ficheiros, requisito, destino ou
seleção de aplicação mudou. As 66 revisões de pacotes e 159 revisões totais
permanecem; conhecer o gestor de transações não resolve as outras dimensões.

## Evidência de leitura em 20-10-2026

A revisão dirigida dos 25 nomes anteriormente pendentes obteve 36 registos DNF
para 24 nomes instalados. A consulta RPM do nome antigo kmod-nvidia-7.2.9-200.fc44.x86_64
respondeu explicitamente que não estava instalado; não se generaliza isso aos
outros kernels ou a uma falha de consulta. A máquina já tinha versões de kernel
mais recentes do que a captura de 17-10. Não se removeram versões nem se mudou o boot.

DBeaver e Docker Sandbox reportavam @commandline. CUDA reportava
cuda-fedora44-x86_64 e NVIDIA Container Toolkit reportava nvidia-container-toolkit.
Os módulos NVIDIA reportavam @commandline e source RPM nvidia-kmod; isto não
identifica por si só o processo histórico que os construiu. Akmods é uma hipótese
coerente com a instalação declarada, não uma atribuição comprovada pelo nome.

Quatro registos desta seleção tinham um identificador opaco de instalador.
São publicados como installer-origin-unconfirmed; não se convertem em fedora.
O campo from_repo é evidência histórica do DNF, não verificação de assinatura,
disponibilidade futura ou prova de que o repositório continua configurado.

Os 43 casos novos da baseline foram revistos com summaries e source RPM, além de
DNF: 40 External User têm disposição condicional por família; as três aplicações
User ficam manuais/externas. Nenhum deixa a fila de responsabilidade/origem por
ganhar uma disposição explicada. O validador continua a recusar review sem
decisão; não foi relaxado nem recebeu uma exceção para esta captura.

Em 21-10, wtype passou a requisito explícito desktop-base para o helper global
pet-desktop revisto. A versão RPM instalada foi lida separadamente, com data na
declaração; não houve instalação nem simulação de teclas. A captura de 20-10
conserva a classificação histórica, sem reescrever o que então era conhecido.

## Consultar sem alterar a máquina

```sh
sysworkspace coverage --pending --json
sysworkspace inspect observed-package:dbeaver-ce --json
rpm -q --qf '%{NAME}\t%{VERSION}-%{RELEASE}.%{ARCH}\t%{SOURCERPM}\n' -- dbeaver-ce
dnf --cacheonly repoquery --installed --qf '%{name}\t%{evr}.%{arch}\t%{from_repo}\t%{reason}\n' -- dbeaver-ce
python3 scripts/capture_inventory.py
```

O último comando é preview: informa os artefactos, sem escrever fontes. --write
publica explicitamente apenas os metadados revistos, sem adotar instalações.
Erros de consulta, linhas malformadas e origens contraditórias impedem a captura.
Ausência de uma linha de origem para um RPM observado conserva unknown e review;
não transforma a instalação numa dependência. Para desfazer uma captura, repor os
artefactos revistos em Git; isso não instala/remove nada no Fedora.

packages.py capture atualiza versões/origens dos pacotes declarados só após obter
metadados completos. Falha de DNF preserva manifesto e origens. As escritas são
atómicas por ficheiro, sem transação conjunta entre os dois artefactos; numa falha
de disco/interrupção entre escritas, rever o diff antes de usar --locked. Git
permite repor a revisão anterior. Não foi exercida falha física de disco.

Contrato upstream: [repoquery e campos de metadados](https://dnf5.readthedocs.io/en/latest/commands/repoquery.8.html)
e [razões de instalação](https://github.com/rpm-software-management/dnf5/blob/main/libdnf5/transaction/transaction_item_reason.cpp).

## Atualização dirigida das bibliotecas externas — 23-10-2026

A consulta selecionou apenas os 40 nomes já classificados external-native nas
regras existentes. RPM reportou cabeçalhos para todos; DNF instalado/cache-only,
com plugins/repositórios desativados, continuou a reportar External User nos
40 nomes. Isso confirma os metadados daquela leitura, sem identificar instalador
histórico, todos os consumidores, integridade dos binários ou intenção de reinstalar.
Não se resolveu uma transação, atualizou cache, importou Python/LLVM ou consultou
dependências/ambientes de projetos.

Trinta e nove nomes não têm entradas com flag config nos cabeçalhos consultados.
Isso não demonstra ausência de estado pessoal, configuração de aplicações ou
outros inputs. llvm21-libs tem /etc/ld.so.conf.d/llvm21-x86_64.conf, flags cn.
A leitura regular limitada, sem seguir links e com metadados/cabeçalhos estáveis,
confirmou digest SHA256, modo e root:root iguais à base RPM. Não se exportou o
conteúdo, correu ldconfig, carregou LLVM ou alterou o linker/configuração.

Esse input conserva a gestão vendor DNF/RPM; não ganha cópia Git nem outro writer.
Um upgrade ou conflito futuro exige rever o pacote e eventuais .rpmnew, não
restaurar automaticamente o conteúdo antigo. A comparação não valida assinatura,
SELinux/ACL/outros atributos, configuração efetiva do loader ou rollback dos
efeitos de uma transação. As dimensões ainda desconhecidas das 66 revisões de
pacotes permanecem abertas, sem forçar dependências a requisitos pessoais.

Relatórios privados local/external-native-library-metadata-current.json e
local/llvm21-loader-configuration-current.json. Não houve mudanças de pacotes,
configuração ou estado da atualização offline pendente.

## Revisão de responsabilidades — 24-10-2026

As seis regras com lifecycle têm agora uma responsibility_review autoritativa no
mesmo manifesto: **14 nomes base/installer e 39 bibliotecas/ferramentas externas**.
A decisão é preservar a gestão nativa, com origem histórica desconhecida aceite;
não é afirmar que os 53 pacotes foram instalados pelo Fedora ou que cada input
está inventariado. Não há nova lista de instalação, gestor de ficheiros ou captura.

| Âmbito | Decisão / responsável |
| --- | --- |
| Transações e payload pertencente ao RPM | DNF/RPM conserva a gestão; o sysworkspace não publica cópias concorrentes. |
| Origem histórica | Desconhecida, aceite explicitamente nesta revisão; não é evidência de instalador. |
| Reconstrução base | Instalar uma base Fedora compatível. A distribuição escolhe os seus componentes; a captura não obriga a instalar todas as variantes, kernels antigos ou headers. |
| Installer e external-native | Sem requisito pessoal de reinstalação. Só uma necessidade futura declarada justifica pedir pacotes; o solver nativo resolve as dependências dessa operação. Não se inferem consumidores atuais. |
| Overrides, outros inputs, estado privado e efetivo | Permanecem não verificados por esta decisão; recursos já declarados conservam os seus gestores e revisões. A falta de flag config no RPM não prova ausência de configuração. |
| Recuperação | Procedimento manual nativo, dependente da transação, artefactos e efeitos envolvidos. Não há rollback automático certificado para estes 53 pacotes. |

`inspect` expõe package_responsibilities.review, o âmbito, o procedimento e os
campos unverified. `coverage` separa package_responsibility_reviews da fila de
responsabilidades ainda sem decisão; manager=none, classificação, declarative=false,
histórico desconhecido e effective_state=not-verified conservam o seu significado.
A decisão administrativa fecha a triagem **nesse âmbito**, sem certificar o
estado efetivo. Retirar a revisão reabre a fila; perder a evidência External User
reabre também a decisão condicional. Uma regra de classificação/lifecycle isolada
não basta para fechar a triagem. As origens manuais, drivers e providers continuam
na fila própria; wireguard-tools conserva o provider externo anterior.

### Consulta, alteração e recuperação

1. Consultar `sysworkspace inspect observed-package:kernel --json` (ou outro nome),
   `sysworkspace coverage --json` e os metadados RPM/DNF locais. Rever data, todas
   as versões, ficheiros e efeitos conhecidos; não executar scripts de verificação
   de pacotes desconhecidos. `rpm -q --configfiles -- NOME` consulta os paths que
   o cabeçalho marca config, sem ler os seus conteúdos ou executar o programa.
2. Para mudar a decisão, editar capture-policy.json e rever inspect/coverage/testes.
   Para pedir uma instalação pessoal, acrescentar deliberadamente o requisito a
   packages.json e rever o plano existente; não converter esta política em apply.
3. Antes de alterar pacotes, guardar a transação e os artefactos necessários,
   identificar scriptlets/serviços e guardar privadamente os inputs que serão
   afetados. Rever o plano DNF e a capacidade de recuperação antes da execução.
4. Para recuperar uma transação concreta, consultar o histórico nativo e preparar
   undo/rollback com os RPMs necessários. Rever o plano integral: disponibilidade
   dos artefactos, alterações posteriores e efeitos externos podem impedir uma
   reposição. O histórico DNF não é backup dos dados nem da configuração gerada.
   Boot segue também o [procedimento próprio](../system/BOOT.md); nunca experimentar
   recuperação de kernels/boot na máquina ativa.
5. Reverter apenas esta decisão em Git não altera o Fedora. Para ficheiros próprios
   já geridos, usar [RECOVERY](../../docs/RECOVERY.md); esse journal não recupera
   transações RPM ou os seus efeitos externos.

A leitura dirigida de 24-10 consultou cabeçalhos dos 14 nomes base/installer.
Grubby declara /etc/sysconfig/kernel e kernel-modules-extra declara seis inputs
blacklist em /etc/modprobe.d. Os sete caminhos regulares coincidiram em SHA256,
modo e root:root com os cabeçalhos locais, incluindo as três versões instaladas
de kernel-modules-extra. São paths vendor preservados, sem fontes Git novas.
Systemd-oomd-defaults lista três inputs vendor em /usr/lib/systemd, embora não
os marque config: a lista de flags não é um inventário universal de configuração.
Não se verificou a precedência efetiva desses inputs, SELinux/ACL, assinatura,
boot, ausência de overrides ou recuperação de scriptlets. As bibliotecas têm a
[leitura anterior](#atualização-dirigida-das-bibliotecas-externas--23-10-2026).
Relatórios privados package-base-vendor-metadata-current.json e
package-base-vendor-config-current.json em local/. Nenhuma transação foi executada.

Fontes: [consulta, atributos e flags RPM](https://rpm.org/docs/6.0.x/man/rpm.8),
[histórico/undo/rollback DNF5](https://dnf5.readthedocs.io/en/latest/commands/history.8.html)
e [installonlypkgs/installonly_limit](https://dnf5.readthedocs.io/en/latest/dnf5.conf.5.html#installonlypkgs).

### Extensão a providers e hardware — 24-10-2026

As regras repository-provider e hardware-manual têm depois a mesma revisão
administrativa: quatro providers e cinco RPMs ligados a NVIDIA/CUDA, somando
**62 nomes revistos em oito regras**. A decisão mantém RPM/DNF, payload vendor,
origem histórica não atribuída pela política e recuperação manual. Não acrescenta
requisitos, importa confiança, recompila módulos ou adota outros inputs.

`inspect` encaminha diretamente para os procedimentos de
[providers/bootstrap](REPOSITORIES.md#decisão-administrativa-dos-quatro-providers--24-10-2026)
ou [hardware](../hardware/PACKAGES.md), mantendo os recursos de bootstrap e o grupo
NVIDIA existentes. O primeiro não deve sobrescrever um upgrade legítimo do vendor;
o segundo continua opt-in e não reinstala os kmods antigos da captura. SDK CUDA e
toolkit de containers não passam a requisitos apenas por existirem na máquina.

As decisões seguintes preservaram DBeaver e Docker Sandbox como RPMs manuais;
ChatGPT continua com revisão própria. A regra de classificação, por si só, não
fecha intenção, artefactos ou recuperação. Em 24-10 o utilizador cancelou a
remoção do [LinuxToys](../automation/LINUXTOYS.md): instalação preservada manualmente,
sem requisito de reinstalação ou leitura do registo privado. A revisão exige
que todos os registos RPM publicados confirmem User e external-application;
evidência ausente ou contraditória reabre a revisão. Não houve transação DNF
nem nova consulta da fila offline para este cancelamento.
