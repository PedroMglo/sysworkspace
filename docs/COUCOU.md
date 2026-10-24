# Coucou nesta estação

O Coucou é uma aplicação global, registada no grupo opcional `apps-extra`.
A [integração atual](../domains/desktop/COUCOU.md) distingue o prefixo por utilizador
mochi.25, a ativação pelo gestor HOME e o RPM mochi.6 preservado como fallback.
A fonte exata de mochi.25 ainda está por registar no projeto da aplicação.
Este guia conserva preferências e procedimentos históricos; não aplicar em bloco
sem conciliação seletiva com a versão em uso. A instalação é MANUAL:
`manual_packages` no manifesto de pacotes preserva `coucou` e exclui-o do DNF.
O plano explica esse pré-requisito; apply recusa um pacote ausente, ou uma versão
diferente com `--locked`, antes de descarregar ou instalar qualquer coisa.
O código e o build pertencem ao projeto Coucou; sysworkspace guarda apenas a
receita de integração global, as preferências selecionadas e referências.

Origem: [release Linux 0.5.0](https://github.com/Louis-CFM/coucou/releases/tag/linux-v0.5.0),
commit `841a81ce1d75b65882b30139e6b716d0837dce30`. O RPM não tem assinatura
RPM; a verificação reproduzível usa HTTPS e o hash fixado na receita. Essa receita
conserva o oficial 0.5.0 como fallback manual, nunca como substituto automático do fork.

## Preferências e desktop

As fontes selecionam inglês, Codex como pill principal, Copilot, Antigravity e
Ollama, GitHub e Spotify como integrações; chat local em `http://127.0.0.1:11434`
com `gemma3:4b` e arranque automático. GitHub conserva a autenticação local
escolhida na app. Não descarregar modelos implicitamente nem selecionar
modelos de embeddings para conversar.

```sh
python3 scripts/manage.py plan --only .config/coucou/settings.json \
  --only .local/share/applications/fr.louisraille.coucou.desktop \
  --only .config/autostart/Coucou.desktop --only .config/hypr/conf/rules.lua
python3 scripts/manage.py apply --only .config/coucou/settings.json \
  --only .local/share/applications/fr.louisraille.coucou.desktop \
  --only .config/autostart/Coucou.desktop --only .config/hypr/conf/rules.lua
```

Fechar normalmente o Coucou antes de aplicar preferências, para a app não
reescrever o estado antigo em memória. Voltar a abrir após a aplicação.
O gestor guarda backup e permite rollback pelo caminho apresentado.

O alias desktop `fr.louisraille.coucou.desktop` corresponde ao app ID usado
pelo portal. `NoDisplay=true` evita duplicar o lançador fornecido pelo RPM.
O hub flutua com tamanho limitado; a ilha continua a usar layer-shell.
O arranque usa o mesmo `Coucou.desktop` que a app gere, sem criar um segundo
serviço. Alterar a opção na app e atualizar ambas as fontes quando necessário.

## Agentes e providers de chat

O login Google do Gemini CLI 0.64.0 foi recusado pelo serviço em 17/10, com
indicação de migrar para Antigravity. O utilizador removeu depois o pacote npm
legado; não permanece como requisito de instalação. Os seis hooks Gemini
preparados durante o ensaio ficam locais e não comprovam um cliente utilizável.
Para esta conta pessoal, usar **`agy`**, Antigravity CLI oficial. O utilizador
confirmou ter concluído o login Google. A rejeição anterior não era falta de
uma chave API no Coucou.

A referência histórica Antigravity CLI 1.4.1, Linux x64, tem URL e hashes fixados em
`domains/development/recipes/antigravity-cli.json`. O instalador oficial foi revisto, mas a instalação
seletiva extraiu apenas o membro regular `antigravity` do arquivo verificado por
SHA-512 e colocou-o em `~/.local/bin/agy`, modo 0755. Verificar também o SHA-256
do binário e `agy --version`. Não houve alteração de aliases/PATH nem instalação
do IDE. Para atualizar, rever a nova origem e hashes antes de atualizar o registo;
o cliente pode atualizar-se automaticamente, pelo que a versão deve ser novamente
observada depois do uso. Não desativar atualizações de segurança para manter um
hash antigo. Rollback: preservar uma cópia do binário anterior antes de atualizar.

Estado global atual, candidato 1.4.7 e limites de recuperação estão no
[domínio Antigravity](../domains/development/ANTIGRAVITY.md). A referência 1.4.1
acima não identifica o ELF atual; esta revisão não executa o cliente nem
reconcilia a integração Coucou/Mochi.

O início de sessão usa o browser e o Secret Service. Em Coucou → Agents,
instalar **Antigravity**; o destino `~/.gemini/config/hooks.json` é também o
destino global suportado pelo CLI. A versão Coucou 0.5.0 acompanha cinco eventos;
as permissões continuam decididas no Antigravity. Rever `/hooks` no `agy`.
Referências: [login oficial](https://www.antigravity.google/docs/install?tab=cli),
[migração](https://www.antigravity.google/docs/cli/gcli-migration),
[hooks](https://www.antigravity.google/docs/hooks/).

Os hooks acompanham agentes executados pelas respetivas CLIs. Não transformam
uma sessão ChatGPT/Codex ou Claude numa chave de API para o chat do Coucou.
O chat nativo aceita Anthropic, OpenAI, Google, OpenRouter, Ollama, LM Studio
ou um servidor compatível; as chaves são introduzidas na própria app e guardadas
no Secret Service do desktop. Não copiar credenciais entre aplicações.

Para preparar os agentes instalados:

1. Abrir Settings → Agents. Em Claude Code usar Install hooks; nas linhas
   Codex e Copilot usar Install. Rever o diff e usar Back up and write.
2. Preservar hooks alheios. A versão 0.5.0 substitui grupos reconhecidos como
   Coucou: se existir um grupo misto com comandos de terceiros, separá-lo antes
   da reinstalação. Não substituir ficheiros inteiros por um snapshot do Git.
3. No Codex CLI abrir `/hooks`, rever os comandos e autorizar explicitamente
   os hooks pretendidos. A confiança por hash pertence ao utilizador e não é
   restaurada por sysworkspace nem contornada por flags.
4. Autenticar cada CLI pelo seu fluxo normal quando necessário. Hooks instalados
   não comprovam autenticação nem disponibilidade de uma subscrição.

O instalador nativo usa preview, verificação de alterações concorrentes, backup
datado e escrita atómica. Os alvos são `~/.claude/settings.json`,
`~/.codex/hooks.json` e `~/.copilot/hooks/coucou.json`; o relay é copiado do RPM
para `~/.local/share/coucou/bin/coucou-hook` ao abrir a app. O procedimento acima
é a fonte de restauro: estes ficheiros podem conter configuração privada e
hooks alheios e não são capturados. Desinstalar pela mesma página remove os
hooks do Coucou; rever o backup nativo antes de restaurar configurações antigas.

Referências: [instaladores do Coucou](https://github.com/Louis-CFM/coucou/blob/linux-v0.5.0/windows/src-tauri/src/agents.rs),
[chat local](https://github.com/Louis-CFM/coucou/blob/linux-v0.5.0/windows/src-tauri/src/local_chat.rs),
[hooks do Codex](https://learn.chatgpt.com/docs/hooks).

## Privacidade e verificação

### Estado do Copilot no disco interno

O Copilot deve manter `~/.copilot` e `~/.copilot/session-state` como diretórios
locais. Em 17/10, ambos eram links para o SSD externo, deixando a CLI inutilizável
quando o dock não enumerava USB. A migração autorizada preserva a origem:

1. Confirmar o UUID do SSD, a montagem legível e a ausência de processos Copilot.
   Uma montagem antiga marcada `shutdown` não é uma origem válida para copiar.
2. Copiar com `rsync -aH` a configuração para uma pasta temporária privada no
   HOME, excluindo **apenas** o link `session-state` da raiz. Copiar separadamente
   o destino real desse histórico para `session-state` na pasta temporária.
   Preservar links relativos de artefactos; não seguir links indiscriminadamente.
3. Verificar ambas as cópias com `rsync -aHnc --itemize-changes`, sem diferenças,
   antes de trocar caminhos. Não imprimir ficheiros nem conteúdo das conversas.
4. Guardar o link antigo em `~/.local/state/sysworkspace/copilot-migration/`
   e renomear a pasta preparada para `~/.copilot`, no mesmo sistema de ficheiros.
   Se a troca falhar, repor imediatamente o link. Conservar os dados no SSD.
5. Validar a CLI, os hooks e que ambos os caminhos resolvem para o disco interno.
   Não apagar a cópia externa até o utilizador rever o resultado. Para rollback,
   fechar Copilot, preservar quaisquer sessões novas e repor o link guardado
   apenas depois de recuperar a montagem original.

É uma migração de estado privado: o Git regista o procedimento, nunca a cópia.
Não altera os ambientes de projetos nem transforma o histórico em configuração
restaurável pelo manifesto HOME.

Só as chaves JSON declaradas no manifesto HOME são capturadas. Ficam locais os
tokens, keyring, sessões, transcrições, histórico, estatísticas, gravações,
modelos de voz, emparelhamento com telefone, perfil WebKit e backups dos hooks.
O ditado está habilitado e só captura quando acionado. O telefone conserva
a escolha local, sem ativar emparelhamento. O histórico de ditado e o áudio
não entram no Git.

Validar o RPM com `rpm -V coucou`, a resolução do desktop ID, a ausência dos
erros de registo do portal e o chat Ollama com uma mensagem sintética curta.
Para os agentes, usar sessões sintéticas identificadas e terminá-las no fim;
medir entrega dos eventos, sem chamadas cloud ou aprovação automática de
PermissionRequest. Uma validação do relay não substitui um teste numa sessão
CLI autenticada com hooks autorizados.


## Instruções globais dos agentes

A mesma fonte revista `domains/automation/home/.codex/AGENTS.md` é aplicada também a
`~/.copilot/copilot-instructions.md` e `~/.gemini/GEMINI.md`. Estas duas entradas
não capturam de volta para a fonte partilhada. Ambas usam os caminhos nativos
dos respetivos clientes e a substituição `@HOME@` do gestor. Novas sessões
recebem a regra de versionar intervenções do anfitrião e de preservar os
ambientes e dados dos projetos. Sessões já abertas devem reler as instruções.

Copilot CLI já existia em `~/.local/bin/copilot`; versão observada 1.0.98,
sem reinstalação. Para restauro, rever a
[instalação oficial](https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli),
selecionar uma versão e verificar o executável. Não copiar o estado autenticado
para o Git. A migração interna de 22:48:26 preservou 34 ficheiros de configuração
e 16 952 ficheiros de histórico, cerca de 1 GB, com comparação por checksum
sem diferenças. A CLI abriu numa pasta temporária autorizada só para a sessão,
sem pedir login, e terminou por `/exit`. Não foi enviada uma inferência cloud.

## Modelo local e recursos

Foram comparados dois modelos já instalados pelo endpoint OpenAI compatível do
Ollama, com os mesmos três pedidos de produtividade em português, streaming,
temperatura 0 e limite de 192 tokens. Uma execução inicial aqueceu cada modelo.
`gemma3:4b` produziu respostas visíveis nos três pedidos: primeiro token quente
em 140–179 ms e resposta completa em 450–997 ms. Residência 3,93 GiB, integral
na RTX. `qwen3.5:4b-q4_K_M` consumiu 5,45 GiB e esgotou os 192 tokens em
raciocínio sem resposta visível. Isto justifica Gemma neste ensaio curto; não
significa que Qwen nunca responda, sobretudo com o limite maior da app.

A residência medida de Gemma foi 27,9% inferior. Não foram descarregados modelos
nem alterada a retenção de dois minutos do motor. As amostras sanitizadas estão
em `docs/reviews/2026-10-17-metrics.json`, sem conversas pessoais.

O Coucou com Parakeet carregado somou cerca de 2,4 GiB de RSS nos seus processos.
Com o hub fechado, uma amostra de 20 s mediu 27,9% de **um núcleo**, não da CPU
total. O hub aberto chegou a 107,5% de um núcleo durante interação. São cenários
de diagnóstico diferentes, não uma redução antes/depois atribuível a uma
correção. A soma de RSS pode contar memória partilhada mais de uma vez. O
arranque `--autostart` mantém o hub fechado e a ilha disponível.

## Atalhos Wayland e voz

O portal regista ações, mas o Hyprland precisa de bindings que as despachem.
`domains/desktop/home/.config/hypr/conf/binds.lua` declara nove atalhos `Ctrl+Alt`: `V` ditado
enquanto premido, `Space` chat, `A` alerta, `T` terminal, setas esquerda/direita
para mudar de pill, `S` som, `D` Mochi no desktop e `G` acessórios. O dispatcher
`global` entrega premir **e largar**; ambos foram observados no D-Bus. O rótulo
Right Ctrl do seletor nativo corresponde ao backend X11, não ao binding Wayland.

O ditado usa Parakeet 0.6B v3 INT8 local, já instalado, com execução CPU. O
modelo de chat usa a GPU; são tarefas distintas. Limpeza por Claude e resumo
estão desligados, pois exigem uma chave API independente. «OK Coucou» também
exige Claude nesta versão e não usa a subscrição Codex, Copilot ou Google.
A escolha local desse interruptor não é sobrescrita pelo manifesto.

Esta sessão Hyprland não oferece `org.freedesktop.portal.RemoteDesktop`. A
colagem automática nativa falha e o Coucou recorre à área de transferência:
aguardar a indicação de texto copiado e usar `Ctrl+V`. A integração não concede
permissões globais de teclado para contornar o portal. A transcrição sintética
confirmou seis palavras em 260 ms de processamento, mas o utilizador reproduziu
falhas com o microfone Sony: o resultado sintético não valida por si só esse
fluxo físico.

O seletor está em **System default**, para acompanhar o microfone escolhido no
painel de áudio; não fixa um dispositivo que pode desaparecer. Nos Sony
WF-1000XM6, a captura nativa devolveu zero bytes durante falhas de transporte
Bluetooth; uma reconexão apenas desse dispositivo recuperou amostras mSBC.
O Coucou voltou a falhar depois, pelo que a recuperação Bluetooth não basta
para declarar resolvido o bloqueio ao iniciar ditado. Ver investigação abaixo.

## Coexistência com a barra e Spotify

O Coucou 0.5.0 ancora a ilha no topo, sobre outras barras, sem opção de margem.
A experiência de reservar o centro da barra DMS foi revertida a pedido do
utilizador: voltou o layout anterior, com música, relógio e meteorologia no
centro e o modo ilha original. Mantêm-se inglês e horas de 24 h. O fork do
Coucou passa a ser o responsável pela coexistência com as barras. O dock oculto
mantém-se em baixo; o indicador Flow usa o bordo direito. O hub tem tamanho
máximo 1100×760, limitado pelo monitor.

Spotify Linux usa MPRIS da aplicação desktop, sem chave API no Coucou. O
Flatpak `com.spotify.Client` já está declarado e instalado (1.2.95 observado).
Ativar a pill Spotify e abrir essa aplicação. O leitor web do Brave publica
outro nome D-Bus e não substitui o cliente Spotify para esta integração.
A presença de `org.mpris.MediaPlayer2.spotify` confirma a comunicação disponível,
mas não basta para declarar testados os botões da ilha.

## Fork em desenvolvimento

Fork autorizado: <https://github.com/PedroMglo/coucou>, checkout local
`~/Projects/coucou`, branch `fix/linux-desktop-voice`, baseado em
`linux-v0.5.0` (`841a81ce1d75b65882b30139e6b716d0837dce30`). Código,
dependências, lockfile e contentor de compilação pertencem a esse projeto;
o sysworkspace guarda apenas a integração no anfitrião. Sem merge.

A versão original excedeu o timeout de captura de 5 s com PipeWire-Pulse.
Um ensaio temporário via ALSA/PipeWire produziu dez palavras de áudio sintético
em 11 s de captura; a ilha ainda bloqueou, pelo que esse ensaio não é uma
correção suficiente. Não foi deixado um `PULSE_SERVER` fictício na sessão.
O fork usa o backend PipeWire nativo, recuperação de erros de desenho e pets
por integração. O utilizador confirmou dois ditados seguidos e vídeo com som
tanto nos Sony como nos MOMENTUM 4. O pacote foi instalado em 18/10;
[COUCOU-COMPANIONS](COUCOU-COMPANIONS.md) regista os ensaios posteriores.
