# Guardas de hotplug/encerramento — proposta

**Ensaio local autorizado e instalado.** Ambos os candidatos foram compilados
como RPM em Fedora isolado e os cinco subpacotes foram instalados/verificados.
A nova sessão normal carregou os RPMs corrigidos; falta o ensaio físico
controlado da dock e avaliação da intermitência. O
[diagnóstico](../../../../docs/reviews/2026-10-25-dock-session-vpn.md) distingue o
crash original, a falha posterior, a dock e a perda de Internet.

`source.json` fixa os ficheiros públicos completos nas versões observadas e os
hashes dos patches. Não substitui a origem COPR/pacotes do manifesto nem
representa intenção de bloquear versões da estação.

- Hyprland 0.56.2: guarda local mínima para monitor sem workspace ativo. Não é
  a refatoração #16140 e requer validação do compositor completo.
- Aquamarine 0.15.1: mesma guarda de conector nulo da correção upstream
  `fc77bd58a2c9ef6d0760a7c9c3b7b6670f956f28`, limitada ao encerramento.

`tests/test_hotplug_guards.py` usa só funções selecionadas das fontes originais
em `tests/fixtures/hotplug-guards/`, aplica os patches reais e compila com C++/
UBSan em diretórios temporários. Não precisa de DRM, Wayland ou credenciais.
Os binários desativam core dumps; os traps anteriores são sintéticos e esperados.
Licenças originais em `LICENSE.hyprland` e `LICENSE.aquamarine`.

```sh
PYTHONPATH=tests:scripts python3 -m unittest test_hotplug_guards
```

Os testes de funções não validam build completo, ABI/plugins, empacotamento,
hotplug físico ou VPN; o diagnóstico regista as verificações adicionais reais. Não instalar fragmentos como bibliotecas/plugins nem copiar para `/usr`.

## Preparar e compilar, sem instalar

Foram recuperados os SRPMs assinados dos builds COPR originais, incluindo a
spec e o patch Fedora existentes. Os hashes e a chave pública estão em
`source.json`. Não utilizar a spec atual de hyprland-git como substituto do
empacotamento da versão estável instalada.

O preparador começa por mostrar o plano, sem rede ou escrita:

```sh
python3 domains/desktop/recipes/hotplug-guards/prepare-build.py
python3 domains/desktop/recipes/hotplug-guards/prepare-build.py --execute
```

O segundo comando prepara apenas entradas públicas em `local/`, num contexto
cujo nome contém o hash da receita. Não substitui ficheiros divergentes ou
symlinks. Os redirects HTTPS limitam-se às três origens observadas da CDN COPR;
URLs temporários assinados não são gravados ou mostrados. O conteúdo final tem
de corresponder ao hash fixado. A verificação OpenPGP ocorre na imagem isolada.

Copiar o caminho absoluto do contexto mostrado pelo preparador para a variável
abaixo. O exemplo compila Aquamarine; para Hyprland usar `PACKAGE=hyprland` e
um nome de imagem correspondente. Executar as duas fases sequencialmente:

```sh
hotplug_context=/caminho/absoluto/mostrado/pelo/preparador
podman build --pull=never --cpu-period=100000 --cpu-quota=200000 --memory=6g \
  --target dependencies --build-arg PACKAGE=aquamarine \
  -t localhost/sysworkspace-hotplug-aquamarine:deps "$hotplug_context"
podman build --pull=never --network=none --cpu-period=100000 --cpu-quota=200000 --memory=6g \
  --target compiled --build-arg PACKAGE=aquamarine \
  -t localhost/sysworkspace-hotplug-aquamarine:candidate "$hotplug_context"
```

O digest da imagem Fedora 44 está fixado no Containerfile. `--pull=never` exige
que essa imagem já esteja disponível; numa estação nova, obter explicitamente
o digest indicado antes do build. A fase de dependências usa repositórios
assinados apenas dentro da imagem, com a chave COPR fixada e sem alternativas
`-git`. A compilação seguinte não tem rede; não permitir downloads implícitos
do CMake como alternativa a uma dependência em falta. Não mudar estas opções
para fazer passar um build com inputs incompletos.

`build-rpms.py` recusa execução direta no anfitrião. Na imagem verifica hashes,
assinaturas e identidade dos SRPMs, preserva o empacotamento, acrescenta a
guarda e uma release `sysworkspace1`, e executa rpmbuild com os controlos RPM
normais. `/out` contém RPMS, SRPMS, requisitos/scripts e a lista de versões do
ambiente. Não monta HOME, sockets Wayland, GPU, discos ou dados de workloads.

Os artefactos podem ser copiados de um container **não iniciado**, criado da
imagem candidata. Não os versionar; ficam no estado local de build. A limpeza
desses artefactos é separada e não remove workloads ou dados pessoais.

## Limites e adoção

O build Aquamarine observado preservou SONAME `libaquamarine.so.14` e os 1212
nomes exportados; os 66 requisitos RPM encontram providers na estação. Isto
não é uma prova completa de ABI semântica, execução com plugins ou estabilidade
da dock. O build usou versões do ambiente Fedora registadas nos artefactos;
repos futuros podem já não as fornecer, tal como nos restantes rebuilds RPM.

O conjunto exato dos cinco subpacotes passou a verificação nativa de
requisitos RPM contra a máquina, sem transação e numa raiz de leitura.
O payload Hyprland, a Aquamarine candidata e a biblioteca Hyprutils 0.14.2
verificada do anfitrião passaram a consulta de versão com resolução antecipada
de símbolos num container sem rede/GPU/HOME. O loader confirmou as bibliotecas
exatas. O build usou Hyprutils 0.14.3; estes controlos iniciais não provam ABI
semântica, plugins, desenho ou hotplug.

O preparador/build não assina nem instala os candidatos. Nesta máquina foram
assinadas cópias com uma chave dedicada aprovada e instaladas pelo procedimento
técnico do [plano](ADOPTION.md). Não desativar verificação de pacotes. Antes
de repetir uma adoção autorizada:
rever origem/confiança, obter os RPMs anteriores assinados, resolver o conjunto
exato de subpacotes e validar instalação/reversão num ambiente descartável.
Adoção na sessão ativa exige plano e autorização específicos, preservando os
gestores de pacotes e a recuperação. Um build bem-sucedido não autoriza restart,
mudança de driver ou reconciliação automática.


A instalação/reversão nativa também passou em Fedora descartável: cinco RPMs
originais assinados → cinco candidatas assinadas apenas com chave de teste
no container → cinco originais, sem rede, mantendo verificações de assinatura.
O inventário RPM completo e a integridade dos cinco pacotes foram recuperados.
Os builds originais continuam sem assinatura; esse teste não criou confiança
real nem aceitou uma sessão gráfica. A assinatura/confiança e instalação reais
posteriores estão no [plano de adoção](ADOPTION.md), com os limites pendentes.
