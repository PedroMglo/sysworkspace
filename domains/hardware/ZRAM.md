# Zram: input declarativo e memória comprimida

O domínio hardware guarda a fonte pública em
[files/etc/systemd/zram-generator.conf](files/etc/systemd/zram-generator.conf).
O gestor system instala-a no caminho Linux /etc/systemd/zram-generator.conf,
com root:root 0644, backup privado e journal. A swap e as unidades geradas
continuam dinâmicas; não copiar outputs de /run para /etc. Outros inputs
continuam externos. [Decisão e compatibilidade](../../docs/adr/0027-deferred-zram-input.md).

## Consultar

```sh
sysworkspace inspect zram --json
sysworkspace paths zram --json
sysworkspace dependencies zram --mermaid
sysworkspace inspect system:/etc/systemd/zram-generator.conf --json
sysworkspace inspect service:system:dev-zram0.swap --json
sysworkspace paths service:system:dev-zram0.swap --json
sysworkspace dependencies service:system:dev-zram0.swap --json
sysworkspace boot --json
sysworkspace plan --layer system --system-group zram
python3 scripts/system.py apply --group zram --dry-run
```

O catálogo usa observações datadas. boot lê só fontes explícitas e publica
systemd.zram sem valor ou com 0/1; valores desconhecidos ficam omitidos e
ocorrências repetidas não são reduzidas a uma política efetiva. O plano compara
apenas o input declarado: diferenças de rotas, swap ocupada, tamanho carregado
ou estado de execução não passam a drift deste ficheiro. Preview JSON mostra
comandos/metadados; não executa preflight privilegiado nem certifica efeitos.

## Contrato declarado versus SourcePath nativo

SourcePath é um campo de metadados da unidade systemd, não o campo source do
manifesto sysworkspace. Vazio significa que a unidade não reportou esse caminho.
A origem Git e o destino Linux acima são conhecidos; a ausência do metadado não
impede localizar, validar ou restaurar o input. Confirmar a política efetivamente
carregada exige ainda verificar sobreposições e estado de execução.
O [manual systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#SourcePath=)
define esse campo; o [gerador v1.2.1](https://github.com/systemd/zram-generator/blob/v1.2.1/src/generator.rs)
escreve a unidade de swap sem o preencher. Isso não autentica o binário nativo.
A leitura selecionada de 24-10 às 14:31 UTC confirmou a unidade ativa, sem reload
pendente, SourcePath vazio e input administrativo igual à fonte Git. Não executou
o gerador, alterou a swap ou provou qual input venceu todas as sobreposições.

O tipo zram em generated_inputs de capture-policy.json revê duas responsabilidades:
o gestor system conserva o input público já declarado; inputs vendor, drop-ins
externos e argumentos de boot ficam sob RPM/administração nativa, com valores
preservados e não adotados. O catálogo deriva a fonte e a referência aos restantes
caminhos dos manifestos existentes, sem outra lista de valores ou paths.

inspect da saída mostra declared_generator_input_review e generation.declared_input.
A relação uses-declared-generator-input tem scope reviewed-declared-generator-input,
effective=false e native_sourcepath=not-reported. É a associação do contrato
suportado ao input Git, não a origem do fragmento carregado ou a prova de que esse
input venceu outros ficheiros. published_generation.input continua not-reported.
Não se cria uma relação generated-from por inferência, nem se copia a unidade
volátil para /etc.

paths da unidade localiza o source selecionado e mostra declared_generator_inputs,
com deployment=false. A relação não expande membros de deployment, não solicita
aplicação e não transforma a saída em ficheiro gerido. Drift da saída dinâmica
continua separado; comparar a fonte pelo componente zram e grupo system zram.

A revisão só é projetada para dev-zram0.swap com metadados completos/frescos no
snapshot e o generator documentado associado ao RPM esperado. Exige o input
declarado com validação/captura/permissões próprias e grupo opt-in/deferred.
Falta do contrato, fonte ou evidência reabre a revisão. Outro escritor declarado
nos caminhos externos ou na saída também impede a delegação. A comparação de
overlap é lexical: aliases físicos e conteúdo nativo continuam não verificados.

Este fecho administrativo não valida instalador histórico, execução do generator,
precedência efetiva, swap carregada ou pressão de memória. O review genérico de
fragmento/ativação continua a indicar as suas limitações. Retirar a política
reabre só esta decisão e remove a relação derivada, sem alterar a máquina.
O novo tipo exige código/dados atualizados juntos: o leitor anterior recusa-o
antes da captura. Os schemas das observações e os planos/journals não mudam.

## Fonte, consumidores e limites

A revisão explícita de 24-10 selecionou zram0 com ram / 2 e zstd como input
público reproduzível. A fonte tem 57 bytes e coincide com o hash do ficheiro
administrativo revisto nessa leitura; o inventário não promove configurações
automaticamente. O ficheiro não tinha proprietário RPM. O grupo zram é opt-in,
com activation=deferred, e tem de ser selecionado sozinho. Os grupos por omissão
e os payloads dos doze grupos anteriores mantêm-se iguais.

| Localização | Responsável e âmbito |
| --- | --- |
| domains/hardware/files/etc/systemd/zram-generator.conf | Fonte Git autoritativa para o input público selecionado. |
| /etc/systemd/zram-generator.conf | Destino gerido por system; capture=false evita importar comandos ou novos campos privados. |
| /usr/lib/systemd/system-generators/zram-generator | Consumidor fornecido pelo RPM zram-generator. |
| /usr/lib/systemd/system/systemd-zram-setup@.service | Template vendor; prepara o dispositivo, sem writer próprio do sysworkspace. |
| /usr/lib/systemd/zram-generator.conf e .conf.d | Inputs vendor; não sobrepor uma atualização RPM com uma cópia antiga. |
| /usr/local/lib/systemd/zram-generator.conf e .conf.d | Inputs locais externos, não adotados. |
| /etc/systemd/zram-generator.conf.d | Drop-ins administrativos externos, não adotados. |
| /run/systemd/zram-generator.conf e .conf.d | Inputs transitórios externos, não declarativos. |
| /proc/cmdline | Argumentos do boot atual; systemd.zram pode sobrepor os inputs. |

O [manual v1.2.1](https://github.com/systemd/zram-generator/blob/v1.2.1/man/zram-generator.conf.md)
explica a precedência dos drop-ins e permite opções com comandos set!, writeback
e montagens. O contrato inicial recusa essa linguagem aberta: só [zram0], os
dois campos exatos e valores públicos limitados. Aceita ram, ram / N (1–999),
inteiro em MiB (0–9999999), e algoritmos zstd/lz4/lzo/lzo-rle/lz4hc/842/deflate.
Recusa outras secções, defaults, campos duplicados, continuações, NUL e mais de
16 KiB. Isto valida um subconjunto; não prova suporte do algoritmo no kernel,
RAM disponível, política efetiva, hibernação ou compatibilidade com outros inputs.

## Aplicação e recuperação

Editar a fonte Git e rever o plano acima. A aplicação autorizada seria
python3 scripts/system.py apply --group zram. O gestor pede só a transação do
ficheiro: **não solicita daemon-reload, restart, swapoff, mkswap ou reboot**.
O preflight root repete validação, permissões e isolamento; recusa ações ou
outros ficheiros/grupos. Outros consumidores podem ler o input a qualquer
momento: ativação diferida não promete ausência de efeitos até ao próximo boot.
Não executar uma aplicação na estação apenas para testar o mecanismo.

O grupo opcional de pacotes zram declara zram-generator e zram-generator-defaults.
Selecionar pacotes com --grupo acrescenta-os aos defaults; não é uma seleção
isolada dos dois RPMs. Os scriptlets de instalação têm efeitos próprios e não
herdam a promessa file-only. Não instalar pacotes na estação durante a validação.
A VM usa artefactos públicos fixados, assinatura verificada e repositórios
remotos desligados para a transação no convidado.

history localiza o journal. rollback não tem simulação própria; rever o journal
antes de o executar. Para recuperar efetivamente o input, rever DIR e usar rollback DIR; uma operação
interrompida usa recover. Ambos exigem autorização de escrita no contexto real.
Edições posteriores são preservadas, salvo --force explícito. Os backups,
transações e lock legados não mudam. Versões antigas recusam zram-input antes
de escrever; atualizar código e manifesto juntos. Para downgrade, retirar o
novo grupo/entrada em conjunto com o código, preservando os journals existentes.

A recuperação do ficheiro não restaura páginas de swap ou conteúdo transitório.
O [manual do gerador](https://github.com/systemd/zram-generator/blob/v1.2.1/man/zram-generator.md)
explica que reiniciar a preparação recria o dispositivo e pode deslocar páginas
para outra memória. Planeamento de reboot/recuperação exige rever carga,
consumidores e acesso de emergência. Não usar swapoff/restart como diagnóstico.

## Evidência e reconstrução isolada

A baseline de 24-10 encontrou os dois inputs principais vendor e /etc, e ausência
nos outros seis caminhos explícitos de ficheiros/drop-ins; não houve pesquisa
recursiva. O vendor associou-se a zram-generator-defaults e ao cabeçalho RPM.
SourcePath não reportado na saída continua desconhecido; o catálogo não inventa
uma relação generated-from para o input gerido. [Consulta anterior](../../docs/reviews/2026-10-24-zram-inputs.md)
conserva o âmbito da fase anterior à adoção explícita.

O parser nativo foi exercitado com RAM/cmdline sintéticos em Bubblewrap, sem
HOME, rede ou sysfs do anfitrião, e com criação de dispositivos desativada pelo
modo de teste. Isso prova parsing/geração, não preparação ou efeitos na memória.
O [ensaio VM](../../automation/testing/VM.md#input-zram-sem-ativação-na-estação)
exercita os efeitos no convidado; os resultados datados ficam em
[VALIDATION](../../docs/VALIDATION.md). O ensaio de storage/Btrfs não substitui
esta prova, e nenhuma destas provas certifica pressão de memória, hardware
físico, writeback ou hibernação na estação.
