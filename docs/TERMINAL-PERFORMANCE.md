# Fluidez do WezTerm com várias sessões de agentes

## Revisão de 20/10/2026

A estação tinha margem de CPU e memória, sem pressão significativa de I/O ou
temperaturas elevadas: Ryzen AI 9 HX 370, 24 CPUs lógicos, cerca de 13 GiB de
memória disponível e CPU a aproximadamente 52 °C. O monitor DP-5 mantinha
3440×1440 a 240 Hz. O WezTerm usava a GPU AMD; não se encontrou renderização
por software nem saturação da GPU que explicasse o sintoma.

O problema observado concentrou-se na thread principal de `wezterm-gui`
20261012_052341_2e86f056: aproximadamente 100–101% de **um núcleo**, mesmo
com o sistema folgado. Consultas locais `wezterm cli list` excediam limites de
3–5 segundos. A recarga da configuração original não corrigiu o comportamento.

Uma amostragem `perf` com `cpu-clock:u` mostrou trabalho sobretudo no executável
e em alocação/comparação/libertação de memória, sem símbolos suficientes para
atribuir uma função Rust específica. Não foi alterada a política de `perf`,
SELinux ou ptrace. Uma leitura breve da pilha da interface desligou o depurador
imediatamente; não se depuraram nem suspenderam os processos filhos dos agentes.

## Correção aplicada

Retirou-se o callback Lua síncrono `format-tab-title`, que calculava diretório,
processo e índice para todas as tabs. A barra usa agora o formatador nativo,
com `show_tab_index_in_tab_bar = true`. Mostra os títulos das aplicações ou os
nomes definidos manualmente, em vez do nome automático da pasta. O callback
do estado direito, os atalhos, a fonte e o histórico de 100000 linhas mantêm-se.

O teste apenas com o formatador de títulos retirado, mantendo o estado direito,
mediu 25,3% de um núcleo e uma consulta CLI em 14 ms. A confirmação após aplicar
a fonte final mediu **27,8% em 10,01 segundos**, com a consulta a responder em
**14,1 ms**. A GPU apresentou em média 30,5% de utilização durante esta amostra.
Os sete panes mantiveram os mesmos IDs durante a validação. O mesmo processo
WezTerm e os cinco processos Codex identificados no diagnóstico continuavam
presentes; não se fechou nenhum terminal ou agente, nem se reiniciou o compositor.

As primeiras comparações com apenas dois segundos de espera após a escrita
ainda mediam 100%. A recarga estava atrasada: foi necessário esperar e confirmar
visualmente que os novos títulos tinham aparecido. Não interpretar a escrita
do ficheiro ou o término de um comando de teclado como prova de aplicação.

Estas são amostras da sessão em trabalho, não um benchmark com carga idêntica
nem uma medição de latência de teclado/FPS. A remoção do callback foi suficiente
para recuperar a resposta de controlo e libertar a thread principal nesta sessão;
não identifica um defeito específico do kernel ou do driver.

## Aplicação e recuperação

A configuração tem fonte em `domains/desktop/home/.config/wezterm/wezterm.lua` e entrada exata
no manifesto HOME. Aplicar só esse alvo:

```sh
python3 scripts/manage.py plan --only .config/wezterm/wezterm.lua
python3 scripts/manage.py apply --only .config/wezterm/wezterm.lua
```

O gestor guarda o backup da transação e o WezTerm recarrega a configuração
automaticamente. A transação desta intervenção chama-se
`repo-20261020-013633-5l87ywz0`, sob
`~/.local/state/hyprland-setup/backups/`. O seu backup conserva o estado exato
anterior à aplicação, incluindo o teste temporário de títulos desativados;
para repor o comportamento original, restaurar a fonte Git anterior e voltar
a aplicar apenas este alvo. Não é necessário reiniciar o WezTerm para mudar
o formatador. Capturas, logs e perfis de diagnóstico permanecem privados e
não são versionados.

Validação: carregamento real da configuração com `wezterm --config-file …
show-keys`, plano/aplicação limitada ao alvo, observação da janela exata com
`pet-desktop`, consultas CLI, métricas da sessão, `scripts/check.py` e 436 testes
unitários (dois ignorados). Não se alteraram prioridades, limites de recursos,
dependências ou configurações dos projetos em execução.

Referências oficiais: [evento format-tab-title](https://wezterm.org/config/lua/window-events/format-tab-title.html),
[implementação da barra de tabs](https://github.com/wezterm/wezterm/blob/2e86f056/wezterm-gui/src/tabbar.rs)
e [recarga automática da configuração](https://wezterm.org/config/files.html).
