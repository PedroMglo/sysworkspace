# Super e conversas com os pets

Integração preparada no worktree isolado `~/sysworkspace-coucou-voice`, branch
`sistema/coucou-super-voz`. Não foi aplicada à sessão: o Coucou instalado ainda
está a ser alterado por outra sessão. Não substituir esse checkout nem instalar
uma build sobre o trabalho em curso.

A implementação correspondente está em `~/Projects/coucou-codex`, branch
`feat/mochi-cli-accounts`. Depois de integrar e instalar a build com
`--voice-session`, aplicar apenas `conf/coucou-voice.lua` e acrescentar
`require("conf.coucou-voice")` ao `conf/binds.lua` ativo, preservando todas as
outras alterações, incluindo os atalhos Ctrl+Alt do outro trabalho. Não restaurar
o binds.lua inteiro deste worktree sobre uma versão ativa com mudanças novas.

Super esquerda ou direita, premida e largada sozinha, executa
`coucou --voice-session` na instância única do fork. A segunda utilização termina
a sessão, cancela o turno CLI dessa conversa e fecha o microfone. Combinações com
outras teclas, modificadores, botões ou roda do rato não ativam a conversa.
Super+Space mantém o lançador. O bind normal não está ativo no ecrã bloqueado.

Dizer «Codex», «Gravity», «Gemini» ou outro pet conectado seleciona o destino;
as frases seguintes mantêm esse destino. É possível dizer o nome e o pedido na
mesma frase. Dizer «ditado» entrega o microfone ao Flow já ativado. «Parar
conversa» e «desligar microfone» terminam a conversa. Silêncio termina a sessão
após 60 segundos, configuráveis entre 15 e 600. O tempo a executar ferramentas
ou a responder não conta como inatividade. A captação fecha durante transcrição,
execução e reprodução e reabre para a continuação. O hotword fica suspenso após
a sessão explícita para o microfone permanecer desligado; pode ser reativado na UI.

Nomes aprendidos guardam só a transcrição local em `voicePetAliases` nas
preferências do projeto, nunca gravações ou perfis biométricos. Não é um treino
do modelo de reconhecimento. O utilizador exige ausência de cobrança por pedido
para a camada de voz e qualidade em português de Portugal. A transcrição usa
Parakeet local. Foram avaliadas duas vozes Piper/sherpa-onnx pt-PT (Miro e Dii):
o desempenho foi bom, mas o utilizador rejeitou ambas pela falta de naturalidade.
Não ativar essas vozes por omissão nem considerar a qualidade de áudio aprovada.
Depois de ouvir também Qwen local e Microsoft Duarte/Raquel online, o utilizador
escolheu Raquel pt-PT. A integração usa `edge-tts` num ambiente privado do projeto:
é um cliente não oficial do Read Aloud, envia o texto da resposta à Microsoft e
requer internet, sem chave API nem configuração de faturação no teste. Se falhar,
a resposta fica em texto. A preparação do ambiente e a opção `edgeVoicePython`
estão documentadas em `docs/LINUX-VOICE-ACCOUNTS.md` no Coucou; não instalar o
pacote globalmente. A tentativa de voz nativa Codex falhou no canal de controlo
com 404/403 e não é uma alternativa funcional nesta versão/conta. Não acrescentar
chamadas às APIs de voz OpenAI/Gemini. As contas CLI continuam a ser usadas para a conversa e ferramentas,
dentro dos respetivos limites. Os modelos são dados da aplicação, geridos pelo
projeto, e não entram nos manifestos ou no Git do sysworkspace. O script de
preparação e a avaliação técnica ficam no repositório Coucou. A voz de desktop
da OpenAI usa o orçamento Codex da subscrição, partilhado com as tarefas; não
equivale ao modo de voz do ChatGPT Chat nem a utilização ilimitada sem quota.

Validação: `python3 -m unittest discover -s tests -p test_coucou_super_voice.py`.
A verificação com teclado/microfone reais fica para a instalação integrada.
Rollback da ligação: remover o `require` e restaurar apenas os dois alvos da
transação HOME; não repor ficheiros de outras sessões.

Referências: [binds Hyprland](https://wiki.hypr.land/Configuring/Basics/Binds/),
[eventos Lua em 0.56.2](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/config/lua/LuaEventHandler.cpp),
[edge-tts](https://github.com/rany2/edge-tts),
[falha do áudio Codex](https://github.com/openai/codex/issues/35094).
