# PIF: exposição privada pelo Tailscale Serve

Procedimento do anfitrião; o workload continua a ser gerido no projeto PIF.
A autorização do utilizador é para a PIF na sua tailnet, sem Funnel público.

## Promoção revista 0.15.0 — 12-12-2026

O procedimento de produção atual usa os operadores da PIF, imagem por digest e
cinco serviços conjuntos: API, batch worker, stream worker e os dois controllers.
Os exemplos históricos abaixo não substituem este fluxo. O checkpoint, o runtime,
os Quadlets e as credenciais continuam privados no projeto PIF.

A revisão em `docs/reviews/2026-12-12-pif-prod-0150.md` vincula o plano exato.
Confirmar CI oficial de develop, bundle e wheels imutáveis, tag anotada v0.15.0,
handoff e imagem; preparar o plano com `promote_verified_candidate.py`. Apenas
nesta release o proprietário autorizou tag e commits sem assinatura, identificados
por `pif0150-20261212`; hooks e configuração global de assinatura permanecem ativos.

O perfil Tapo injeta exclusivamente no API a credencial de leitura das janelas
e o mount readonly `/run/pif-casa-tapo/reader`. O batch worker recebe a escrita raw
e `/run/pif-casa-tapo/writer`. A credencial Tapo autorizada fica no secret root
existente do worker, sem substituir a credencial Drive. Os outros três serviços
não recebem estes acessos. Manter a rede host já existente, HTTPS privado e todos
os limites; não alterar VPN, Serve, firewall, roles ou schemas dos destinos.

Após a revisão Git, executar `production_maintenance.py quiesce --adopt-inactive`
apenas quando os cinco serviços estiverem inativos, o conector tailnet ativo e
não houver runs/SQL pendentes. O operador valida a origem das unidades e a imagem
de rollback antes de fechar a admissão. Se os serviços estiverem ativos, usar o
drain normal. Capturar um único checkpoint novo, cifrá-lo com o mecanismo OpenPGP
AES256-OCB existente da PIF e verificar a decifragem/restauro em estado isolado.
Copiar apenas o ciphertext através de `storage-governance external-run`; a identidade
do SSD e os hashes devem coincidir. A chave permanece privada no mecanismo PIF.

Aplicar o plano com o commit desta revisão e o ACK cifrado/offsite. Retomar pelos
hooks oficiais, conferir cinco imagens, prontidão HTTPS, autenticação e abertura
da admissão. Registar depois as onze conexões autorizadas, ativá-las explicitamente
e emitir dois perfis com rotação: SQL reader só para a view de janelas e runner
só para nove origens Tapo e receção raw. O consumidor valida e ativa o seu caller.

Rollback: manter a imagem 0.13.3 por digest e os ficheiros `before-promotion` do
plano. Fechar admissão, drenar, verificar ausência de trabalho e repor apenas as
unidades/configuração PIF anteriores; daemon-reload e retoma verificada. Preservar
checkpoints, raw e ledger; nunca restaurar automaticamente sobre o controlo nem
apagar volumes. Novos runs 0.15.0 exigem revisão antes de executar num core antigo.
Nenhuma evidência desta promoção equivale a uma garantia de recuperação integral
fora da retenção dos equipamentos ou a um ensaio real de desligar a VM.

Antes de aplicar: confirmar estado/branch Git, preservar alterações concorrentes,
ler tailscale status e serve status, validar porta HTTPS 8443 livre e backend
PIF apenas em 127.0.0.1:8765 com --tailscale-only e login permitido explícito.
Usar pif access plan para obter owner, URL e hash da configuração observada.
Os valores reais de login/hostname e qualquer token ficam na configuração privada
do workload, sem os exportar para este repositório.

## Serviços da conta

Os templates `deploy/systemd/*.service.in` e o renderer
`scripts/render_user_services.py` pertencem ao repositório PIF. Não copiar o
venv, SQLite, tokens ou artefactos para sysworkspace. O renderer cria unidades
revistas em `.pif/systemd/` e login permitido em `.pif/tailnet.env` (0600), sem
instalar serviços. Recusa substituir configuração diferente já existente.
Este perfil usa exclusivamente os dados sintéticos de desenvolvimento: define
`PIF_MODE=development`, `PIF_HOME` do projeto e `PIF_CONTROL_DSN` vazio. Não
executa migrações nem usa PostgreSQL pessoal.

Na raiz do projeto PIF, depois de fonte e commit revistos:

```sh
.venv/bin/python scripts/render_user_services.py --allowed-user LOGIN_REVISTO \
  --runtime-root .pif/runtime/0.4.0
systemd-analyze --user verify .pif/systemd/pif-api.service .pif/systemd/pif-worker.service
systemctl --user link "$PWD/.pif/systemd/pif-api.service" "$PWD/.pif/systemd/pif-worker.service"
systemctl --user daemon-reload
systemctl --user enable --now pif-api.service pif-worker.service
systemctl --user is-active pif-api.service pif-worker.service
```

Preservar unidades homónimas preexistentes: rever origem/conteúdo antes de
substituir. API e worker têm restart em falha, UMask 0077, NoNewPrivileges e
limites CPU/memória/processos. O sandbox dos plugins continua a ser o da PIF.
O gestor de utilizador desta estação já tem linger; esta intervenção não altera
essa opção nem ativa serviços de sistema. Só o backend API abre 127.0.0.1:8765.

## Exposição e verificações

Depois de confirmar a API privada pronta e reler o plano Serve, executar:

```sh
tailscale serve --bg --https=8443 http://127.0.0.1:8765
tailscale serve status
```

A PIF exige identidade Serve mais bearer/scopes próprios. Verificar allowlist de
utilizadores e grants Tailscale para tcp:8443. Grants são aditivos: rever regras
globais amplas antes de alegar restrição de rede. Não modificar outros serviços.
Testar sucesso pelo peer autorizado, recusa de outro utilizador e inacessibilidade
do backend a partir de LAN/Internet. Sem esses testes, reportar como preparado.

Rollback apenas da entrada PIF, depois de confirmar que a porta ainda lhe pertence:

```sh
tailscale serve --https=8443 off
systemctl --user disable --now pif-api.service pif-worker.service
```

Remover os links em `~/.config/systemd/user/` apenas se ainda apontarem para as
unidades renderizadas PIF; depois `systemctl --user daemon-reload`. Conservar os
dados/artefactos PIF e qualquer backup privado. O rollback não apaga pipelines.

Não usar serve reset, Funnel, alterações Proton/Tailscale up/firewall ou restart
de serviços existentes. Não armazenar identidades de dispositivo, certificados,
auth keys ou tokens nesta fonte. Arranque/restart, ambientes e artefactos da PIF
pertencem ao projeto PIF. A ativação live só se regista depois de observada; este
procedimento por si só não comprova que o serviço esteja ativo.

## Identidade lógica do conector PIF

Para a aplicação aparecer em Services como `svc:pif`, preparar um nó lógico
dedicado no mesmo computador. Não exige VM/computador adicional. A unidade
opcional PIF `pif-tailnet.service` usa o tailscaled já instalado, em modo
userspace, sem TUN, DNS/rotas do sistema ou credenciais da máquina Fedora.
Estado privado `.pif/tailscale/`, socket privado
`$XDG_RUNTIME_DIR/pif-tailnet/tailscaled.sock`; nunca os copiar para Git.

O utilizador define na consola `tag:pif-host` (owner revisto) e o serviço `pif`
com endpoint `tcp:443`. Só o conector recebe a tag, não a Fedora pessoal.
Renderer/validação e instalação, na raiz PIF:

```sh
.venv/bin/python scripts/render_user_services.py --allowed-user LOGIN_REVISTO \
  --runtime-root .pif/runtime/0.4.0 --with-tailnet-node
systemd-analyze --user verify .pif/systemd/pif-tailnet.service
systemctl --user link "$PWD/.pif/systemd/pif-tailnet.service"
systemctl --user daemon-reload
systemctl --user enable --now pif-tailnet.service
tailscale --socket="$XDG_RUNTIME_DIR/pif-tailnet/tailscaled.sock" up \
  --hostname=pif-host --advertise-tags=tag:pif-host \
  --accept-dns=false --accept-routes=false --ssh=false --timeout=60s
tailscale --socket="$XDG_RUNTIME_DIR/pif-tailnet/tailscaled.sock" serve \
  --service=svc:pif --https=443 http://127.0.0.1:8765
```

Autenticação do novo nó só no browser local; sem recolher auth keys/chaves do
daemon existente. O utilizador aprova o novo host em Services e revê grants ao
destino `svc:pif`, `tcp:443`. Não ativar auto-approval amplo nem alterar grants
alheios. Os comandos acima não se podem executar sem `--socket`: isso atuaria
sobre a Fedora, fora deste âmbito. A unidade não depende do daemon do sistema.

Manter a rota Fedora:8443 até passar E2E HTTPS/auth/worker pelo novo DNS. Depois
retirar só a entrada PIF antiga, após confirmar ownership. Rollback do conector:
desligar apenas o Serve svc:pif no socket dedicado e
`systemctl --user disable --now pif-tailnet.service`. Remoção da identidade na
consola exige confirmar o nó exato. Este procedimento não declara Service live
sem autenticação, aprovação e verificação; preservar o acesso anterior se falhar.

## Ativação PIF Service — 31-10-2026

O conector userspace exclusivo PIF foi autenticado no browser como `pif-host`,
com `tag:pif-host`. O utilizador definiu o Service `pif`, aprovou esse host e
guardou um grant da sua conta para `tag:pif-host`, só `tcp:443`. Esta tag cobre
a PIF na política efetiva; não a reutilizar em workloads alheios. A descrição
foi completada sem alterar permissões. As quatro regras anteriores ficaram
preservadas. Login real e sufixo DNS permanecem privados no workload.

Antes do grant faltavam DNS/rota; depois MagicDNS e rota TailVIP pela interface
Tailscale foram confirmados. Após emissão ACME, HTTPS com certificado validado
e `scripts/e2e_private.py --url "$PIF_SERVICE_URL"` passaram: bearer obrigatório,
SDK/CLI/curl coerentes, pipelines registada/efémera, idempotência, worker e audit.
Só dados sintéticos development, sem promoção de conectores/dados pessoais.

O proxy antigo PIF na Fedora:8443 foi então removido. Antes: comparar exatamente
TCP/Web com o backend 127.0.0.1:8765, verificar ausência de Funnel, obter backup
0600 do Serve em `.pif/host-serve-before-cutover-*.json` e readiness no Service.
Aplicação limitada a `sudo tailscale serve --https=8443 off`, com autenticação
nativa. Depois: comparar todo o estado restante e readiness 200 do Service.
Não houve reset, Funnel, mudanças manuais de DNS/rotas/VPN/firewall nem alteração
de serviços alheios. Grants e atributos globais preexistentes não foram alargados.

Rollback do proxy: só após rever o estado atual, repor a entrada 8443 com o
comando anterior, sem substituir outros endpoints. Rollback do novo Service:
desligar apenas svc:pif no socket privado e parar `pif-tailnet.service`; revogação
da identidade exige confirmar o nó exato na consola. Não apagar estado para
fingir revogação. Teste por outro utilizador real continua pendente.


## Runtime de wheel fixo — 01-11-2026

Perfil preparado: API/worker usam um runtime versionado privado do projeto, em vez do venv editable
de desenvolvimento. Wheel, dependências e estado continuam no âmbito PIF;
sysworkspace guarda apenas este procedimento de integração. Templates/renderer e
prepare_runtime.py pertencem ao repositório PIF, sem cópia de venv ou credenciais.

Antes da troca, confirmar release/tag/hash, runtime preparado e ausência de jobs
ativos. Na raiz PIF, gerar lock mínimo a partir do uv.lock aprovado e preparar:

```sh
uv export --frozen --no-dev --extra paperless --no-emit-project \
  --format requirements-txt -o .pif/runtime-0.4.0.lock
.venv/bin/python scripts/prepare_runtime.py --home .pif \
  --wheel dist/personal_ingestion_framework-0.4.0-py3-none-any.whl \
  --release-manifest deploy/release.json --requirements .pif/runtime-0.4.0.lock
.venv/bin/python scripts/render_user_services.py --allowed-user LOGIN_REVISTO \
  --runtime-root .pif/runtime/0.4.0 --output-dir .pif/systemd-candidate
systemd-analyze --user verify .pif/systemd-candidate/pif-api.service .pif/systemd-candidate/pif-worker.service
```

Downloads exigem --allow-downloads explícito. O preparer verifica hash do wheel,
instala dependências locked/hash-verificadas e compara fontes instaladas com o
artefacto. Recusa substituir runtime existente diferente. O renderer verifica
manifest/ficheiros e não altera unidades ativas. O Python/OS continua gerido pela
estação; não se declara imagem hermética ou aprovação production.

Rever diff das unidades: apenas ExecStart para runtime/0.4.0/bin/pif e
PYTHONDONTWRITEBYTECODE. Preservar paths de estado, login, scopes, limites e proxy.
Fazer backup 0600 das duas unidades correntes e confirmar links systemd ainda
pertencentes à PIF. Parar apenas API/worker, instalar exatamente as candidatas,
daemon-reload e arrancar. Tailscale/conector, rede e outros workloads não mudam.

Depois: is-active dos três serviços PIF; OpenAPI deve reportar a versão esperada;
E2E HTTPS privado e inventário por API/SDK/CLI. Uma identidade temporária pode ser
emitida com scopes mínimos e revogada no fim, sem substituir credenciais atuais.
Rollback restaura somente as duas unidades guardadas, daemon-reload e restart
API/worker, após verificar que não existem alterações posteriores. Preservar
dados, artefactos, ambientes e histórico. Registar aplicação apenas quando observada.
