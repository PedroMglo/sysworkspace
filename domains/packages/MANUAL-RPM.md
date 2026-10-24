# Artefactos RPM manuais revistos

Um RPM observado com from_repo=@commandline não identifica o ficheiro que o
instalou. Uma receita rpm-artifact-review regista um candidato público fixado por
URL, tamanho, SHA-256 e identidade RPM. Não é um requisito de instalação, prova
da origem histórica ou substituição do DNF. applications.json referencia a receita;
o catálogo deriva a relação manual-artifact-candidate sem alterar o gestor do pacote.

## Consultar e verificar

```sh
sysworkspace inspect app:dbeaver --json
sysworkspace inspect observed-package:dbeaver-ce --json
sysworkspace prepare dbeaver --rpm /caminho/absoluto/candidato.rpm --json
sysworkspace prepare dbeaver --rpm /caminho/absoluto/candidato.rpm
```

O preview JSON só mostra o comando, sem ler o RPM. A execução normal não tem
rede: exige o ficheiro explícito, recusa links/pais simbólicos, ficheiros especiais,
tamanho/hash ou identidade diferentes e nunca descarrega o artefacto. Copia apenas
esse ficheiro para um temporário privado e compara os mesmos bytes que o RPM lê.
Consulta o cabeçalho com /usr/bin/rpm, plugins desativados, rc/macros da distribuição,
HOME temporário e ambiente mínimo. O temporário é removido no fim, incluindo falhas.
Não extrai payloads, executa scriptlets, inicia aplicações ou abre perfis privados.
--write é recusado para este modo. --target-home só se aplica aos prefixos da conta.

O checksum publicado e o download HTTPS identificam o candidato revisto. O
verificador não autentica uma assinatura RPM, audita a fonte, testa segurança da
versão ou compara todos os ficheiros instalados. Uma validação concluída não fecha
automaticamente a revisão de intenção, origem histórica ou recuperação do pacote.

## Alterar, instalar e recuperar

Rever uma nova receita em Git, incluindo as fontes primárias e o procedimento da
aplicação; o gate valida o contrato. A receita não usa latest nem atualiza a versão
automaticamente. Obter o RPM pelo URL da receita fora desta CLI e verificar antes
de preparar qualquer transação DNF. Não executar instaladores remotos por pipe.

Uma instalação ou atualização é uma operação DNF separada, com plano revisto,
dependências, scriptlets, espaço e compatibilidade dos dados. Exige a autorização
correspondente e artefacto anterior recuperável. Dry-run/assumeno não prova efeitos
futuros e pode consultar ou escrever caches. Esta etapa não executa essa operação.

Repor uma receita em Git reverte a decisão documental, sem alterar o sistema.
Reverter uma transação RPM exige rever o DNF e conservar o artefacto anterior;
dnf history undo não garante disponibilidade de versões nem recupera dados da
aplicação. Backups e compatibilidade dos dados seguem o procedimento específico.
As receitas não pertencem aos journals HOME/system e não os substituem.

## Preservação administrativa dos pacotes — 24-10-2026

A regra existente para DBeaver e Docker Sandbox em capture-policy.json tem agora
lifecycle e responsibility_review explícitos. DNF/RPM conserva as transações e a
associação administrativa dos payloads. O instalador histórico é aceite como
desconhecido; reconstrução pessoal não foi pedida. Não se acrescentam requisitos
nem se instalam automaticamente as versões observadas ou candidatas.

```sh
sysworkspace inspect observed-package:dbeaver-ce --json
sysworkspace inspect observed-package:docker-sbx --json
sysworkspace inspect app:dbeaver --json
sysworkspace inspect app:docker-sbx --json
```

Os candidatos, hashes, versões e URL têm fonte única nas receitas referenciadas
pelas aplicações. A consulta conserva manual_artifact_candidates; uma candidatura
não atribui o ficheiro que instalou o pacote. As receitas tinham passado bytes e
cabeçalho nativos na revisão de 21-10. Em 24-10, uma leitura dos cabeçalhos instalados
voltou a encontrar identidades coincidentes com as receitas, sem ler payloads,
scriptlets, workspaces, ligações ou sandboxes. Não é prova de assinatura, integridade
instalada, compatibilidade Fedora ou recuperação dos dados.

O motivo original da observação de 20-10 conserva a data e o texto capturados;
a decisão atual está em package_responsibilities. Não se reescreve um snapshot
histórico para lhe atribuir uma revisão posterior. A política não gere overrides,
configurações da aplicação ou estado privado. manager=none e classificação MANUAL
do recurso mantêm a separação entre associação/preservação e deployment.

Para uma reconstrução opcional, escolher explicitamente o candidato, verificá-lo
com prepare e rever a transação DNF completa. Conservar o artefacto anterior e o
plano de recuperação apropriado; rever migrações e consumidores antes de instalar,
atualizar ou remover. Não usar instalação, execução do cliente, login ou criação
de uma sandbox como teste do inventário. [DBeaver](../development/DBEAVER.md) e
[Docker Sandbox](../containers/DOCKER-SANDBOX.md) conservam os passos específicos.

A revisão é administrativa e limitada aos payloads associados ao RPM. Origem,
estado efetivo, overrides e recuperação nativa continuam unverified. Retirar a
revisão reabre a triagem; um candidato isolado não a fecha. ChatGPT mantém
revisão própria e não herda esta decisão pelo nome da família. O LinuxToys tem
[decisão própria](../automation/LINUXTOYS.md): em 24-10 o utilizador cancelou a
remoção, mantendo a instalação. Não há remoção ou espera offline pendente.
O leitor deve suportar lifecycle manual-source antes de receber esta política;
para voltar ao anterior, reverter código e metadados juntos. Não mudaram schemas
de observações, journals, locks ou caminhos de recuperação.
