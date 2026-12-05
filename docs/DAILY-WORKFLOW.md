# Uso quotidiano do sysworkspace

A continuação [Security Center](../domains/security/CENTER.md) acrescenta a
página Segurança e `security audit/keys/helpers/plan/registry/rotations`. Consultas
não escrevem; edições de metadados privados exigem rever a proposta e confirmar
o token exato. Não gera/revoga chaves nem abre cofres. Executar pela worktree enquanto
não for publicada/adotada; o launcher global conserva o checkout registado.
Em Segurança → Identidades, pesquisar, registar/editar, planear e recuperar
metadados já têm revisão de diferenças, confirmação e resultado verificável.

> A instrução posterior de 24-10 tornou esta experiência a missão principal:
> [UX-DELIVERY](UX-DELIVERY.md). A antiga ordem P3 é histórica. **Os comandos
> identificados como propostas continuam a ser metas até implementação/teste**;
> a CLI técnica mantém os seus contratos durante a evolução.

## Objetivo de experiência

O utilizador deve **continuar a usar o Fedora normalmente**, sem necessidade de pensar em Git ou manifestos para tarefas pessoais. O sysworkspace é uma camada de conhecimento e controlo **a pedido**, não um impedimento à utilização do PC.

Cinco princípios de aceitação:

1. **Liberdade por omissão:** criar/mover/remover pastas pessoais, documentos, fotografias e projetos, utilizar aplicações, testar preferências ou mudar temporariamente de rede/VPN não exige Git, checkpoint ou comando sysworkspace. Nenhuma descoberta desencadeia escrita, limpeza ou sincronização automática.
2. **Um ponto de entrada simples:** localizar, entender, alterar, validar e recuperar componentes geridos sem memorizar os caminhos internos do Linux. Usar a CLI já existente, acrescentando atalhos apenas onde houver benefício concreto.
3. **Propriedade explícita:** cada recurso tem um único writer/gestor; o Git é a fonte desejada **apenas** dos recursos declarados. O estado dinâmico/privado da aplicação, dados, repositórios de projetos e workloads ficam com o respetivo proprietário.
4. **Experiência segura:** consulta e pré-visualização primeiro; escrita sempre seletiva, com validação, backup/recovery no âmbito suportado e consentimento para ações críticas. Um relatório incompleto deve aparecer como **unknown**, nunca como “tudo bem”.
5. **Esforço mínimo:** para tarefas comuns, poucos comandos, mensagens em português legíveis, seleção por componente e explicações contextuais. Não introduzir daemons, commits automáticos, dashboards pesados ou notificações permanentes por omissão.

## Três formas de usar a máquina

| Situação | Experiência | Git e reversão |
| --- | --- | --- |
| **Livre: utilização diária** | Dolphin, terminal, definições das apps, instalações experimentais e pastas pessoais continuam normais. | Alterações pessoais não entram no Git. Alterações manuais numa configuração gerida podem produzir drift, mas nunca são revertidas automaticamente. |
| **Gerida: configuração persistente importante** | Encontrar componente, escolher fonte/gestor, rever alterações, plan, apply seletivo, verificar resultado. | Versionar a decisão persistente com commit revisto; a recuperação segue o gestor específico. |
| **Assistida: pedido ao Codex** | O agente consulta o catálogo e o Fedora observado, identifica owner/impacto, altera a fonte de verdade e valida antes de aplicar mudanças autorizadas. | O agente deve cumprir [AGENTS.md](../AGENTS.md): atualizar sysworkspace para mudanças persistentes do anfitrião, preservar worktrees, regras de assinatura, hooks, CI e fronteiras de projetos. |

A regra permanente de versionamento dirigida aos **agentes** não proíbe o utilizador de fazer experiências manuais nem impõe commits a pastas pessoais.

## Percursos com comandos existentes

Os exemplos com `./sysworkspace` são executados na raiz do checkout. A instalação opcional da CLI no PATH está descrita em [OPERATIONS](OPERATIONS.md#registar-a-cli-na-conta).

### Abrir a interface desta continuação

A dependência opcional Textual tem versão e hashes em `requirements/ui.txt`.
Não precisa de instalação Python global. O setup também verifica/prepara os
scanners nativos já fixados pelo projeto, necessários aos planos de captura.
Na raiz **desta versão**:

```sh
./sysworkspace ui --setup
./sysworkspace
```

Nesta estação, o launcher global já usa a nova versão no checkout canónico.
Abrir de qualquer diretório:

```sh
sysworkspace
```

O [registo de adoção](reviews/2026-10-25-ux-adoption.md) identifica a revisão,
testes e recuperação. Só para selecionar explicitamente a worktree de desenvolvimento:

```sh
SYSWORKSPACE_REPO="$HOME/sysworkspace/local/worktrees/daily-management-ux" sysworkspace ui
```

O resumo identifica o checkout efetivo e o que continua registado globalmente.
UI e setup devem correr como utilizador normal; execução com sudo/root é recusada.
Usar Tab, setas e Enter; Esc volta, F1 ajuda e Ctrl+Q sai. “Copiar” depende do
suporte do terminal. `--no-color` ou `NO_COLOR=1` permitem apresentação sem cor.
Sem TTY, `sysworkspace` mostra um resumo e termina; `ui` explica a necessidade de
terminal em vez de bloquear. Abrir e pesquisar não instala nada, pede sudo ou
altera configurações/índice Git.

Pesquisar “VPN” → escolher Tailscale → expandir “Relações” → abrir a integração
Proton + Tailscale → expandir fontes. A direção, confiança e evidência das relações
ficam disponíveis. Estado de execução não consultado aparece como **não verificado**.
“Alterações” compara só HOME declarado e distingue diferenças por decidir,
indisponibilidade e exclusões. Escolher uma diferença permite manter localmente,
adotar os campos suportados na fonte, repor um commit identificado ou aplicar
explicitamente a proposta do checkout. Antes de escrever, rever o plano e
confirmar o alvo exato. Os campos privados ficam fora do patch. Não representa
uma auditoria global.

“Fontes e ações” num componente permite escolher uma fonte HOME e abri-la no
editor (`VISUAL`, depois `EDITOR`, ou `vi`). O editor não aplica a configuração.
Rever e confirmar um novo plano depois da edição. Formatos sem validação
semântica têm esse limite explícito; não se executa Lua/QML/shell para os validar.

“Recuperar” lista data disponível no journal, resultado, alvos e backup. Escolher
uma operação → desfazer a transação ou recuperar a interrupção → rever cobertura
e preflight de conflitos → confirmar. Não escolhe a última por omissão, não usa
`--force` e não promete reverter pacotes/discos. Journals legados sem prova de
propriedade exigem o procedimento técnico. Planos e políticas são relidos sob o
lock antes da escrita; uma transação iniciada não é cancelada como uma leitura.

Depois de adotar/editar, “Rever registo Git” apresenta a referência aprovada,
a proposta completa da fonte e a proposta staged, quando existe. Algumas fontes
precisam também de atualizar o registo de validação da reconstrução: esse segundo
patch aparece explicitamente e mantém os contratos históricos. Escrever uma
descrição, rever os patches e escolher **Guardar e assinar**. O programa prepara
apenas o registo revisto e chama os hooks e a assinatura nativos; outras alterações
do índice/worktree ficam preservadas. Não faz push. Se houver uma proposta staged
diferente na mesma fonte, é necessária confirmação específica após rever ambas.

A assinatura usa o diálogo nativo, sem campos para passwords/PIN na interface.
Uma falha não reverte uma configuração já aplicada: aparece **máquina alterada;
registo Git pendente**, com o backup da intervenção e acesso às operações.
Uma mudança de HEAD/conteúdo/seleção durante a revisão recusa a gravação ou pede
revisão, sem reescrever automaticamente o histórico.

A instalação precisa de conter os controlos de conteúdo já versionados. Se
faltarem ou diferirem de HEAD, o botão explica esse pré-requisito e fica
indisponível. O setup prepara
os ambientes UI/segurança e scanners no projeto; os hooks existentes permanecem.
Ver [contrato e testes](adr/0031-focused-native-versioning.md).

A nova escrita guiada está suspensa para Coucou/Mochi e inputs DMS/atalhos
partilhados. A política revista vive em `guided_write_holds` no catálogo; não
oculta diferenças nem muda gestores. Links, seeds, registo da CLI, geradores e
recursos privilegiados têm procedimentos próprios. Os ensaios de assinatura usam
repositórios/chaves descartáveis, separados da YubiKey e dos ficheiros da conta.
Os commits reais da entrega usam os hooks e a assinatura YubiKey existentes.

Equivalentes sem a dependência de interface, com contrato JSON novo `schema=1`:

```sh
./sysworkspace summary --json
./sysworkspace search VPN
./sysworkspace component tailscale
./sysworkspace changes --component hyprland --json
./sysworkspace analyze --domain networking --json
```

“Analisar máquina” → escolher verificação rápida ou domínio → abrir um grupo
de achados → escolher o recurso → consultar consequência, evidência e proposta.
As categorias separam problemas confirmados, diferenças por decidir, possíveis
melhorias, leituras indisponíveis, exclusões e ações não suportadas. Abrir um
domínio faz leituras selecionadas; abrir o seletor, filtrar ou regressar não
inicia inventário. F1/voltar continuam disponíveis e Ctrl+G cancela a recolha.
Uma sonda já iniciada pode terminar em segundo plano; não se aplica nada.

Num achado HOME, “Comparar e preparar uma decisão” conduz aos planos existentes
de preservar/adotar/repor. Uma aplicação ausente conduz à seleção exata de origem
e versão; uma operação interrompida conduz ao seu próprio registo. Configurações
privilegiadas sem escrita seletiva apresentam fonte/gestor/procedimento, sem aplicar
um grupo escondido. Cada escrita revalida as suas precondições atuais.

“Cobertura e leituras” explica o âmbito e os campos não verificados. Firewalld
e SSH efetivo têm consultas adiadas para evitar autenticação inesperada ou acesso
a material privado; ficheiros declarados continuam comparados se forem legíveis.
Dados em memória mostram data/cache e ficam desatualizados após uma alteração
suportada ou 60 segundos. “Ler novamente” é explícito. Zero problemas encontrados
não significa que toda a máquina foi verificada.
No resumo, a última comparação HOME e a análise por domínio mantêm âmbitos/datas
separados. A atualização explícita relê também as declarações alteradas fora da
interface. O perfil portable identifica a fonte do override realmente usado,
sem tratar uma proposta no perfil original como proposta nesse override.

`analyze` não requer Textual. A saída humana explica decisões e próximos passos;
`--json` inclui evidência estruturada. Código 1 significa problemas confirmados;
2 significa leitura parcial/indisponível sem problema confirmado; 0 significa
recolha terminada no âmbito selecionado, podendo haver diferenças por decidir.
O contrato está na [ADR 0036](adr/0036-guided-domain-analysis.md).

Se a preparação privada de uma instalação tiver desaparecido, o histórico
conserva o resultado mas não recupera a intenção original. No registo aplicado,
“Iniciar nova decisão de adoção” abre o formulário vazio de finalidade e sem
requisito permanente pré-selecionado. Escolher de novo intenção/grupo/finalidade/
versão, consultar o RPM atual e rever o patch. O journal fica ligado à decisão;
nada será reinstalado. Registos incertos precisam de revisão antes deste percurso.
Na CLI, `application PACOTE --intent permanent --related-operation JOURNAL
--purpose "Finalidade revista"` avalia a nova decisão; a adoção exige o token e
`--adopt`. `--after-installation` conserva a semântica estrita de retomar a intenção
original e é incompatível com `--related-operation`. Ver [ADR 0037](adr/0037-fresh-intent-after-installation.md).

A disponibilização final no checkout canónico tem
[plano próprio de adoção](UX-ADOPTION.md), executado e validado nesta estação.
O override acima permite selecionar a worktree sem mudar o registo.

### A. Quero compreender algo, sem alterar nada

```sh
./sysworkspace list components
./sysworkspace inspect tailscale
./sysworkspace paths --domain networking
./sysworkspace dependencies routing --reverse
./sysworkspace doctor
./sysworkspace recovery-readiness
```

`recovery-readiness` responde «o que perderia se o disco falhasse hoje?»
([Recuperação](RECOVERY.md#se-o-disco-falhasse-hoje)). `inspect` e `paths` distinguem fonte Git, destino Linux, owner, relações e âmbito observado. `dependencies` informa relações conhecidas, não um mapa completo de impactos. Usar `--live` apenas quando for necessária uma observação adicional suportada.

Todos os comandos de consulta (`health`, `doctor`, `inspect`, `paths`, `dependencies`, `drift`, `coverage`) mostram por omissão um resumo legível com a ação seguinte; `--json` devolve os dados completos para scripts. `sysworkspace --help` lista todos os comandos com uma linha de descrição e o percurso diário.

### B. Alterei manualmente uma preferência e quero decidir

```sh
./sysworkspace drift
./sysworkspace inspect hyprland
```

Se a preferência pertence a uma app com output gerado, a fonte deve ser um input/fragmento/semente autorizado, não a cópia indiscriminada do output. Se a alteração for desejável, utilizar a captura **seletiva, suportada e revista** pelo gestor; verificar o diff e os segredos antes do commit. Se for indesejada, preparar a reaplicação do alvo gerido. Drift não deteta todas as alterações, nem considera preferências pessoais fora dos manifestos como erro.

### C. Quero aplicar a **fonte do checkout** de um ficheiro gerido

```sh
./sysworkspace plan --layer home --home-target .config/kitty/kitty.conf
# Depois de rever o plano e confirmar que aceito substituir a alteração local:
./sysworkspace apply --layer home --home-target .config/kitty/kitty.conf
```

Aplicar a fonte do checkout **não é** fazer rollback de uma transação nem repor um commit aprovado quando a fonte tem alterações locais. Os gestores distinguem `history`, `rollback` e `recover`, com limites em [RECOVERY](RECOVERY.md). Guardar o caminho do backup apresentado; não usar `--force` por rotina. É **incorreto** prometer “voltar toda a máquina ao estado original”: pacotes, boot, dados, credenciais e workloads podem exigir procedimentos próprios.

### D. Instalei uma aplicação manualmente

```sh
./sysworkspace discover
./sysworkspace coverage --pending --json
```

A instalação continua a funcionar fora do catálogo. A descoberta não adota automaticamente a aplicação, não remove pacotes nem instala dependências. Se se decidir torná-la requisito global, usar os manifestos e o gestor responsável. Código e dependências locais de projetos ficam fora.

Na continuação UX, “Aplicações globais” permite adotar **um RPM já instalado**.
Escolher experiência, requisito permanente ou dependência de projeto; só a segunda
opção prepara uma declaração. Indicar o nome RPM exato, grupo existente e
finalidade; escolher acompanhar os repositórios ou exigir a versão observada.
Avaliar → rever patch/origem/limites → adotar → rever registo Git. A adoção
não altera o índice, não aplica o grupo nem instala/atualiza o RPM. O manifesto
tem de estar conciliado; alterações alheias no mesmo ficheiro impedem o commit
guiado. A instalação nova tem o percurso separado descrito a seguir.
Depois de adotar, voltar ao início atualiza o catálogo/pesquisa uma vez em segundo
plano. A finalidade escolhida passa a ser pesquisável na mesma sessão. “Recarregar
resumo” ou “Atualizar catálogo” também relê propostas editadas fora da interface;
escrever na pesquisa usa só a projeção em memória, sem recolhas por tecla.

Consulta equivalente, demonstrada sem escrita no Fedora real:

```sh
./sysworkspace application btop --intent permanent --group desktop-base \
  --version-policy exact --purpose 'Consulta de recursos da estação'
```

`--adopt --expected TOKEN` publica apenas o patch revisto no checkout.
`--version-review` avalia o delta desta aplicação; `--commit --expected TOKEN
--message TEXTO` usa hooks/assinatura nativos, sem push. Usar o token da operação
correspondente e o âmbito autorizado para a intervenção. Não confundir
adoção de um requisito com instalação ou rollback de pacotes.

### Preparar uma instalação nova

Na interface, “Aplicações globais” → “Preparar instalação”. Escolher a intenção,
listar origens configuradas e selecionar uma versão explicitamente. Por omissão,
a consulta usa só cache privada, sem rede. Autorizar descargas permite preparar
metadados/RPM nessa área; continua sem instalar pacotes ou alterar requisitos.
O plano mostra as dependências reais resolvidas pelo DNF. “Rever condições de
execução” verifica fontes/índice, plataforma, base RPM e atualização offline.
Só depois é possível confirmar a instalação com autenticação nativa.

CLI equivalente disponível:

```sh
./sysworkspace application-repositories --intent experimental
./sysworkspace application-candidates htop --repository fedora --intent experimental
```

Se for preciso consultar metadados pela rede, acrescentar `--download-metadata`
à consulta, explicitamente. Depois de escolher a NEVRA apresentada:

```sh
./sysworkspace application-plan htop --repository fedora --candidate NEVRA_ESCOLHIDA \
  --intent experimental --download
```

O último comando prepara/valida os RPM e dependências na área privada; **não é
uma instalação**. Sem `--download`, só usa cache e rede isolada. Se não houver
metadados, apresenta indisponibilidade, sem inferir ausência da aplicação.
Não apagar caches ou planos de outras ferramentas. Os artefactos desta preparação
ficam no âmbito [documentado na ADR 0033](adr/0033-native-dnf-preparation.md).

Para uma preparação concreta, a revisão e a execução são passos diferentes:

```sh
./sysworkspace installation-review DIRETORIO_DO_PLANO
./sysworkspace installation-apply DIRETORIO_DO_PLANO --expected TOKEN_DA_REVISAO
```

A revisão não pede sudo. O segundo comando instala apenas a transação revista,
com nova validação depois da autenticação. `--ack-critical` só deve ser usado
após rever os pacotes/ações apresentados e preparar backup/teste/recuperação do
domínio. É uma confirmação do operador, não um backup criado pelo comando.
Uma atualização offline pendente bloqueia a instalação e é preservada.

Se for requisito permanente, “Adotar o requisito instalado” conserva os campos
escolhidos e encaminha para patch/assinatura. `application --after-installation
JOURNAL_EXATO` fornece o mesmo contexto à CLI. Falha de assinatura depois da
instalação significa máquina alterada/Git pendente; não há rollback automático.
Recuperação de RPM usa o seu registo e o histórico DNF, não `rollback` HOME.
[Contrato e limitações](adr/0034-native-package-execution.md).

Em “Recuperar” → “Consultar operações RPM”, escolher pela data, pacote e resultado.
Cada registo mostra versão/origem, efeitos e limites de recuperação. Um resultado
`running`/`needs-review` continua incerto; o registo não prova o estado atual nem
constitui backup. A continuação para adoção exige a intenção privada original e o
checkout correspondente. Se faltarem, a interface explica a indisponibilidade.
“Rever e encerrar registo” permite aceitar explicitamente o estado atual depois
de rever os efeitos. O plano mostra inventário, limites, privilégios e efeitos;
exige confirmação manual e ACK específico de efeitos críticos. Depois da
autenticação nativa, o gestor verifica a exclusão DNF/RPM e o token atual.
Não apagar marcadores nem confundir esta decisão com rollback ou teste da aplicação.

Consultas equivalentes, sem UI, sudo, inventário RPM ou leitura de logs:

```sh
./sysworkspace package-history --json
./sysworkspace package-operation CAMINHO_EXATO_DO_JOURNAL
./sysworkspace package-review CAMINHO_EXATO_DO_JOURNAL --json
```

Estas consultas independem de carregar o catálogo; os metadados podem ajudar a
diagnosticar uma proposta de manifesto inválida. A lista é limitada a registos
públicos deste utilizador e indica resultados parciais/indisponíveis. Não substitui
todo o histórico DNF e não escolhe automaticamente a última operação para escrita.

Depois de rever o plano, `package-review JOURNAL --execute --expected TOKEN
--ack-review` regista apenas a decisão. Usar também `--ack-critical` quando os
efeitos listados o exigirem. Uma finalização parcial aparece como revisão
incompleta e pode ser relida/confirmada. As provas e outros marcadores são
preservados. Registos legados, locks indisponíveis ou motor atualizado exigem
procedimento manual; não forçar acesso. [Contrato](adr/0035-native-operation-review.md).

A execução foi ensaiada em raízes temporárias. Nesta sessão, pacotes da máquina
ativa não foram alterados e o launcher global continua no checkout canónico.

### E. Preciso de modificar configurações críticas

```sh
./sysworkspace inspect routing
./sysworkspace dependencies routing --live
./sysworkspace plan --layer system --system-group network
```

Este exemplo **só consulta/prepara**. Regras Proton VPN + Tailscale, firewalld, routing, DNS, PAM, sudo/YubiKey, boot e drivers requerem validação e recuperação adequadas antes de qualquer apply autorizado. Não usar `apply` de grupos inteiros apenas para experimentar. O ambiente Fedora isolado é preferível para cenários de falha.

## Percursos ainda a implementar na missão atual

Os nomes abaixo são propostas históricas, não aliases novos. `component`, “Fontes
e ações”, `review` e `recover-operation` já cobrem os percursos HOME descritos
acima. Os restantes exemplos continuam metas; não duplicar gestores.

| Intenção do utilizador | Comportamento-alvo (proposta) |
| --- | --- |
| “Não sei onde se altera isto.” | `sysworkspace explain COMPONENTE` apresenta propósito, owner, fonte/destino, dependências, estado observado/conhecido, passos de alteração e recuperação. Projeção de `inspect` e documentação, sem segunda fonte. |
| “Quero editar.” | `sysworkspace edit COMPONENTE` escolhe fonte autoritativa ou apresenta opções seguras; abre no editor sem aplicar alterações automaticamente. Se não for gerido, explica em vez de modificar o destino da aplicação. |
| “Que coisas podem ser afetadas?” | `sysworkspace impact COMPONENTE` resume relações verificadas, estado e lacunas, e avisa que não são garantias completas. |
| “O que mudei?” | `sysworkspace changes` já compara HOME declarado com o checkout; a integração completa de decisões, Git e snapshots continua em desenvolvimento. |
| “Quero experimentar e desfazer.” | `sysworkspace checkpoint create/diff/restore` opcional, limitado aos recursos cobertos, com manifesto de cobertura, preflight/plan e autorização. Não substituir backups/Btrfs, nem prometer rollback universal. |
| “Posso limpar coisas antigas?” | `sysworkspace cleanup scan/plan` propõe candidatos com evidência, dependências, risco e destino; nenhuma eliminação ou desativação automática. |
| “Quero adotar uma configuração.” | `sysworkspace adopt COMPONENTE` prepara patch do manifesto, confirma writer/privacidade e pede revisão, sem copiar estado privado. |
| “Quero uma interface simples.” | `sysworkspace` já abre a TUI em TTY e mostra resumo sem TTY. Os percursos HOME, aplicações e recuperação suportados estão descritos acima; as lacunas de cada gestor continuam explícitas. |

As interfaces futuras **não devem renomear ou quebrar** a CLI atual sem compatibilidade e testes. Não criar duas formas concorrentes de aplicar o mesmo recurso. A experiência simples deve funcionar sem ligação à Internet ou serviços adicionais para consultas locais suportadas.

## Critérios de aceitação do fluxo diário

- Criar `~/Documents/Notas-Pessoais` ou reorganizar ficheiros de um projeto **não altera** manifestos, não aciona Git nem provoca reconciliação/limpeza.
- Um utilizador consegue responder “o que é?”, “onde se altera?”, “quem gere?”, “o que vai mudar?” e “como recuperar?” a partir da CLI/documentação quando os dados são conhecidos, **sem procurar ficheiros manualmente**.
- Uma edição local não versionada num alvo gerido continua intacta após comandos de consulta (`inspect`, `paths`, `list`, `discover`, `drift`, `doctor`, `audit`); aplicar só acontece por seleção e confirmação explícitas.
- Alterações permanentes assistidas pelo Codex atualizam a fonte correta e o registo de Git; não criam configurações duplicadas em Ansible, scripts, manifestos ou ficheiros ativos.
- O fluxo distingue **restaurar estado desejado**, **reverter transação** e **recuperar interrupção**; nunca apresenta um resultado parcial como restauro total do Fedora.
- Utilizadores e agentes conseguem identificar estados **unknown/excluded/external** e compreender quando é necessária revisão manual.
- Captura e logs não publicam segredos, dados de projetos, cofres, perfis autenticados nem caminhos privados não autorizados.
- Testes de UX usam fixtures/HOME temporário e o ambiente Fedora isolado. Não alterar rede/contas/boot/perfis gráficos ativos para demonstrar uma proposta.

## Ordem de implementação

1. Interface funcional e navegável: implementada, com consultas e comparação HOME.
2. Percursos completos: escrita/recuperação HOME implementadas no âmbito descrito;
   versionamento focado e adoção de RPM instalado implementados/testados em
   fixtures nativas. Instalação seletiva e continuação para adoção/Git também
   implementadas, com navegação RPM e atualização da pesquisa após adoção;
   encerramento explícito de revisões RPM também implementado. A adoção global
   do código foi executada e validada; mantêm-se os limites de recuperação documentados.
3. Análise guiada por domínio e triagem implementadas e validadas, com revisão
   de cobertura/deltas, regressão e demonstração de leitura na máquina real.

A [revisão P2](FINAL-CONFIGURATION-REVIEW.md) é baseline e fonte de deltas, não
motivo para voltar a adiar a interface. Ver [UX-DELIVERY](UX-DELIVERY.md).
