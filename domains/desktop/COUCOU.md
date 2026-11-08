# Coucou: integração global e instalação por utilizador

O código, build, dependências e dados do Coucou pertencem ao projeto da aplicação.
Este domínio gere a integração global da conta. A receita
[coucou-fork.json](recipes/coucou-fork.json) identifica o artefacto selecionado;
não constitui uma prova de reconstrução da sua fonte.

## Fonte e entrega incremental mochi.33 — 08-11-2026

A receita passa a selecionar o RPM mochi.33 construído nativamente da composição local1219. Os inputs e o arquivo de fontes selecionadas estão fixados por hash no projeto Coucou; o HEAD histórico indicado não contém todo esse trabalho. Commits/push Coucou continuam suspensos, `source.commit=null` e não há alegação de assinatura Git da fonte ou rebuild bit a bit. O relay previamente confiado permanece byte a byte igual.

O RPM e o prefixo privado de QA foram verificados pelo instalador restrito existente (13 ficheiros permitidos, relay e recursos Copilot exatos, dependências ELF presentes). A app empacotada assumiu a identidade normal `fr.louisraille.coucou` e mostrou a versão33 e a página dos pets no desktop real, com perfil core gerado e bus privado sem autoativação. Nenhum modelo foi chamado. A vista Flow identificou metadados de modelos instalados; este ensaio não comprova isolamento de todas as preferências legadas Flow, áudio físico, aceitação humana ou conclusão de Guardian/autonomia.

A versão operacional anterior32 está preservada pelo recibo, RPM retido e prefixo. A receita anteriormente registada25 mantém-se como referência histórica separada. A fonte do launcher seleciona33; o helper adota a compatibilidade já ativa com sockets `dms`/`danklinux`, conservando UID/tipo/campos/limites, e o desktop entry conserva o encaminhamento já ativo para o launcher desta conta. Isto não aplica preferências, não ativa autostart/serviços e não altera Wi-Fi ou Sistema. A publicação do prefixo e a ativação HOME são passos separados, com os journals locais próprios.

A ativação foi concluída na mesma data, após Quit normal da32 e backup nativo verificado dos dados Coucou (16 ficheiros). O gestor HOME aplicou apenas o launcher e o desktop entry; o helper já coincidia com a fonte. O processo ativo33, o dono D-Bus `fr.louisraille.coucou.SingleInstance`, a versão visível e o percurso Pets foram confirmados. Dos 45 ficheiros existentes observados antes do arranque, 44 conservaram os bytes e apenas `coucou.log` mudou; nenhum desapareceu. A prova local está em `release33-native/INSTALLED33-VERIFIED.json`, referenciada pela receita. Isto verifica a entrega incremental, sem fechar a aceitação do objetivo integral.

Os registos seguintes descrevem a entrega anterior25 e não substituem a receita atual.

## Fontes e responsáveis

| Recurso | Fonte autoritativa / responsável | Destino e recuperação |
| --- | --- | --- |
| Versão e SHA-256 do artefacto | Receita neste domínio; build no projeto Coucou | RPM fornecido explicitamente pelo operador; preservar o artefacto |
| Ficheiros imutáveis da aplicação | `scripts/coucou_user_install.py`, delegado por `prepare` | `~/.local/opt/coucou/VERSÃO`; publicar versões novas sem substituir as existentes |
| Seleção da versão e helper DMS | `home/.local/bin/coucou` e `home/.local/libexec/coucou-dms-environment`, declarados em files.json | Mesmos caminhos relativos em HOME; plan/apply/rollback do gestor HOME |
| RPM de sistema | Pré-requisito MANUAL, protegido por packages.json | Fallback `0.5.1-mochi.6`; preparar o prefixo não altera esse RPM |
| Preferências selecionadas | Fragmentos declarados em files.json | Gestão parcial; conciliação com a versão atual ainda pendente |
| Código, ambientes, pets, conversas, sessões e credenciais | Projeto/aplicação e gestão privada local | Nunca capturados ou restaurados por este procedimento |

Não criar um segundo instalador Ansible ou outro escritor para estes destinos.
O [ADR 0011](../../docs/adr/0011-manual-application-prefix.md) define a separação.

## Consultar e preparar

```sh
./sysworkspace inspect coucou
./sysworkspace inspect recipe:domains/desktop/recipes/coucou-fork.json --json
./sysworkspace paths home:.local/bin/coucou
# Valida o RPM fixado e o prefixo existente; não escreve nem inicia a aplicação:
./sysworkspace prepare coucou --rpm /CAMINHO/ARTEFACTO.rpm
# Só mostra o comando; não lê o artefacto nem valida o destino:
./sysworkspace prepare coucou --rpm /CAMINHO/ARTEFACTO.rpm --json
```

`--write` publica apenas um prefixo novo, após validar o hash do RPM, o payload
CPIO permitido e o hash do relay. O instalador usa rpm2cpio sobre os mesmos bytes
validados; não executa scriptlets RPM, hooks, launcher, IPC DMS ou serviços.
Requer rpm2cpio e publicação Linux renameat2 com RENAME_NOREPLACE; a ausência
destes mecanismos falha sem substituir uma versão existente. Não descarrega
dependências nem verifica a compatibilidade do runtime ou a assinatura do RPM.

O plano também verifica recibo, bytes e modos dos ficheiros quando a versão já
existe. Rejeita filhos inesperados antes de entrar em subpastas e conserva-os.
Só lê os ficheiros públicos de instalação previstos, sem examinar dados privados.

## Ativação controlada

Editar a receita e a fonte do launcher em conjunto, apontando para um prefixo
preparado. Rever exclusivamente os dois alvos de integração:

```sh
python3 scripts/manage.py plan --target .local/bin/coucou --target .local/libexec/coucou-dms-environment
# Aplicação separada, apenas no âmbito revisto e com a aplicação fechada normalmente:
python3 scripts/manage.py apply --target .local/bin/coucou --target .local/libexec/coucou-dms-environment
```

O gestor HOME guarda o backup e preserva os metadados suportados. O instalador do
prefixo não escreve estes alvos. Alterar o launcher não substitui um processo já
iniciado; iniciar/reiniciar a aplicação é uma operação separada. Não aplicar todo
o grupo de preferências para corrigir apenas a seleção de versão.

O helper consulta opcionalmente o provider DMS `pets-system backendEnvironment`,
com espera limitada, e só aceita um socket local pertencente ao UID esperado.
A aplicação deve autenticar o peer. O provider externo e a sessão gráfica
completa ainda não foram reconstruídos neste ensaio; os testes do helper usam
mocks. A ausência de DMS_SOCKET não impede o launcher de delegar na aplicação.

## Estado verificado e limites

Em 21-10-2026, o launcher instalado coincidiu com a fonte revista de
`0.5.1-mochi.25`. O RPM retido, o recibo e os bytes/modos dos 13 ficheiros do
prefixo coincidiram; uma leitura de /proc/PID/exe identificou um processo dessa
versão. São observações datadas, sem executar a aplicação, hooks ou IPC.
O plano HOME dos dois alvos não propôs alterações. Nenhum foi aplicado nesta etapa.

A receita tem `source.commit=null`: o registo da fonte exata está suspenso por
indicação do utilizador no projeto da aplicação. `prepared_from_commit` é apenas
uma base e não permite reconstruir sozinho mochi.25. O artefacto retido permite
reinstalar esses bytes; não há prova de rebuild exato nem de aceitação gráfica.
As preferências históricas ainda exigem conciliação seletiva com o trabalho da
outra sessão. Não modificar esse projeto/worktree nem adotar o seu estado privado.

## Recuperar e validar

Usar o backup apresentado por manage.py e o procedimento
[HOME em RECOVERY](../../docs/RECOVERY.md). O rollback do launcher recupera os
ficheiros da transação; não remove prefixos nem desfaz migrações de dados da
aplicação. Antes de voltar a uma versão antiga, validar compatibilidade dos dados
e fazer o backup privado através do projeto/procedimento próprio. O fallback RPM
e a versão anterior na receita são referências, sem downgrade automático.

Se a preparação falhar antes da publicação, o destino final fica ausente. Uma
falha posterior à publicação pode deixar o prefixo completo; repetir o plano
verifica-o. Uma interrupção abrupta pode deixar um diretório `.coucou-*` de
staging: inspecionar o caso antes de o remover. Não há prune nem remoção automática
de versões. O recibo comprova conteúdo e modos; não prova dependências ELF,
políticas SELinux, autenticação ou comportamento da aplicação.

Os testes usam payloads literais nunca executados, diretórios temporários e VM
descartável: plano, idempotência, publicação sem substituição, falhas, conflitos,
validação de payload e ativação/rollback HOME. Ver
[ensaio Fedora](../../automation/testing/VM.md). Os guias
[histórico geral](../../docs/COUCOU.md) e [voz](../../docs/COUCOU-VOICE-SESSION.md)
conservam os procedimentos anteriores, com os respetivos limites.
