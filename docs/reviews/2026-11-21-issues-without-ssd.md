# Remediação possível sem SSD — 21-11-2026

## Aplicado e preparado

- #37/#41: exportador netmap e unidade atualizados pelo gestor system, só dois
  destinos e daemon-reload. Journal /var/backups/fedora-hyprland/20261121-114508-hzvrxx3n.
  Reexecução do gestor não alterou ficheiros. Nova produção terminou com sucesso;
  diretório root:pmglo 0750 e ficheiros 0640. Sem escrita de firewall/VPN.
  Testes de falha de default-zone, active-zones, zona individual, policies e
  direct propagam rc=1; sucesso conserva rc=0 e formato. Stderr também protegido.
- #39: novo health pontual, sem unidade/alerta recorrente, diagnostica auto-restart,
  falha/dependência e fontes indisponíveis. Oneshot inativo não prova backup.
  Resumos dos produtores são explícitos; a ingestão de recibos reais continua
  pendente. A observação user mostrou pif-stream-worker em auto-restart e falhas
  pdkp-recovery/postgres-ops, separadas do estado dos timers.
- #42: candidatos separados de graphifyy/semgrep/detect-secrets/pip-audit e catt,
  com cópias anteriores privadas em ~/.local/state/sysworkspace/tool-review-20261121.
  Atualização ativa feita pelos gestores uv/pipx, usando os artefactos já testados
  no cache após uma falha DNS. Graphify 0.9.114 removeu Pillow desse ambiente;
  semgrep passou a 1.186.0 e catt a 0.13.3. As outras versões de aplicações
  mantiveram-se, com atualização de transitivas. Inventário público de sete
  ambientes em domains/development/global-tools-20261121.json.
  Auditoria pip-audit dos seis pares corrigidos selecionados: sem advisories
  conhecidos; certifi 2026.10.19 de Fabric também sem avisos na consulta.
  Isto não equivale a um scan limpo de todas as dependências transitivas.
  Testes: Graphify path com grafo sintético, Semgrep regra local/finding benigno,
  detect-secrets scan benigno, pip-audit audit e catt --version. Não foi testado
  controlo de um Chromecast real. As skills Graphify existentes sinalizam versão
  anterior; a sua atualização não foi feita automaticamente.
- #45: preservado o delta anterior de /tmp numa worktree durável no NVMe,
  local/worktrees/optional-ssd-cache, com script/testes/documentação. Sem nova
  migração de dados externos. Perfis/modelos continuam a exigir o SSD.

Os ambientes originais de ferramentas foram copiados com permissões privadas,
sem publicar recibos ou credenciais. Para rollback: parar a ferramenta, preservar
separadamente o ambiente atual e repor o ambiente anterior no caminho original
com o seu gestor; os entrypoints e recibos têm de corresponder. Não executar
scripts copiados que ainda apontem ao caminho candidato como se fossem instalados.
O inventário Git não contém os venvs nem garante reinstalação offline por si só.

## Pendências preservadas

| Issue | Limite para conclusão |
| --- | --- |
| #29 | Matriz física confirmada; VM e cópia independente ainda por provar. |
| #31 | LUKS exige segunda cópia validada, disco de ensaio e aprovação da migração; não converter o NVMe nesta sessão. |
| #32 | Secure Boot/NVIDIA exigem ensaio local de boot/retorno e media de recuperação; não alterar firmware/MOK remotamente. |
| #33 | Isolamento de agentes exige perfil/conta piloto com testes GPU/build e credenciais-canário; não remover o grupo Docker da sessão operacional. |
| #34 | SSD ausente; o produtor PostgreSQL gere recibos/reprocessamento e restauro. Sucesso local não é offsite. |
| #35 | Recovery falha e já tem OnFailure para alerta; preservar a recusa de integridade e resolver no projeto Knowledge, sem ignorar a pré-condição. |
| #36 | Falta prova de assinatura dos RPM representativos e cadeia do fornecedor; não ativar checks que possam bloquear updates sem ensaio. |
| #38 | Regras auditd exigem medição de volume/eventos e rollback em VM antes da ativação; não carregar regras amplas na estação. |
| #39 | Diagnóstico implementado; integração automática de recibos e orçamento de notificações não implementados. |
| #40 | Permissões Obsidian confirmadas; revogar SSH/HOME requer teste do fluxo Git/notas/backup. Nenhum override aplicado sem prova funcional. |
| #43/#44 | Imagens e bases/configurações pertencem aos projetos; exigem cópia consistente, scan por digest e ensaio de migração/retorno. Não migrar dados em produção para satisfazer o issue. |
| #45 | Conciliação de configurações e dados externos quando o SSD regressar. |

A suite completa inicial encontrou quatro falhas: contrato de rede alterado sem
registo funcional e duas fixtures HOME desatualizadas perante fontes já
commitadas (incluindo o teste de exportação Git que as reproduz). Os contratos
foram revistos explicitamente, preservando os hashes históricos. Os testes
dirigidos passaram após a correção; o gate de push repete a suite completa.

## Publicação

O utilizador autorizou publicar todo o trabalho local do sysworkspace. Alterações
concorrentes foram copiadas para branches preserve/worktree-20261121/* sem mudar
o índice dos originais. Essas branches são preservação para revisão, não prova
de deployment ou merge. Branches locais divergentes devem ser publicadas sob
referências de preservação, sem force push nem merge automático. Caches, perfis
autenticados, segredos e backups privados permanecem locais e fora desse âmbito.
