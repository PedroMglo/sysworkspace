# Verificar a ordem do arranque sem instalar o observador

Na raiz do checkout e na conta da estação, executar os comandos individualmente. O primeiro devolve o grafo do gestor de sistema. O segundo devolve o grafo UWSM e os tempos das unidades nomeadas no arranque corrente.

```sh
python3 -I -B scripts/benchmarks/boot-power-observer/order-audit.py
python3 -I -B scripts/benchmarks/boot-power-observer/order-user.py
```

O primeiro comando cria uma raiz temporária, copia os fragmentos, drop-ins e ligações selecionados da estação, simula `systemctl --root … --no-reload enable` e pede ao parser instalado que construa transações através de `systemd-analyze verify`. Uma transação parte de `graphical.target`. Outra acrescenta pedidos por `asusd.service` e `user@1000.service` como os que o hardware e o login podem desencadear. Cada controlo positivo inverte temporariamente uma das cinco relações de ordem e exige que o parser indique um ciclo. O teste procura a mensagem de ciclo mesmo quando o parser elimina um job opcional e devolve zero. Os executáveis na raiz temporária são ficheiros vazios com modo executável, suficientes para a verificação estática. No segundo comando, o parser `--user` lê um caminho de unidades temporário com os fragmentos UWSM e drop-ins efetivos da sessão. A recolha dos tempos usa somente `show` e consultas ao journal com campos e entidades selecionados.

O alcance do grafo acaba nas unidades selecionadas. Os geradores estão desativados no ensaio, os eventos de hardware e logind chegam em momentos variáveis no arranque e o kernel pode já ter aplicado os limites antes de `local-fs.target`. Um `Before=` em PID 1 ordena jobs de arranque presentes no mesmo gestor. A prontidão da captura atrasa a conclusão do job do observador através de `Type=notify`. A unidade pode ser ignorada quando a condição falha, pode falhar ou expirar. A ordem entre jobs não exige sucesso do observador e o arranque prossegue. O valor de `TimeoutStartSec` limita a espera de prontidão; a terminação e a limpeza podem consumir mais tempo. Os valores de referência no `systemctl show` pertencem à invocação mais recente.

No arranque autorizado, comparar no mesmo boot a evidência persistida de prontidão, a aceitação pelo PID 1 e o primeiro arranque de cada serviço. O primeiro registo do Hyprland autenticado pelo journal demonstra que o executável já corria naquele instante. O gestor de sistema controla `user@1000.service` e `greetd.service`; confirmar também os PIDs reais dos compositores de `greeter` e da sessão pessoal. A ordenação destas unidades deixa possíveis acessos anteriores do kernel, de outro processo independente ou de aplicações com acesso direto a dispositivos.

A unidade Fedora e as marcas do gestor local determinam os dados desta estação. A semântica dos tipos de arranque e das dependências consta do manual da série 259. [systemd.service](https://www.freedesktop.org/software/systemd/man/259/systemd.service.html) e [systemd.unit](https://www.freedesktop.org/software/systemd/man/259/systemd.unit.html).
