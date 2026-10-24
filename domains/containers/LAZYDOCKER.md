# Lazydocker: cliente manual dos runtimes

Lazydocker é uma interface para consultar e operar runtimes de containers. A
entrada global HOME/.local/bin/lazydocker coincidiu em tamanho/SHA256 com o membro
regular da release pública 0.25.2, em 24-10-2026. O arquivo também foi conferido
com o digest publicado pela API GitHub; leu-se um único membro sem extração no
filesystem ou execução. Isso não prova instalador, assinatura, configuração ou
operações da TUI na estação. Não se contactaram daemons, containers ou projetos.

## Fontes e consulta

```sh
sysworkspace inspect lazydocker-native --json
sysworkspace inspect binary:lazydocker --json
sysworkspace paths lazydocker-native --json
sysworkspace prepare lazydocker-native --artifact /caminho/lazydocker.tar.gz --json
sysworkspace prepare lazydocker-native --artifact /caminho/lazydocker.tar.gz
```

recipes/lazydocker-release.json fixa o arquivo tar.gz e o membro regular exato.
capture-policy.json conserva a decisão manual da entrada; a política local
lazydocker continua em development-local-state, sem outra cópia de preferências.
A nova aplicação/vista chama-se lazydocker-native para preservar inspect lazydocker,
que já resolvia o recurso-nome. Não se acrescentaram pacotes, targets ou fontes
de workloads.

prepare --json é só um preview de comandos. A revisão real recebe um arquivo
fornecido explicitamente, verifica uma cópia privada e lê o membro com GNU tar/gzip
num Bubblewrap sem rede, HOME, sockets ou dispositivos da estação. Mantém os
limites existentes de tempo/CPU/memória/saída e recusa arquivo/membro alterados,
ausentes, duplicados, links, paths não canónicos ou formatos fora da lista revista.
Não extrai no filesystem nem executa o programa; --write e outro target-home são
recusados. A receita não gere runtime, conta, daemon, Compose, imagens ou volumes.
O grupo de políticas locais é uma referência consultiva limitada ao namespace
lazydocker, sem ampliar membros de aplicação. Sem observação de uma entrada,
a consulta do nome permanece unknown e não ganha um path ou provider inventado.

## Alterar, validar e recuperar

Para rever o programa global, conferir candidato/compatibilidade/licença no
[projeto oficial](https://github.com/jesseduffield/lazydocker/releases), atualizar
a receita e preparar o arquivo. A referência não é uma versão desejada nem atribui
provider ao nome; uma atualização legítima não é drift permanente por si só.
Não iniciar a TUI ou pedir logs aos runtimes como diagnóstico de instalação.

Antes de substituir o programa, identificar consumidores, rever o plano e guardar
backup privado verificável com os atributos anteriores. Não há instalador ou
rollback automático nesta receita. Recuperar só uma versão coerente a partir
do artefacto/backup revisto, sem executar scripts recuperados como inventário.
Os journals HOME/system não guardam a instalação manual ou os efeitos da TUI.

Configuração local, templates/comandos e overrides de diretório ficam sob a
[política existente](../development/GLOBAL-TOOL-STATE.md#go-matplotlib-jadx-e-lazydocker--23-10-2026).
Alterações podem operar workloads: usar o projeto e os seus planos/recuperação,
sem transferir essa gestão para sysworkspace. O runtime global tem
[contrato próprio](HOST.md); recuperar o cliente não recupera containers/dados.
