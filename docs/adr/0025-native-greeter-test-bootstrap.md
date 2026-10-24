# ADR 0025 — Bootstrap isolado da stack real do greeter

Estado: decisão aceite; bootstrap e ficheiros/consumidores provados, 24-10-2026.
Autenticação de utilizador e fatores físicos conservam validação própria.

## Contexto e evidência

Na decisão inicial, a prova de ficheiros/ações cobria onze grupos system e
faltavam seis ficheiros do grupo session e a respetiva integração. Copiar esses ficheiros ou usar
somente unidades sintéticas não comprova a stack gráfica real. Os outros cenários
usam uma imagem Fedora Cloud assinada/fixada, sem GPU ou input partilhados.

Os cabeçalhos públicos instalados identificam greetd 0.10.3-6 Fedora, GDM
50.3-1 Fedora, dms-greeter 2.0.0-1 do COPR avengemedia/danklinux e Hyprland
0.56.2-3 do COPR lionheartp/Hyprland. Isto não atribui instalador histórico.
O [upstream do greeter](https://github.com/duxlabs-dev/dux-greeter) documenta
greetd, Quickshell e compositor; as três fontes de repositório já existem no
domínio packages. Não se modifica o projeto Coucou nem se captura a sua sessão.

Um plano DNF num contentor rootless, sem mounts e sem instalação, encontrou a
stack real. Fixar os 427 NEVRAs da imagem revelou incompatibilidade concreta:
Hyprland exige GLIBCXX_3.4.36, ausente na libstdc++ 16.0.1-0.10 da base. A solução
não é desligar verificações, usar skip-broken ou trocar por outro compositor para
obter um teste verde. A biblioteca 16.2.1-2 foi selecionada como candidata explícita;
o solver seguinte conseguiu conservar os outros 426 NEVRAs. Foram preparados
373 pacotes novos, essa substituição e o RPM anterior, com assinaturas verificadas.
Lua precisou de download explícito: já existia no contentor solver, mas a base
Cloud só tinha lua-libs. A verificação offline dentro do guest continua necessária
para detetar outras dependências eventualmente mascaradas pelo contentor.

## Decisão

- Usar GPU 2D, teclado e rato exclusivamente emulados na VM. Sem GL/virgl,
  rendernode, VFIO ou input do anfitrião; renderização software dentro do guest.
  A sonda graphics-probe verifica DRM, VT e input antes do ensaio da sessão.
- Ensaiar os pacotes reais, respetivas chaves públicas fixadas e fontes existentes.
  Não promover o conjunto de pré-requisitos de teste a requisitos novos da máquina.
  O DNF continua responsável pela resolução e transação; não criar um solver próprio.
- Conservar a proteção de baseline dos bundles existentes. Se a stack real exigir
  substituição de biblioteca, o bootstrap específico da sessão deve aceitar só
  pares before/after explícitos, verificados e testados no guest. Preparar também
  o RPM anterior antes da primeira escrita e comprovar recuperação do inventário.
  Nenhuma substituição fica autorizada no Fedora ativo por esta decisão.
- Fixar bytes/cabeçalhos/assinaturas de cada artefacto e limitar confiança COPR
  ao teste. Registar e recuperar qualquer confiança acrescentada ao guest. Não
  importar chaves no anfitrião nem usar o keyring pessoal do utilizador.
- Manter planos, exclusão mútua, ficheiros/journals e rollback dos gestores de
  produção. Testar a troca de display-manager sem interromper a sessão existente,
  a recuperação e o helper restore-gdm numa VM, com identidades sintéticas.

## Alternativas

Só parser/unidades sintéticas: útil como controlo, insuficiente para fechar a
integração gráfica. Imagem inteira atualizada sem versões fixadas: mistura
alterações desnecessárias e enfraquece atribuição/recuperação. Instalação na estação:
expõe o login real e não pertence ao âmbito autorizado desta validação.

## Aceitação e limites

A sonda de dispositivos não comprova frontend ou autenticação. A prova session
exige publicação dos seis ficheiros, consumidores reais, idempotência, segunda
inicialização, recuperação de configuração/ativação e de operação interrompida,
mais recuperação dos pré-requisitos específicos. Falhas ou pacotes indisponíveis
ficam explícitos; não se declaram equivalentes a sucesso com mocks.

Identidades, password/fatores e dados reais permanecem separados. Capturas de
ecrã, credenciais sintéticas e relatórios ficam privados. Login físico/YubiKey,
GPU ASUS/AMD/NVIDIA, suspensão e a sessão pessoal não são certificados por uma VM.

## Estado de implementação

graphics-probe passou com DRM/VT/input virtuais e Enforcing. O preparador
vm_session_packages.py e session-packages.json validam 375 artefactos, incluindo
a reposição, e os dois certificados COPR com confiança RPM temporária. Esse
preparador não instala pacotes. O cenário session-bootstrap acrescenta o ensaio
offline por DNF --store/replay, com checkpoint anterior à importação de chaves,
par C++ explícito e recuperação após remoção interrompida. A prova nativa deste
bootstrap passou em dois boots, Enforcing, com reposição do inventário e da
confiança e carregamento --version do compositor como a conta de teste.
O cenário session passou depois os seis ficheiros e consumidores reais em três
boots, com GDM ativo preservado, IPC/superfície do greeter, restore-gdm,
rollback/recover após alias interrompido e recuperação dos pré-requisitos.
[Resultados e limites da sessão](../VALIDATION.md#seis-ficheiros-de-sessão-e-greeter-nativo--24-10-2026).
[Resultados e limites](../VALIDATION.md#bootstrap-real-do-greeter-e-recuperação--23-10-2026).

As tentativas iniciais revelaram duas diferenças concretas da imagem: o RPM
expõe também as chaves como cabeçalhos virtuais gpg-pubkey, e o DNF 5.4.1.0
não copiou os RPMs locais para packages/ do plano. O bootstrap passa a comparar
os pacotes reais e o conjunto completo de fingerprints separadamente; ambos
continuam sujeitos a recuperação. Prepara também packages/ com hardlinks dos
snapshots privados root, recusando substituições e verificando os bytes antes
do replay. Não altera o JSON produzido pelo DNF nem ignora divergências no replay.
O [contrato nativo --store](https://dnf5.readthedocs.io/en/latest/commands/install.8.html)
e o [replay estrito](https://dnf5.readthedocs.io/en/latest/commands/replay.8.html)
continuam responsáveis pela transação.
