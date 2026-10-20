# Ensaio PipeWire HFP 1.6.9

Estado: aplicado nesta estação e validado nos dois headsets disponíveis.
É um backport local; reavaliar após atualizações do Fedora.

O Fedora observado tem PipeWire 1.6.9, WirePlumber 0.5.18 e BlueZ 5.87.
Sony WF-1000XM6 e MOMENTUM 4 ficam sem áudio depois de reabrir o microfone.
No baseline MOMENTUM, três capturas de 5 segundos com `pw-record`, separadas
por 3 segundos de regresso a A2DP, deram 1/3 com amostras não nulas.
Só se guardam contagens, duração, pico e RMS; áudio e transcrições não entram
no repositório. Os testes não substituem uma conversa real com voz.

Os dois patches são alterações oficiais do PipeWire: remoção assíncrona dos
nós usada pelo WirePlumber recente e reposição da contagem de erros após uma
aquisição bem-sucedida. As origens e hashes ficam em `source.json`.
Não se altera o kernel nem se desativa mSBC globalmente.

Compilar em contentor Fedora 44 (`Containerfile`), com o arquivo 1.6.9
verificado pelo hash, os patches aplicados por ordem e `sh build.sh` dentro
da árvore extraída. O alvo é exclusivamente `libspa-bluez5.so`. O código
extraído, os objetos e as imagens são estado local de build, não fontes Git.

Um ensaio usa uma árvore SPA temporária: links para todos os plugins e codecs
da distribuição, substituindo apenas `bluez5/libspa-bluez5.so` pela compilação.
Aplicar `SPA_PLUGIN_DIR` apenas à unidade WirePlumber de teste, depois de rever
as capturas ativas e os destinos de áudio. Reiniciar WirePlumber interrompe
brevemente a reprodução. Confirmar o caminho efetivamente carregado em
`/proc/<pid-do-wireplumber>/maps` e voltar a resolver os destinos pelo nome.
Não encerrar browsers, editores ou outras aplicações reais durante o ensaio.

Rollback: remover exclusivamente o override de teste, recarregar as unidades
e reiniciar WirePlumber. Confirmar o plugin da distribuição e A2DP. Preservar
os ficheiros do ensaio até a validação terminar; não apontar um autostart para
uma compilação temporária. Uma atualização do PipeWire invalida este build:
é obrigatório verificar novamente a versão e remover o override antigo.

## Resultado aplicado — 18/10/2026

Os patches oficiais resolveram a repetição das capturas nesta estação; não foi
necessário aplicar os patches experimentais de terceiros sobre AT+BCS.
O plugin final é compilado com `--prefix=/usr --libdir=lib64`, para usar também
a tabela Fedora `bluez-hardware.conf`. Os codecs continuam a ser os do RPM.

Comparação equivalente MOMENTUM 4: **1/3 → 3/3** capturas com sinal, 5 s por
captura, 3 s entre elas. Antes, as rondas 2/3 produziram apenas 9–10 mil frames
silenciosos; depois, cerca de 80 mil frames por ronda, sem erros, com regresso
a A2DP. Duas séries exploratórias adicionais passaram 4/4 cada. Seis capturas
no perfil HFP fixo também receberam sinal, mas não contam como testes de troca
de perfil. Após reiniciar WirePlumber, o BlueZ só anunciou HFP; reconectar
apenas os auscultadores recuperou os perfis A2DP. Não foi preciso reiniciar o
PC nem encerrar o browser.

O utilizador confirmou **dois ditados distintos e vídeo com imagem/som** nos
MOMENTUM 4 e depois nos **Sony WF-1000XM6**. Isto valida estes dois dispositivos;
não é uma garantia universal. A correção não fixa nomes/endereços Bluetooth.
Métricas: `docs/reviews/2026-10-17-metrics.json`, chave
`bluetooth-hfp-2026-10-18`. Repetição deliberada (abre o microfone):

```sh
python3 scripts/audio_capture_probe.py --rounds 3
```

O sinal de término usado pelo teste faz `pw-record` 1.6.9 devolver 1 mesmo
sem erro de transporte. A métrica distingue esse fim planeado de uma falha;
nunca conclui sucesso a partir da existência de frames silenciosos.

## Instalação e restauro

A instalação é por utilizador, em
`~/.local/lib/sysworkspace/pipewire-hfp/1.6.9-07605bdf/`. Não depende de `/tmp`.
O wrapper e o override systemd são fontes do manifesto HOME. O binário gerado
não entra no Git: origem, patches, receita de build, licença e SHA-256 estão
nesta pasta. `install.py` recusa versão/hash diferentes, symlinks nos pais e
colisões com instalações desconhecidas. Uma atualização de RPM faz o wrapper
voltar ao plugin da distribuição; reavaliar então se este backport ainda é
necessário. Não se bloqueiam atualizações do Fedora.

```sh
# Na árvore 1.6.9 extraída do arquivo cujo hash está em source.json:
git apply --check /caminho/sysworkspace/domains/hardware/recipes/pipewire-hfp/0001-async-node-removal.patch
git apply /caminho/sysworkspace/domains/hardware/recipes/pipewire-hfp/0001-async-node-removal.patch
git apply --check /caminho/sysworkspace/domains/hardware/recipes/pipewire-hfp/0002-reset-error-count.patch
git apply /caminho/sysworkspace/domains/hardware/recipes/pipewire-hfp/0002-reset-error-count.patch
# Compilar com Containerfile/build.sh, sem instalar dependências no anfitrião.
# De volta ao sysworkspace, rever primeiro o plano:
python3 domains/hardware/recipes/pipewire-hfp/install.py /caminho/build/spa/plugins/bluez5/libspa-bluez5.so
python3 scripts/manage.py plan --only .local/bin/wireplumber-hfp \
  --only .config/systemd/user/wireplumber.service.d/20-hfp-backport.conf
# Aplicar exclusivamente estes alvos:
python3 domains/hardware/recipes/pipewire-hfp/install.py /caminho/build/spa/plugins/bluez5/libspa-bluez5.so --apply
python3 scripts/manage.py apply --only .local/bin/wireplumber-hfp \
  --only .config/systemd/user/wireplumber.service.d/20-hfp-backport.conf
systemctl --user daemon-reload
systemctl --user restart wireplumber
```

O build observado usa Fedora 44, GCC 16.2.1 e Meson do contentor. Uma reconstrução
com toolchain diferente pode ter outro hash: rever as diferenças antes de
atualizar `source.json` e o wrapper. Nunca aceitar automaticamente outro binário.
Após aplicar, verificar o caminho do plugin carregado em `/proc/<pid>/maps`.
Se o perfil estéreo não estiver disponível após o reinício, reconectar apenas
o headset usado no teste e selecionar o perfil A2DP que o dispositivo anuncia.
Preservar gravações/chamadas reais; não reconectar durante uma delas.

Backup desta aplicação: `repo-20261018-002435-x4a6l27l`. Para rollback, usar
`manage.py rollback --backup <diretório-do-backup>` e recarregar/reiniciar apenas
WirePlumber. A pasta de artefactos pode ficar inativa, sem custo em repouso.
Não remover overrides alheios nem a configuração completa de áudio.

Fontes oficiais: [remoção assíncrona dos nós](https://gitlab.freedesktop.org/pipewire/pipewire/-/merge_requests/3004)
e [contagem de erros de transporte](https://gitlab.freedesktop.org/pipewire/pipewire/-/merge_requests/2997).
