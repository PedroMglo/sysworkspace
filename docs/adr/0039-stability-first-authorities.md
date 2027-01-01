# 0039 — Autoridades e provas de manutenção da estação

Estado: proposta para revisão em #107, com base em #97, #98 e #99.

## Autoridade por operação

| Âmbito | Autoridade e prova |
|---|---|
| Intenção | Manifestos e fontes em Git, com perfil HOME e grupos system explícitos. Inventário e drift conservam a proveniência do que foi observado. |
| Configuração HOME e system | `manage.py` e `system.py` / `system_root.py` têm os writers, locks, pré-condições, journals e recuperação seletiva. Os formatos e caminhos em uso continuam disponíveis, incluindo a resolução de operações interrompidas. |
| RPM | DNF é o resolvedor e executor. Preparação, revisão, tokens de seleção, locks nativos e journals existentes protegem o âmbito de instalação já suportado. Um update integral requer o contrato de candidato em #100. |
| Flatpak e ferramentas da conta | Scope, versões e proveniência vêm dos gestores nativos. Cada gestor conserva a decisão sobre o seu rollback e os seus metadados. |
| Boot | BLS/GRUB, kernel-install, initramfs e EFI mantêm os seus procedimentos em `domains/system/BOOT.md`. A sonda de ficheiros informa o operador sobre o que conseguiu ler. |
| Dados e backups | Cada produtor é autoridade do seu backup, restauração e credenciais. O SysWorkspace pode consumir um recibo revisto com a idade, âmbito e prova de restore. |
| Outros gestores e consumidores | Coucou, SentinelX e gestores do Mesh mantêm os seus próprios contratos. CLI, TUI e consumidores leem as mesmas observações. Contabo só pode acrescentar um perfil e capacidades próprias numa entrega separada. |

Hoje, a CLI coordena sondas e apresenta um preflight. Os gestores já executam
operações delimitadas e produzem journals próprios. O desenho usa essas mesmas
interfaces para rever um plano, obter autorização para a seleção exata, executar
pelo gestor responsável, verificar o resultado e recuperar pelo journal da
camada afetada. O operador consegue começar por TTY, sem rede e sem uma sessão gráfica.
Recuperação após perda do disco depende de material independente previamente
ensaiado. Elementos que pertencem a outra camada são encaminhados ao owner.

## Estado e transições

- **Observado.** Registo datado do host, perfil, boot e versões com resultados
  por sonda. Ferramenta ausente, permissões insuficientes e formato desconhecido
  ficam explícitos. Um finding confirmado permanece visível em relatório parcial.
- **Candidato.** Intenção revista ligada ao estado de partida e à seleção nativa
  exata. Artefactos, origens e dependências do plano fixam a sua identidade.
  Alteração de input, drift relevante ou transação concorrente exige nova revisão.
- **Qualificado.** O mesmo candidato tem recibos de testes aplicáveis em CI,
  ambiente Fedora isolado e hardware quando o risco o exige, além de uma via
  de retorno provada para o âmbito afetado. A autorização nativa do operador vem
  antes da aplicação.
- **Ativo.** A observação pós-aplicação confirma que a seleção revista está
  efetivamente em uso no âmbito afetado. Ligar a observação aos journals e,
  quando o plano o requer, ao boot em que a seleção ficou ativa. Um gestor pode
  concluir a instalação de um kernel enquanto continua em execução o kernel
  anterior. As provas de funcionamento vêm a seguir.
- **Last-known-good.** A geração ativa passou nas verificações aplicáveis
  de arranque, login e funcionamento, com recibos recuperáveis e confirmação
  explícita. Conservar a referência anterior durante aplicação, validação,
  falha ou recuperação incompleta. Promoção só após a associação de todas
  as provas à geração que está efetivamente em uso.

O resultado da operação fica no journal do gestor. Se a operação falhar ou
for interrompida, conservar a seleção pretendida e registar o que se conseguiu
observar de cada camada. Perante efeitos parciais ou dados insuficientes, o
estado ativo fica desconhecido no âmbito afetado. Registar retorno concluído
apenas quando a observação confirmar o conjunto anterior e as verificações
exigidas para a recuperação. Em todos estes casos, a referência last-known-good
continua disponível para revisão e recuperação.

O recibo local de uma geração referencia commit, perfil, identidade do plano,
estado observado por gestor, boot/versões, testes e os meios de retorno aplicáveis.
O conteúdo privado fica em estado local protegido e nas cópias independentes
autorizadas. Git conserva as fontes e o protocolo. A decisão de retenção tem de
preservar o candidato em curso, o last-known-good e os recursos necessários aos
journals incompletos. #99 valida o layout e a custódia reais antes de o
lifecycle #103 introduzir persistência nova.

## Recuperação que o gate deve exigir

| Camada afetada | Evidência pedida antes de arriscar a geração em uso |
|---|---|
| HOME e system | Journal legível, cópia anterior e retorno seletivo com modos, owners ou atributos aplicáveis. Ensaio de interrupção e confirmação de preservação dos dados fora da seleção. |
| RPM, Flatpak e ferramentas | Disponibilidade do conjunto anterior e prova de retorno por gestor. A história do DNF ajuda a identificar a seleção. A prova inclui efeitos relevantes em configuração e dados, além da lista de versões. |
| Root, boot e ESP | Inventário de subvolumes e montagens, entrada anterior utilizável, cópia independente e acesso de emergência por TTY/media Live. Um snapshot Btrfs só cobre o filesystem/subvolume correspondente. |
| Dados, credenciais e recuperação Git | Material guardado fora do disco a recuperar, acesso autorizado, prova de restauro de uma amostra isolada e teste do procedimento com rede indisponível. RPO e RTO medidos por classe e revistos pelo operador. |

Os cenários `home-recovery` e `bootloader-recovery` existentes verificam
partes dessas provas em VM (#102). #99 regista o âmbito de cada cópia
independente, incluindo o restauro isolado de uma amostra de boot/EFI. Ainda
é necessário demonstrar o acesso físico de emergência, o retorno ao conjunto
anterior e os ciclos reais autorizados previstos no #97.

## Referências normativas

| Assunto | Referência |
|---|---|
| Missão e sequência de entrega | [STABILITY](../STABILITY.md) e #97 |
| Escopo do repositório, segurança e contribuições | [AGENTS](../../AGENTS.md), com orientação de entrada no [README](../../README.md) |
| Saída JSON e compatibilidade de consumidores | [MACHINE-CONTRACT](../MACHINE-CONTRACT.md) e #80 |
| Procedimentos atuais de manutenção, retorno e recuperação | [MAINTENANCE](../MAINTENANCE.md), [RECOVERY](../RECOVERY.md), [RESTORE](../RESTORE.md) e [BOOT](../../domains/system/BOOT.md) |

As avaliações datadas e os antigos planos de entrega documentam decisões e
provas do seu âmbito original. A consolidação do percurso operacional e dos
links de entrada é feita em #104 após a qualificação.

## Implementação mínima

1. Preservar a saída JSON de leitura, com adições compatíveis descritas em
   [MACHINE-CONTRACT](../MACHINE-CONTRACT.md). Medir e corrigir lacunas no baseline.
2. Qualificar as vias de retorno nativas e as fronteiras de serviço. #82 trata a
   retirada de resíduos por recurso, com recuperação e autorização do owner.
3. Implementar apenas o candidato exato e as transições necessárias nos gates
   #100–#103, com a matriz #101/#102. Reutilizar os executores existentes.
4. Consolidar a operação em [STABILITY](../STABILITY.md),
   [MAINTENANCE](../MAINTENANCE.md), [RECOVERY](../RECOVERY.md) e
   [RESTORE](../RESTORE.md). Os relatórios datados documentam provas históricas.

Compatibilidade de operações segue as ADRs 0009/0010 e 0033–0037. Qualquer
migração de formato ou caminho exige leitura do estado anterior, exclusão
mútua e recuperação com as versões ainda suportadas.
