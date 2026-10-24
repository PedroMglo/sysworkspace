# Conversa, Super e voz portuguesa nos pets

Registo histórico de 18-10-2026. Versões, caminhos de ambientes e preferências
abaixo referem-se à intervenção dessa data. Consultar a
[integração atual](../domains/desktop/COUCOU.md) antes de alterar a instalação;
este guia não prova a compatibilidade das preferências antigas com mochi.25.

Em 18/10/2026 o utilizador autorizou integrar o fork terminado e melhorar a
conversa com os pets. Está instalada a atualização `0.5.1-mochi.5`, com arranque e preferências
verificados. A fonte assinada é
`a4fe7987722c911945f4b997817a0847241916df`, em `~/Projects/coucou`, branch
`fix/linux-desktop-voice`. Inclui os pets e permissões da revisão `c2211d3`,
a integração CLI `a6479f0`/`6275e26` e o modelo de voz Luna de `7379283`.

`domains/desktop/recipes/coucou-fork.json` fixa a revisão, receita, SHA-256 e rollback do RPM.
O relay conserva o hash oficial confiado
`92bf5488ce4ff290d4573ceca24ad3d3e63520d1c16cd30b22073bffe14b8b67`.
Nunca substituir esse relay por uma compilação de testes nem desativar os hooks.

## Integração com a sessão

Aplicar seletivamente os quatro alvos declarados, conservando os backups:

- `.config/hypr/conf/binds.lua`: requer o módulo de voz e preserva os atalhos
  Ctrl+Alt e as restantes combinações do utilizador.
- `.config/hypr/conf/coucou-voice.lua`: Super esquerda/direita, sozinha, alterna
  `coucou --voice-session`. Outra tecla, modificador, botão ou roda cancela o
  gesto. Não cria um atalho normal que funcione no ecrã bloqueado.
- `.config/coucou/settings.json`: 60 segundos de inatividade, variantes de nomes,
  Raquel no ambiente privado e `voiceModels.codex: gpt-6-luna`. A escolha do
  modelo e provider do chat escrito é preservada.
- `.local/share/coucou/Flow/prefs.json`: `voiceOutput: edge`; hotword desligado,
  ditado ativado e limpeza desligada, como nas preferências anteriores.

Os ambientes ficam no projeto: `~/Projects/coucou/.build/edge-voice-env` e
`~/Projects/coucou/.build/whisper-env`. `voiceAsrPython` e `voiceAsrModel` apontam
para esse Python e `~/Projects/coucou/.build/whisper-large-v3-turbo`.
Código, lockfiles, modelos, caches e amostras pertencem ao Coucou e não são
copiados nem transformados em pacotes globais pelo sysworkspace.

Backups anteriores: `repo-20261018-024442-1xv3uli8` (integração inicial) e
`repo-20261018-030300-idu22hkf` (Luna). O backup desta atualização é `repo-20261018-035919-6bep17uv`, também indicado
no manifesto do fork. Só Coucou é reiniciado; não há reinício de áudio ou desktop.

## Uso e estados visíveis

Super sozinha começa a conversa. Esperar por «A ouvir» depois de «A ligar o
microfone», especialmente com Bluetooth. Dizer «Codex», «Gravity», «Gemini»,
«Claude» ou «Ollama» seleciona o pet; pode incluir o pedido na mesma frase.
Codex e Gravity usam as contas e ferramentas CLI nativas. Gemini/Claude usam a
família correspondente no Gravity. Ollama conserva o backend local. A conversa
não redireciona pedidos Codex/Gravity para Ollama nem ativa permissões automáticas.

O pet anima-se ao pensar, trabalhar, pesquisar ou responder. As mensagens
públicas chegam durante a execução e o balão distingue conclusão, interrupção,
erro, aprovação e pergunta. «Ouvi» mostra a transcrição. Uma tarefa concluída
não continua marcada como ativa só porque outra sessão CLI está a trabalhar.
Estados de aprovação/pergunta não expiram por silêncio; o cartão original tem
prioridade. «Rever pedido» abre esse cartão sem aceitar ou recusar nada.
Depois da decisão, o cartão resolvido recolhe para a conversa continuar no pet.

Super novamente, «parar conversa» e «desligar microfone» terminam a sessão.
O silêncio termina após 60 segundos, configuráveis entre 15 e 600. Tempo de
ferramentas ou de resposta não conta como inatividade. O microfone fecha antes
da transcrição, execução e reprodução; reabre depois. O hotword fica suspenso
no fim. «Ditado» entrega o microfone ao Flow; o novo reconhecedor também serve
o ditado. As notas com tempos/pessoas mantêm o seu mecanismo anterior.

## Reconhecimento e reprodução

Whisper Large v3 Turbo funciona localmente, com idioma português fixado e
contexto de Portugal. O Python recebe PCM em memória e não guarda gravações.
A GPU RTX 4060 usa bibliotecas CUDA 12/cuDNN 9 do venv, com versões e hashes
fixados. Não se alteram drivers nem bibliotecas globais. O processo aquece durante
a escuta, liberta-se no fim da conversa e tem também expiração por inatividade.
GPU indisponível pode usar CPU local; não há fallback para uma API paga.
Nomes aprendidos guardam apenas variantes da transcrição, sem áudio ou biometria.

Raquel pt-PT foi escolhida pelo utilizador depois de rejeitar Piper Miro/Dii e
comparar Qwen e Duarte. Usa `edge-tts`, cliente não oficial do Read Aloud, num
venv privado com hashes. Requer internet e envia à Microsoft apenas o texto que
vai ser falado. Não foi configurada chave API nem faturação por pedido.
No Linux, GStreamer já instalado reproduz frames enquanto chegam; a reprodução
portátil por blob continua disponível quando falta o player. Só a resposta final
Codex é lida, sem repetir todas as mensagens de progresso. Falhas ficam em texto
com aviso; não selecionam uma voz rejeitada ou um serviço pago.

A voz experimental nativa Codex falhou anteriormente com 404/403 e não é usada.
Gemini Live da aplicação não foi tratado como uma API gratuita reutilizável com
Gravity. A avaliação e as fontes estão em `docs/LINUX-VOICE-ACCOUNTS.md` no projeto.

## Evidência e recuperação

Passaram 461 testes JavaScript, TypeScript/Vite, 510 testes Rust da app e 34 do
relay. O sysworkspace passou 436 testes. O browser validou os balões de trabalho
e de aprovação. A ponte nativa Rust → Python → Whisper foi executada com amostra
sintética: 1,95 s de pré-carga e 0,77 s de transcrição na GPU, transcrição correta,
silêncio rejeitado e cancelamento verificado. Em CPU foram cerca de 3,7 s.
Estes ensaios não certificam a voz real do utilizador através do Bluetooth.

O utilizador confirmou Super, transcrição, resposta escrita e execução de um
pedido PostgreSQL em revisões anteriores, mas relatou falta de clareza dos
estados, reconhecimento fraco e demora na voz. São os problemas desta atualização.
O ensaio `coucou --voice-preview` valida áudio na app sem microfone ou pedido CLI.
Em 18/10 às 04:00, a app instalada começou a enviar áudio à reprodução em
2408 ms e confirmou `native streaming complete played=true`. O RPM instalado
e o relay passaram a verificação de integridade; o modelo Luna e os caminhos
Whisper estão confirmados nas preferências ativas.

DNF avisou que a transação offline antiga em cache foi invalidada ao alterar a
base RPM. Os metadados eram de 04/10, com `download-complete`, e não existia
`/system-update`; não se agendou reboot nem se aplicou esse lote. Uma futura
atualização offline deve ser preparada novamente pelo gestor de atualizações.

Para reproduzir: construir o RPM com a receita do projeto e verificar o hash;
preparar Raquel com `linux/prepare-edge-voice.py` e Whisper com
`linux/prepare-whisper.py --gpu`; instalar o RPM e aplicar apenas os quatro alvos.
Usar os backups do gestor HOME e o RPM anterior fixado em `rollback_fork` para
recuperação. Não restaurar configurações de outras sessões.
## Abrigo e presença desde o arranque — mochi.6

A versão mochi.6 acrescenta uma pequena casa na faixa livre da barra. Todos os
pets configurados continuam acessíveis aí desde o login; clicar mostra os
residentes sem lançar aplicações. A roda do rato percorre a fila quando não
cabem todos. Selecionar um pet abre apenas o cartão desse pet. Após 60 segundos
sem atividade, regressa ao abrigo; trabalho, escuta e decisões mantêm-no visível.

Abrir um cliente Codex, Gravity ou outro CLI conhecido chama o respetivo pet
antes do primeiro pedido. A reconciliação local observa apenas executáveis da
própria conta a cada dois segundos; não publica argumentos, títulos, sessões ou
prompts. Transportes Codex app-server, processos auxiliares e Ollama serve não
representam uma conversa aberta. Amostras iguais não adiam o descanso. Fechar o
último cliente observado limpa também um SessionEnd perdido, conservando uma
conversa nativa ou decisão pendente. Integrações como Spotify mantêm os próprios
eventos; a casa também disponibiliza as que não têm deteção de processo.

O arranque automático já estava ativo e foi observado após o reinício de 18/10,
às 12:02:56. A presença anterior dependia de eventos de sessão/trabalho e não
reconciliava uma CLI meramente aberta. O habitat passa também a esperar pela
geometria real da barra antes de mapear a sua superfície, a pedir um novo
snapshot ao remapear e a reconfigurar-se quando muda o monitor.

Pensar, trabalhar e ouvir são expressões/animações do próprio pet. As falas são
balões breves com cauda presa ao pet e posição atualizada em cada frame. Na
configuração desta estação ficam dentro dos espaços livres da barra, sem ocupar
o conteúdo das janelas. Clicar permite ler a mensagem completa. Concluir um
pedido não abre automaticamente um cartão de estado nem rouba o foco. Os
cartões originais de decisão conservam os seus botões e permissões.

Validação da revisão: 466 testes JavaScript, TypeScript/Vite, 511 testes Rust da
app e 34 do relay; dez testes de outras plataformas ignorados. A simulação com
os 42 píxeis e intervalo livre reais da barra confirmou ausência de mensagem
«a pensar», fala dentro da faixa, seis residentes acessíveis e chamada de Gravity
sem trocar de pet nem executar qualquer modelo. O registo nativo final consta
em domains/desktop/recipes/coucou-fork.json. A versão anterior mochi.5 é conservada para rollback.

Em 18/10/2026, depois da instalação mochi.6, reiniciou-se só o serviço de
Coucou, confirmando antes que não tinha executores ou conversas em curso. O
novo processo iniciou às 12:29:28 e recuperou um cliente aberto às 12:29:30;
o primeiro hook só chegou às 12:29:42. Uma captura apenas da barra confirmou
o pet Codex e a casa presentes nos espaços livres. A unidade de autostart ficou
ativa depois de daemon-reload. Não foi necessário reiniciar o PC para este
ensaio. rpm -V passou e o hash do relay oficial manteve-se inalterado.
