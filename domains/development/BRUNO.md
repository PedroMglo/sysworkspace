# Bruno: AppImage manual e estado dos projetos

Bruno é o cliente API identificado pelo AppImage selecionado da conta. O hash e
tamanho de HOME/.local/bin/bruno.AppImage coincidiram, em 24-10-2026, com o asset
x86_64 da release pública 3.5.1. Isso associa os bytes observados ao candidato;
não identifica instalador histórico, consumidores, assinatura ou segurança da
release. Não se executou ou montou o AppImage, leu userData ou abriu coleções.
Duas tentativas de download público terminaram com timeout; a disponibilidade
do download não ficou provada. A cópia nativa com o digest publicado pode ser
fornecida explicitamente ao leitor para conferir o candidato sem o executar.

## Fontes e consulta

```sh
sysworkspace inspect bruno --json
sysworkspace paths bruno --json
sysworkspace inspect binary:bruno.AppImage --json
sysworkspace prepare bruno --artifact /caminho/Bruno.AppImage --json
sysworkspace prepare bruno --artifact /caminho/Bruno.AppImage
```

recipes/bruno-appimage.json fixa a referência pública, versão, tamanho e SHA256
do candidato completo. A preservação da entrada manual vive em capture-policy.json;
a preservação do namespace privado bruno mantém a política existente em
applications.json. A vista bruno existente relaciona esses recursos, sem novos
pacotes ou targets HOME/system. O seletor bruno conserva a identidade anterior do componente.

prepare --json só mostra o comando, sem abrir o artefacto. Sem --json, o leitor
copia apenas o ficheiro fornecido para um temporário privado, verifica tamanho e
hash e remove a cópia; não interpreta ELF/AppImage, extrai, executa, descarrega
ou instala. Recusa tamanho/hash diferentes, symlink no input/pais e ficheiros
especiais. --write e outro target-home são recusados. Uma correspondência não
valida FUSE, bibliotecas, desktop launcher, permissões/SELinux do destino ou a
aplicação em execução.

A versão identifica um candidato de referência, sem se tornar estado desejado da cópia
global. Uma atualização legítima não é drift permanente só por diferir desse
candidato. Inspecionar metadados observados também não certifica bytes atuais.
Não se atribui um provider ao recurso-nome nem se declara intenção de reinstalação.

## Alterar, validar e recuperar

Para rever um candidato novo, obter a referência do
[projeto oficial](https://github.com/usebruno/bruno/releases), conferir origem,
artefacto completo e requisitos e atualizar apenas a receita revista. Preparar
um ficheiro fornecido explicitamente, sem o executar, é distinto de autorizar a
sua instalação. O checksum do mesmo fornecedor não substitui uma assinatura.

Antes de substituir a cópia global, rever clientes/desktop/processos ativos,
compatibilidade de perfis e um plano limitado ao programa; guardar backup privado
verificável com atributos e manter a geração anterior recuperável. Só validar
comportamento num ambiente descartável sem contas, rede privada ou coleções reais.
O sysworkspace não fornece um instalador ou rollback automático deste AppImage.

Recuperar a cópia anterior exige artefacto ou backup revisto e reposição dos
atributos adequados, antes de reabrir a aplicação. Trocar o programa não reverte
migrações do perfil. Preferências privadas, cookies, certificados e autenticação
seguem a aplicação/backup privado; coleções, pedidos, ambientes e .env seguem os
projetos. [Fronteiras existentes](GLOBAL-TOOL-STATE.md#bruno). Não os capturar ou
restaurar pelos journals HOME/system. Retirar receita/vista/política só remove
capacidade consultiva e reabre revisão da entrada; não desinstala o cliente.
