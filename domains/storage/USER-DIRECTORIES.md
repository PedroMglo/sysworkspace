# Diretórios pessoais XDG

O componente user-directories relaciona o pacote já declarado xdg-user-dirs, o
mapa HOME e o marcador local de locale. Não inclui os documentos ou dados dessas
pastas. A fonte autoritativa é [user-dirs.dirs](home/.config/user-dirs.dirs), com
destino .config/user-dirs.dirs e modo 0600 em [files.json](../../manifests/files.json).
O gestor HOME instala, guarda cópias anteriores e recupera esse ficheiro; capture=false
impede a adoção automática de caminhos locais. Os destinos convencionais Linux
permanecem os mesmos; não há outra cópia Ansible ou mudança de paths físicos.

O [contrato upstream](https://wiki.freedesktop.org/www/Software/xdg-user-dirs/)
descreve os inputs globais /etc/xdg/user-dirs.conf e user-dirs.defaults, o mapa
por conta e a inicialização pelo utilitário nativo. A política de preservação de
user-dirs.locale está em [applications.json](../../manifests/applications.json).
O marcador não é um requisito de idioma do Git nem prova quem o criou.
Os defaults RPM, ativação da sessão e dados mantêm as respetivas responsabilidades.

## Consultar e alterar

```sh
./sysworkspace inspect user-directories --json
./sysworkspace paths user-directories
./sysworkspace dependencies user-directories --json
./sysworkspace plan --layer home --profile portable --component user-directories
```

Alterar apenas a fonte revista no domínio storage, rever os oito destinos e o
plano. O comando seleciona o mapa; não cria diretórios, muda locale, executa o
utilitário ou migra dados. Depois de rever o destino, aplicar só esse ficheiro:

```sh
./sysworkspace apply --layer home --profile portable --home-target .config/user-dirs.dirs
```

A aplicação pode voltar a escrever o mapa. Uma diferença de bytes é drift do
ficheiro declarado; exige rever caminhos/causa, sem assumir que todo comentário
reescrito significa uma mudança de preferência. Não conciliar automaticamente
um mapa alterado por migração de nomes, remoção de pastas ou outra aplicação.

## Ordem numa conta Fedora nova

O manual xdg-user-dirs-update(1) documenta que caminhos configurados mas
inexistentes podem ser repostos para HOME. Aplicar apenas o mapa a uma conta
vazia não cria Downloads/Documents/etc. No próximo update, essas escolhas podem
desaparecer. Inicializar os diretórios antes da primeira aplicação evita esse
caso quando os defaults e o locale correspondem aos caminhos pretendidos.

Numa conta nova sem mapa, verificar primeiro o pacote instalado, os defaults
globais, enabled e a topologia do HOME/.config. A fonte atual usa nomes ingleses.
O percurso ensaiado inicializa pelo utilitário com LC_ALL=C, antes de gerir o mapa:

```sh
# Apenas na conta nova de destino, ainda sem user-dirs.dirs ou aliases no caminho.
test ! -e "$HOME/.config/user-dirs.dirs" && \
  test ! -L "$HOME/.config/user-dirs.dirs" && \
  LC_ALL=C xdg-user-dirs-update
```

Este comando é uma escrita nativa, não um dry-run. Pode criar pastas, mapa e
marcador de locale; a variável só vale para esse processo. Confirmar os oito
diretórios exigidos pela fonte antes de aplicar o target HOME. Defaults alterados,
outro locale, nomes personalizados, caminhos externos ou conta já configurada
exigem revisão própria. Se o mapa já existir, o exemplo não faz nada; não o apagar
ou usar --force para ultrapassar a guarda. Uma migração de nomes pode envolver
dados, consumidores e a decisão de idioma da conta, fora deste restauro de ficheiro.

## Validar e recuperar

Plan HOME compara o mapa e o modo com a fonte. Depois de gerir um mapa revisto,
a consulta nativa xdg-user-dir DOWNLOAD mostra o caminho efetivo dessa escolha;
verificar também existência e topologia dos diretórios selecionados. Não executar
um mapa capturado ou desconhecido como script shell para o validar.

O ensaio Bubblewrap local usou xdg-user-dirs 0.18-11.fc43 e só o binário/manuais/
defaults públicos, a fonte revista e HOME sintético em tmpfs, sem rede, sessão,
dados ou HOME reais. O controlo negativo confirmou a reposição de Downloads para
HOME quando o mapa antecede as pastas. A inicialização nativa antes do mapa criou
os oito diretórios; dois updates seguintes preservaram os bytes da fonte. O
marcador foi criado pelo utilitário. Um segundo ensaio usou o gestor HOME real
de 9d9808c: apply selecionado, reaplicação idempotente, dois updates e rollback
recuperaram o mapa nativo original, preservando as oito pastas vazias. No controlo
negativo, rollback recusou apagar a alteração posterior feita pelo utilitário.
Isto não prova outra versão, sessão gráfica, idioma ou migração de dados.

Rollback HOME recupera o ficheiro da transação se não tiver edições posteriores;
se o utilitário o tiver alterado, a guarda exige preservação/revisão. Não reverte
diretórios criados, locale, ativações ou conteúdos. Preservar esses recursos ao
recuperar o mapa. Remover uma pasta vazia exige revisão dos consumidores; nunca
apagar recursivamente dados como consequência de rollback de preferências.
[Recuperação geral](../../docs/RECOVERY.md) · [Restauro](../../docs/RESTORE.md).
