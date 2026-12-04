# Super e conversas com os pets

Em 18/10/2026 o utilizador autorizou integrar e instalar a conversa contínua
no fork terminado. A atualização preparada é `coucou-0.5.1-mochi.3-1.x86_64`, com arranque
confirmado em `/usr/bin/coucou --autostart`. A branch `fix/linux-desktop-voice`
de `~/Projects/coucou` inclui o merge assinado `6275e26`, que conserva o fork
companions `eeb7844` e integra as contas `a6479f0` e a voz `35dbe2e`.

`packages/coucou-fork.json` fixa a revisão completa, receita e SHA-256 do RPM.
O relay conserva o hash oficial já confiado
`92bf5488ce4ff290d4573ceca24ad3d3e63520d1c16cd30b22073bffe14b8b67`,
verificado tanto no pacote como na cópia usada pelos hooks. Não instalar uma
compilação local do relay sobre esta versão só para executar testes.

## Configuração aplicada

Foram aplicados seletivamente quatro alvos pelo gestor HOME:

- `.config/hypr/conf/binds.lua`: acrescenta apenas o require do módulo de voz
  à versão ativa, conservando os atalhos Ctrl+Alt e todas as outras alterações.
- `.config/hypr/conf/coucou-voice.lua`: observa Super esquerda/direita e cancela
  o gesto se houver outra tecla, modificador, botão ou roda do rato.
- `.config/coucou/settings.json`: conserva os pets e o provider de chat; define
  60 segundos de inatividade, variantes de nomes vazias e o ambiente privado
  `~/Projects/coucou/.build/edge-voice-env/bin/python` para a Raquel.
  `voiceModels.codex: gpt-6-luna` fixa o modelo de conversa por voz sem mudar
  a escolha do modelo no chat escrito.
- `.local/share/coucou/Flow/prefs.json`: seleciona `voiceOutput: edge`, conservando
  o ditado ativado, limpeza desligada e hotword contínuo desligado.

A transação de backup é `repo-20261018-024442-1xv3uli8`, em
`~/.local/state/hyprland-setup/backups/`. Só Coucou foi reiniciado. Hyprland foi
recarregado sem erros; os dois binds de libertação Super estão presentes.
A configuração não ativa um bind normal no ecrã bloqueado. Super+Space e as
restantes combinações continuam a executar as suas ações anteriores.

## Uso e privacidade

Super sozinha executa `coucou --voice-session` na instância única do fork.
Dizer «Codex», «Gravity», «Gemini», «Claude» ou «Ollama» seleciona o pet; é
possível dizer também o pedido na mesma frase. Cada pet conserva o seu contexto
até terminar a sessão. Codex e Gravity usam as contas CLI e as ferramentas
nativas; Gemini/Claude usam a família correspondente no Gravity. Ollama conserva
o backend local existente. As permissões continuam a exigir decisão explícita.
O feedback identifica o pet correto, sem redirecionar respostas CLI para Ollama.

Super novamente, «parar conversa» e «desligar microfone» terminam a sessão.
Silêncio termina após 60 segundos, configuráveis entre 15 e 600. O tempo a
executar ferramentas ou a responder não conta como inatividade. «Ditado» entrega
o microfone ao Flow ativado. O microfone fecha antes da transcrição, execução
e reprodução e reabre para continuar. O hotword fica suspenso após a sessão
explícita, para não reabrir a captação automaticamente.

Nomes aprendidos guardam apenas a transcrição local em `voicePetAliases`, sem
áudio nem perfis biométricos. Não é um treino dos pesos do reconhecimento.
Parakeet transcreve no computador. Os pedidos e os resultados necessários das
ferramentas seguem pela conta CLI escolhida, dentro dos seus limites.

O utilizador rejeitou Piper Miro/Dii pela falta de naturalidade e escolheu
Raquel pt-PT depois de comparar também Qwen e Duarte. Raquel usa `edge-tts`
num ambiente privado do projeto, com dependências fixadas por versão/hash.
É um cliente não oficial do Read Aloud: o texto da resposta é enviado à
Microsoft e requer internet. Não foi configurada chave API ou faturação por
pedido. Se falhar, a resposta fica em texto. Não há fallback para API paga ou
para uma voz rejeitada. O ambiente, os modelos e as amostras pertencem ao
projeto e não entram como pacotes globais nem dados versionados da estação.

A voz experimental nativa do Codex falhou com 404/403 na versão/conta testadas.
Não é usada como alternativa funcional. A voz desktop OpenAI usa o orçamento
Codex partilhado com tarefas; não equivale à franquia de voz do ChatGPT Chat.
Não foi encontrada uma interface oficial reutilizável Gemini Live com a conta
Gravity. A documentação técnica e de avaliação está em
`docs/LINUX-VOICE-ACCOUNTS.md` do projeto Coucou.

## Validação e recuperação

Passaram 448 testes JavaScript, TypeScript/Vite, 508 testes Rust da app e 34 do
relay. A ponte Rust → Python → MP3 da Raquel também foi executada com texto
sintético. O sysworkspace passou 423 testes e a validação estrutural. Foram
confirmados o RPM instalado, arranque nativo, preferências aplicadas, hash do
relay e binds ativos sem erros. No repouso observado não existia um stream de
microfone Coucou. O utilizador confirmou que Super, a transcrição e a resposta escrita Codex
funcionaram na versão mochi.2; a resposta falhou na reprodução de voz.
A versão mochi.3 encaminha áudio para a superfície visível dos pets e usa
URLs blob permitidos pela política de conteúdo, em vez de media data bloqueado.
O diagnóstico --voice-preview testa esse percurso sem microfone nem modelo.
A avaliação completa com a voz real do utilizador é separada.

DNF avisou que a transação offline em cache foi invalidada pela alteração da
base RPM. Os metadados antigos eram de 04/10, com `download-complete`, e não
existia `/system-update`; não foi agendado um reboot nem aplicado esse lote.
Uma futura atualização offline deve ser preparada novamente pelo gestor de
atualizações. O seu conteúdo não foi substituído por uma atualização nova.

Para reproduzir: construir a receita do projeto, verificar o hash do RPM,
instalar o pacote local, executar `linux/prepare-edge-voice.py` no projeto e
aplicar apenas os quatro alvos pelo gestor HOME. O rollback das preferências
usa a transação indicada; o RPM anterior `0.5.1-mochi.1` foi conservado no projeto
para downgrade se necessário. Não restaurar ficheiros de outras sessões.

Referências: [eventos Lua Hyprland 0.56.2](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/config/lua/LuaEventHandler.cpp),
[edge-tts](https://github.com/rany2/edge-tts),
[falha do áudio Codex](https://github.com/openai/codex/issues/35094).
