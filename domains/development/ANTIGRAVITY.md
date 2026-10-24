# Antigravity global: preservar, consultar e recuperar

agy é a CLI global escolhida anteriormente para esta conta. O programa vive em
HOME/.local/bin/agy, sob administração manual e lifecycle do fornecedor. O
sysworkspace conserva referências e verificação de candidatos, sem outro writer
para o executável. Autenticação, sessões, hooks e projetos ficam separados.

## Fonte e estado observado

| Referência | Âmbito confirmado | Limite |
| --- | --- | --- |
| [Receita histórica 1.4.1](recipes/antigravity-cli.json) | URL, SHA512 do arquivo e SHA256 do membro selecionado na instalação anterior | Não identifica os bytes atuais. |
| [Candidato 1.4.7](recipes/antigravity-release.json) | Arquivo público completo: tamanho/SHA512 conferidos com o manifesto, SHA256 calculado nos mesmos bytes | Não é uma versão desejada ou uma assinatura verificada. |
| Entrada nativa em 24-10-2026 | ELF regular da conta, 221286656 bytes, hash estável; cópia privada verificada | Versão e instalador históricos desconhecidos; cliente não executado. |
| Conta e integrações | Preferências HOME têm os seus manifestos; estado autenticado e hooks privados ficam locais | Um backup do programa não restaura contas nem permissões. |

O [instalador oficial](https://antigravity.google/cli/install.sh), lido como texto
em 24-10, aponta para um
[manifesto Linux amd64](https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/manifests/linux_amd64.json)
dinâmico e documenta self-update durante o uso. O manifesto selecionava 1.4.7.
O arquivo de 65681429 bytes passou o SHA512 publicado. A revisão manual limitada
encontrou apenas o membro regular antigravity, com 227840232 bytes. Nenhum membro
foi instalado ou executado. O leitor normal continua a verificar só o arquivo
opaco: não se aumentou o limite de 128 MiB do parser de membros.

O ELF atual difere dos dois candidatos conhecidos. Não se infere daí versão,
falha, ataque ou execução do atualizador. O inventário não executa --version,
abre contas ou procura credenciais para resolver essa lacuna. A decisão em
capture-policy.json preserva apenas a entrada global publicada; não prova provider,
origem histórica, integridade corrente ou funcionamento.

## Consultar e verificar antes de alterar

```sh
sysworkspace inspect antigravity-native --json
sysworkspace paths antigravity-native --json
sysworkspace binary agy --json
# Só apresenta o comando, sem abrir o artefacto:
sysworkspace prepare google-cli --artifact /CAMINHO/cli_linux_x64.tar.gz --json
# Verifica o arquivo fixado fornecido; sem extração ou instalação:
sysworkspace prepare google-cli --artifact /CAMINHO/cli_linux_x64.tar.gz
```

prepare rejeita --write e não descarrega nada. A verificação normal confere
tamanho/SHA256 no snapshot privado temporário e elimina-o no fim. Não repete
a verificação externa SHA512, valida assinatura ou garante validade do executável.
URLs e digests autoritativos ficam na receita; uma alteração exige revisão dos
bytes e evidência pública, não copiar o resultado de um manifesto futuro.

google-cli conserva o seletor HOME anterior de .gemini/GEMINI.md. A vista
antigravity-native inclui só programa/receitas: não acrescenta esse alvo a um
plano HOME. Consultar a aplicação anterior continua a localizar a sua fonte.
Coucou/Mochi mantém exclusão; não instalar hooks ou reconciliar preferências
desse projeto para verificar o programa global.

## Alterar e recuperar

Antes de uma atualização escolhida, guardar o executável anterior com hash,
modo e ownership, e o backup privado da conta pelo seu procedimento seguro.
Em 24-10 a cópia opaca nativa ficou em local/artifacts/agy-native-unknown-20261024.elf,
0600, conferida por tamanho/hash sem mudar a instalação. O arquivo público
também está retido privadamente. Nenhum entra no Git: levar esses backups
separadamente para uma instalação nova antes de depender deles.

Uma reinstalação requer escolher explicitamente a versão, validar plataforma,
origem/hash, dependências, permissões/SELinux e compatibilidade dos dados num
ambiente descartável. Rever o instalador antes de o usar: o script público não é
um dry-run e pode descarregar, publicar, alterar o shell e executar o programa.
Não o executar automaticamente nem repor um binário antigo sobre um processo ativo.
Não desativar updates de segurança para forçar igualdade com uma referência antiga.

Rollback manual do executável recupera só bytes/modo/ownership revistos; não
reverte migrações ou autenticação. O backup tem versão desconhecida e não foi
ensaiado como cliente; a recuperação funcional permanece não provada. Não há
journal sysworkspace para uma atualização feita pelo próprio fornecedor.
Retirar a política de preservação reabre a revisão, sem remover ou reinstalar nada.

Adicionar/remover esta referência altera apenas o Git. Planos de pacotes,
tooling, HOME, serviços, locks e backups legados conservam o seu comportamento.
