# Áudio da sessão e estado privado

PipeWire e a sua compatibilidade PulseAudio pertencem à base desktop; WirePlumber
gere a política da sessão e pavucontrol é uma interface de controlo. O componente
audio-session relaciona os cinco pacotes já declarados, sem acrescentar requisitos,
targets HOME ou intenção de ativação. O backport Bluetooth conserva a sua
[receita independente](../hardware/recipes/pipewire-hfp/README.md), o wrapper e o
drop-in declarados em bluetooth-audio. Não substituir os plugins vendor.

## Responsabilidades e caminhos

| Recurso | Autoridade e método de alteração | Validação e recuperação |
| --- | --- | --- |
| Pacotes PipeWire/WirePlumber e unidades vendor | DNF/RPM; seleção existente em manifests/packages.json. Consultar a proveniência por unidade antes de preparar uma alteração. | Verificadores de pacotes e metadados de unidades; recuperação de pacotes é distinta do rollback HOME. |
| Backport HFP e drop-in user | Receita manual bluetooth-audio; fonte HOME explícita e artefacto separado do vendor. | Seguir hashes, instalação seletiva e recuperação da receita; não reiniciar o áudio durante inventário. |
| Namespace convencional .config/pulse | Aplicação/utilizador, SENSITIVE e não declarativo; preservar localmente. Pode conter configuração, estado e autenticação. | Não ler/copiar o namespace ou seguir aliases. Recuperação privada exige revisão da implementação, conta e dispositivos de destino. |
| .config/pavucontrol.ini | Aplicação/utilizador; preferências locais preservadas, sem fonte desejada nesta revisão. | A referência upstream identifica o caminho, não os valores efetivos. Recriar na aplicação ou usar backup privado revisto; não existe rollback sysworkspace para este ficheiro. |

A [fonte pavucontrol v6.2](https://raw.githubusercontent.com/pulseaudio/pavucontrol/v6.2/src/mainwindow.cc)
resolve pavucontrol.ini no diretório XDG de configuração. A
[FAQ PulseAudio](https://wiki.freedesktop.org/www/Software/PulseAudio/FAQ/)
documenta o cookie convencional e overrides PULSE_COOKIE/PULSE_CLIENTCONFIG.
Não se consultam valores dessas variáveis ou os seus destinos privados.
A [configuração pipewire-pulse](https://docs.pipewire.org/page_man_pipewire-pulse_conf_5.html)
tem inputs/drop-ins próprios; a existência de pulse não demonstra qual servidor
está ativo, que configuração foi carregada ou quem a criou historicamente.

## Consulta e alteração controlada

```sh
sysworkspace inspect audio-session --json
sysworkspace paths audio-session --json
sysworkspace inspect observed-config:pulse --json
sysworkspace inspect observed-config:pavucontrol.ini --json
sysworkspace inspect bluetooth-audio --json
sysworkspace inspect service:user:wireplumber.service --live --origins --json
sysworkspace drift --component audio-session --grupo desktop-base --check --json
```

Paths distingue localizações convencionais de destinos de deployment e caminhos
nativos verificados. Audio-session não seleciona um plano HOME: não tem targets.
Para alterar um recurso já declarado, selecionar o componente/target apropriado,
rever o seu plan e usar o gestor existente. Os pacotes e a aplicação continuam
responsáveis pelo restante áudio; esta política não cria um segundo escritor.

Não executar testes de microfone, enumerar clientes/dispositivos privados,
alterar volumes/perfis ou reiniciar serviços para validar inventário. Rollback
HOME recupera apenas os ficheiros da transação selecionada e protege edições
posteriores; não recupera automaticamente volumes, ligações ou estado do daemon.
[Recuperação geral](../../docs/RECOVERY.md).

## Evidência e limites — 22-10-2026

As consultas read-only das três unidades user pipewire, pipewire-pulse e
wireplumber obtiveram LoadState=loaded e NeedDaemonReload=false. Os fragmentos
vendor têm providers RPM associados; WirePlumber inclui o drop-in HOME do
backport. Isso não prova ActiveState, integridade dos bytes, configuração
combinada, plugin carregado, áudio funcional ou codecs negociados.

Os metadados RPM reportaram PipeWire 1.6.9, WirePlumber 0.5.18, pavucontrol 6.2
e pulseaudio-utils 17.0. Não se inferiu um segundo servidor da presença de
bibliotecas/utilitários ou entradas multiarch. Não houve leitura de configuração
privada, dispositivos, cookies ou mudanças da sessão.
O drift selecionado confirmou os cinco requisitos de pacote, sem diferenças ou
unknown; esse âmbito não verifica o estado das aplicações ou dos dispositivos.

A baseline observada continua datada de 20-10. Em 22-10 foi revista apenas a
classificação de pulse: generated-state passou a private-state em capture-policy
e coverage observado. Não é uma nova captura nem prova de que exista um cookie.
Uma preferência segura declarada no mesmo namespace não pode reduzir a classe
privada do restante estado; o catálogo mantém separado o subconjunto gerido.

O gestor HOME recusa novos targets convencionais pulse/cookie, .pulse/cookie e
.pulse-cookie antes de plan/apply/capture. A política de segurança também recusa
esses caminhos no Git e targets HOME/system, mesmo com fonte de nome diferente
ou bytes binários sem assinatura textual. Caminhos arbitrários definidos por
ambiente não são descobertos por este filtro: permanecem sob revisão privada.
Journals, locks, backups e recuperação legados não foram migrados ou eliminados.
Os testes usam cookies sintéticos em diretórios temporários, sem credenciais reais.
