# Primeira instalação de produção da casa no Fedora

## Âmbito e decisão

O utilizador escolheu o Fedora existente para começar a configurar a casa e pediu
main para produção, dev para testes, metadados do repositório e CI/CD com tags e
releases automáticas. Não há anfitrião dedicado nem dispositivos físicos para
ensaios. HAOS dedicado fica como evolução. Esta entrega não certifica protocolos
que ainda não foram exercitados com equipamentos reais.

O projeto privado [home-infrastructure](https://github.com/PedroMglo/home-infrastructure)
gere o workload. Sysworkspace regista apenas a integração de administração e a
unidade de utilizador. Não captura configuração autenticada, morada, coordenadas,
inventário privado ou backups da aplicação.

## Alterações e verificação

| Componente | Estado e evidência |
|---|---|
| main e dev separados | IMPLEMENTADO E VALIDADO: produção sem tests/tools; dev com prefixo 10.204.0.0/24, porta 18124, rede isolada e estado próprio |
| Home Assistant no Fedora | IMPLEMENTADO E VALIDADO: imagem oficial por digest, rootless, 2 CPUs/2 GiB e publicação apenas em localhost:18123 |
| Editores da UI | IMPLEMENTADO E VALIDADO na configuração: automations.yaml, scripts.yaml e scenes.yaml privados; validação nativa check_config e HTTP depois do reinício |
| Preservação | Configuração anterior comparada à fonte revista; backup privado antes da migração; morada, autenticação e armazenamento UI preservados |
| Serviço | IMPLEMENTADO E VALIDADO em sessão: home-assistant.service enabled/active, adoção do container existente e doctor saudável |
| Arranque sem login/reboot | IMPLEMENTADO MAS NÃO VALIDADO: depende da VPN e do linger existente; não foi feito reboot nem alterada a suspensão |
| CI e releases | IMPLEMENTADO E VALIDADO: CI real em main/dev; v0.1.0 e v0.1.1 criadas pela pipeline, com fontes e checksum |
| Promoção por PR | IMPLEMENTADO E VALIDADO: a pipeline criou a PR #2; merge realizado após autorização explícita do utilizador, sem auto-merge |
| Deploy local | IMPLEMENTADO E VALIDADO: v0.1.1 aplicada a partir da release publicada, com backup, validação YAML sem rede, checkout imutável e reinício saudável; falhas de recuperação ensaiadas em temporários, sem injeção de falhas de imagem na produção |
| Proteção de main no servidor | BLOQUEADO POR CONFIGURAÇÃO EXTERNA: GitHub HTTP 403 exige Pro para esta funcionalidade num repositório privado; não houve mudança de visibilidade ou contratação |
| Dispositivos, callbacks e descoberta LAN | IMPLEMENTADO MAS NÃO VALIDADO: saída LAN permitida; faltam modelos e ensaios reais |
| Matter/Thread/Zigbee | BLOQUEADO POR HARDWARE/CONFIGURAÇÃO EXTERNA: controladores, rádios/border router e multicast/IPv6 ainda por validar |

A versão inicial não altera router, firewall, rotas, VPN, credenciais, suspensão
ou outros containers. As hashes das rotas e regras IPv4/IPv6 ficaram iguais na
migração da aplicação; a API sem autenticação devolveu 401, HTTP devolveu 200,
o container manteve no-new-privileges e Privileged=false, e Tailscale observou
BackendState=Running/Self.Online=true. Isto não é um teste completo de fugas,
kill switch, conectividade de todos os pares ou serviços LAN.

## Aplicação e recuperação

A unidade foi aplicada apenas por seleção exata do gestor HOME, com journal em
local state, seguida de daemon-reload e enable --now. A supervisão usa o mesmo
container e lock do projeto, sem criar um segundo runtime. O guard de arranque
exige a observação da rota Proton IPv4 e VPN/bloqueio IPv6.

Rollback: desativar/parar a unidade, rever o histórico HOME e simular/aplicar o
rollback do journal exato, seguido de daemon-reload. Os dados privados da casa
ficam no projeto. Para continuar manualmente, usar home service start --execute.
Antes de backup/restauro, parar o gestor para impedir reinício concorrente.
Não reverter a imagem sobre uma base de dados migrada sem o backup compatível.

O README/CONTRIBUTING do workload documentam editores, localização, manutenção,
promoção e recuperação. Esta estação tem de permanecer ligada e acordada para
executar automações. Nenhuma compra é necessária para começar a organizar
divisões, auxiliares e lógica; integrações físicas serão validadas por modelo.

## Testes desta integração

`python3 scripts/check.py`, Ruff dos Python alterados e a suite completa passaram:
2070 testes, com 28 testes opcionais ignorados. A release inicial passou a suite
do projeto com 27 testes; a correção de recuperação na v0.1.1 acrescenta um teste
(28). A CI de promoção criou a PR #2 e validou o candidato; o merge foi autorizado
explicitamente antes de executar. O arquivo da release inicial foi descarregado,
o SHA-256 foi confirmado e a lista de membros não contém dados privados, tests
ou tools. Gitleaks verificou o histórico público do projeto sem encontrar fugas.

Depois do deploy real da v0.1.1, o journal privado confirmou HTTP saudável,
autenticação exigida (401 sem credenciais), unidade ativa, rotas/regras IPv4/IPv6
inalteradas, os mesmos containers em execução e Tailscale Running/Online. A imagem,
rede e recursos permaneceram iguais à v0.1.0. A evidência de uma eventual tentativa
falhada com outra imagem fica marcada como não restaurável; só o backup válido
anterior é usado na recuperação. O reboot e os equipamentos físicos continuam
fora do âmbito de validação desta sessão.
