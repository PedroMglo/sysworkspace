# ADR 0019 — Autostart privado KeePassXC com criação inicial

Estado: aceite; 21-10-2026. Migração no Git, sem alteração do autostart ativo.

## Contexto e decisão

O autostart local KeePassXC contém uma escolha privada de base de dados, já
documentada em WORKSTATION. capture=false impede a sua publicação, mas o contrato
replace ainda permitiria que apply HOME completo removesse essa escolha.
Uma fonte genérica e um override privado existente têm responsabilidades diferentes.

Conservar replace e pedir revisão manual em cada restauro manteria esse risco.
Criar um merge de argumentos Exec exigiria interpretar desktop-entry quoting e
opções de lançamento sem necessidade. Usa-se o create-only já existente: mover a
fonte, sem mudar bytes, para domains/security/seeds/autostart/ e atualizar files.json.
Não se introduz um novo gestor ou formato.

O Git define apenas o bootstrap genérico para um alvo ausente. O utilizador local
e as preferências autostart KeePassXC conservam o ficheiro regular existente,
incluindo conteúdo e modo. Não capturar, reconciliar Exec/Hidden/seleções, descobrir
cofres ou lançar a aplicação. Links/tipos especiais são recusados sem seguir destinos.
O catálogo mostra DYNAMIC/create-only, fonte e escritor externo; isso não classifica
o conteúdo privado como publicável nem prova política de ativação.

## Consulta, migração e recuperação

O parser de intenções autostart recusa seeds: o Exec genérico não é a política do
input privado existente. A observação da unidade gerada permanece consultável,
mas a revisão da sua política efetiva fica aberta. Uma revisão administrativa do
bootstrap não prova geração, seleção, execução ou desbloqueio do cofre.

O destino Linux não muda. Não se move nem reescreve o ficheiro ativo. A fixture de
políticas guarda contratos antes/depois e hashes iguais, sem alterar a baseline.
Os journals/locks e os alvos literais legados permanecem. Em HOME novo, o backup
regista criação e permite rollback se o ficheiro não mudou; uma escolha privada
posterior bloqueia esse rollback por defeito. Nunca usar force para a descartar.

O drift verifica apenas presença de ficheiro regular. Não relata diferenças de
conteúdo/modo como drift permanente desta fonte. Editar a fonte altera apenas
novas instalações; alterações num ficheiro existente exigem decisão local explícita.
Os ficheiros de preferências INI e drop-ins systemd mantêm os seus contratos.

Fixtures isoladas cobrem criação, preservação, captura, idempotência, rollback,
conflito, links/FIFO e catálogo sem falsa intenção. O plano nativo apenas confirma
PRESERVE/zero alterações e hash inalterado; não testa login, tray ou autenticação.
[Operação](../WORKSTATION.md#keepassxc-e-autenticação),
[recuperação](../RECOVERY.md), [contrato bootstrap](0006-application-output-seeds.md).
