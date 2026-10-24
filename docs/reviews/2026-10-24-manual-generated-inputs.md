# Inputs gerados: fstab manual e bootstrap privado — 24-10-2026

Esta etapa revê sete outputs derivados de fstab e o bootstrap privado do
KeePassXC. Não declara montagens, ativação ou valores privados, nem altera
configurações da estação. A fila passa de 48 para 40 registos reportados:
quatro pacotes, onze unidades, 24 nomes executáveis e a configuração Coucou
explicitamente excluída; ficam 39 para triagem. A contagem não mede conclusão
da missão ou reconstrução integral da máquina.

## Fonte única e responsabilidade

generated_inputs/fstab em manifests/capture-policy.json define uma decisão
administrativa manual-native/preserve-local. O adaptador exige metadados system
completos, frescos na captura, SourcePath=/etc/fstab e um único generator
documentado com associação RPM. Essa associação não torna o RPM dono dos
valores de fstab. Um destino declarativo lexical /etc/fstab impede a delegação
manual. [Alteração e recuperação](../../domains/storage/RECOVERY.md#preservação-administrativa-do-input--24-10-2026).

O input público do catálogo expõe input_preservation_policy; as sete saídas
expõem generated_input_preservation_review. Os recursos conservam classificação,
gestor exterior, ausência de desired mounts e relações anteriores. Dispositivos,
volumes, parâmetros, aliases físicos, presença/conteúdo atuais e efeitos de
boot/mount não foram certificados. Numa instalação nova preserva-se a base
adequada do instalador e revêm-se os requisitos adicionais; não se reinstalam
UUIDs ou binds de outra máquina a partir de uma observação.

Para o KeePassXC não há nova lista de políticas: o adaptador deriva o contrato
create-only, capture=false e application_writer já existente em files.json.
manage cria apenas um input ausente; um ficheiro existente conserva autoridade
local. A [revisão privada](../../domains/security/KEEPASSXC.md) não lê nem publica
conteúdo, seleção de cofres/YubiKey, identidade ou intenção atual de arranque.
A revisão literal continua incompleta e activation.declared permanece sem um
pedido novo. A recuperação cobre apenas a criação própria registada, protegendo
edições posteriores; não oferece um backup de conteúdo preexistente não capturado.

## Arquitetura e compatibilidade

generated_input_policy centraliza a validação dos tipos opcionais de decisão
e o reconhecimento dos metadados do generator, partilhados por captura e
catálogo. autostart_policy.preservation_policy conserva a API de consulta XDG
anterior. Um tipo novo requer adaptador e testes, sem impor um gestor comum aos
inputs. O schema das observações, IDs, relações, fontes desejadas, journals e
locks não mudam. A reprojeção elimina flags derivadas antigas quando a evidência
ou o contrato deixam de permitir a decisão. Reverter código e política em
conjunto reabre a revisão; não reverte montagens ou o ficheiro privado da conta.

Há 19 preservações administrativas de inputs: onze vendor XDG, sete fstab e um
bootstrap privado. O catálogo conserva 2467 recursos/2204 relações; as 62 decisões
de pacotes, 28 writers declarados de executáveis e onze revisões de autoridades
de unidades mantêm os seus âmbitos. Um cenário sintético de storage já provado
continua separado dos discos e dados nativos; não foi repetido sem alterações
ao gestor privilegiado ou ao respetivo payload.

## Validação

A árvore e08c8db4af91531e973a642daec155b3745c3d32 passou:

- 38 testes dirigidos: 19 de unidades geradas, sete do autostart privado, seis
  do novo contrato e seis da preservação vendor. Uma expectativa anterior de
  fila fstab foi atualizada para exigir a decisão manual explícita, preservando
  os checks de ausência de adoção, gestor, classificação e relações.
- Suite nativa: 1660 testes em 152,560 s, sem dispensas; Fedora isolado:
  1660 testes em 109,053 s, com as 30 dispensas próprias desse ambiente.
- check.py, Ruff, política de segurança, Gitleaks do índice/histórico, Bandit,
  Actionlint, Zizmor e ShellCheck, pelos validadores existentes.
- Benchmark: restauro mediano 2,3927 s e diff mediano 0,0641 s; limites mantidos.
- 1125 caminhos locais em links Markdown existentes; não é validação de anchors
  ou URLs externas. A CLI global, executada de /tmp com o repositório explícito,
  apresentou as duas decisões sem consultas --live ou abertura dos inputs.

Os relatórios privados manual-generated-inputs-* ficam em local/. Depois da
árvore testada acrescentaram-se apenas este relatório e a entrada de validação.
Não houve apply, mount/umount, reload, execução de generator ou alterações
persistentes no anfitrião. P1/P2, decisão PAM, remoção LinuxToys adiada e entrega
continuam pendentes. Commits/push continuam suspensos e HEAD permanece 9d9808c.
