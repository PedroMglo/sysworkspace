# PIF: exposição privada pelo Tailscale Serve

Procedimento do anfitrião; o workload continua a ser gerido no projeto PIF.
A autorização do utilizador é para a PIF na sua tailnet, sem Funnel público.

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
.venv/bin/python scripts/render_user_services.py --allowed-user LOGIN_REVISTO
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
.venv/bin/python scripts/render_user_services.py --allowed-user LOGIN_REVISTO --with-tailnet-node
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
